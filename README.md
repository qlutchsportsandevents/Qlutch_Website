<p align="center">
  <img src="static/brand/qlutch-mark-alpha.png" alt="Qlutch" width="220">
</p>

<h1 align="center">Qlutch</h1>

<p align="center"><b>Box-cricket tournaments in Chennai, scored ball by ball and followed live.</b></p>

Qlutch started as the platform behind Qlutch's own box-cricket tournaments. It now also scores
badminton, pickleball, volleyball and football, for other organisers and for matches between
friends. A scorer records every ball, rally or goal on a phone, even with no signal. Every page
shows figures replayed from that log: live scores, scorecards, points tables, leaderboards and
awards. Fans and players follow along from links shared on WhatsApp.

<p align="center">
  <img src="docs/screenshots/home-laptop.png" alt="Home page on a laptop: the live timing tower and the featured live match" width="780">
  &nbsp;
  <img src="docs/screenshots/home-phone.png" alt="Home page on a phone" width="190">
</p>

## Features

- **Live match pages**: a timing tower of every match, a live score that updates every few
  seconds, the batters at the crease, and this over's balls. There is also a full scorecard
  and an over-by-over view.
- **Tournaments**: registrations, fixtures (round robin, groups and knockouts, straight
  knockouts), points tables with net run rate, leaderboards and end-of-tournament awards
  including an MVP.
- **Scorer**: a simple one-handed run pad with box-cricket rules (short overs, retire at
  runs, last batter bats alone, consecutive-over limits), undo, and offline scoring that
  syncs later. It installs as an app.
- **Accounts and teams**: Google sign-in, player pages with career figures, teams with
  WhatsApp invite links, and a captain's playing XI.
- **Staff tools** at `/staff/` to run a tournament end to end, in any of the five sports.
- **Other organisers**: Qlutch adds them at `/staff/organisers/`. They run their own tournaments,
  see nobody else's, and have a public page at `/o/<slug>/`.
- **Android app** in [`mobile/`](mobile/README.md): scores every sport offline first, and puts quick
  matches online at a private link, `/x/<code>/`.

<p align="center">
  <img src="docs/screenshots/scorecard-laptop.png" alt="Scorecard with batting and bowling side by side" width="49%">
  <img src="docs/screenshots/leaders-laptop.png" alt="Tournament leader boards" width="49%">
</p>

## Tech stack

Django 5.2 · HTMX 2 · Tailwind CSS 4 · PostgreSQL 16 · Django REST Framework ·
django-allauth (Google) · a pure-Python scoring engine with a JavaScript twin for offline
scoring. Python 3.13, managed with [uv](https://docs.astral.sh/uv/).

The look ("Pit Wall": carbon black, brushed chrome and one orange live signal, set in
Saira) is documented in [DESIGN.md](DESIGN.md); the product context is in
[PRODUCT.md](PRODUCT.md) and the build plan in [docs/PLAN.md](docs/PLAN.md).

## Quick start

You need [uv](https://docs.astral.sh/uv/) and Docker (for Postgres).

```bash
uv sync                                   # Python 3.13 and dependencies
docker compose up -d db                   # Postgres 16 on localhost:5433
cp .env.example .env
uv run python manage.py migrate
uv run python manage.py tailwind build
uv run python manage.py seed_demo         # DEBUG only: a demo tournament, teams and matches
uv run python manage.py runserver 8010
```

Open http://localhost:8010. Health check: http://localhost:8010/healthz/.

The demo scorer and staff logins are in `core/management/commands/seed_demo.py`. Use
"Staff sign-in with a password" on `/accounts/login/`. Google sign-in needs
`GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env` (see `.env.example`).

## Tests and lint (same as CI)

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest --cov
uv run pytest scoring/tests --cov=scoring --cov-branch --cov-fail-under=100
uv run playwright install chromium   # once
uv run pytest e2e                    # a full match on a 375 px phone, and an offline drill (needs tailwind build)
```

## Feature reference

### Scoring a match

Sign in at `/accounts/login/` with the demo scorer (email and password are in
`core/management/commands/seed_demo.py`), then open `/score/`. A match goes squads → toss →
openers and bowler → the run pad. Wicket, extras, retirements and penalties sit in the pad's
sheets; the ball that ends an innings or the match asks for a confirm. Undo removes the last
ball, even after the result. Admins can score any match; others need a `ScorerAssignment`.

### Public match pages

Anyone can open `/` (live, upcoming and recent matches) and, for each match, `/m/<id>/`
(live summary), `/m/<id>/scorecard/` and `/m/<id>/overs/`. Private tournaments are hidden.

- Every number comes from the engine's replay of the ball log (`matches/public.py`), the
  same state the scorer screen uses.
- The live summary re-requests `/m/<id>/live/` every 4 s while the match is live (only when
  the tab is visible). Each page's ETag is the match `version`, so an unchanged match
  answers `304` with no body after one small query. `static/js/live.js` skips no-change
  swaps and reads the new score to screen readers.
- The rendered live fragment is also cached per match version (default local-memory
  cache). The cache key and the ETag also carry a release fingerprint of the public
  templates and built CSS (`matches.public.release()`), so a deploy never serves old markup.
  Restart `runserver` after editing `templates/spectator/_live.html`.

### Running a tournament

Staff (`is_staff`, or the "Qlutch admin" group) manage tournaments at `/staff/`. The demo
staff login is in `core/management/commands/seed_demo.py`; `seed_demo` also adds two teams
nobody has entered, so there are four to play with.

1. **New tournament**: details, format and rules.
2. **Teams**: enter teams, withdraw them, mark the fee paid or waived, and trim
   each tournament squad.
3. **Fixtures**: round robin (optionally with a final, semis or quarters), groups +
   knockouts, or a seeded straight knockout for up to 32 teams, with byes when they don't fill
   the draw. Set a first start time and a gap to schedule
   everything. Fixtures can be made again until the first toss.
4. **Each match**: add scorers by email, change teams, time or venue, swap sides, or move
   it earlier or later. All of it locks at the toss.

**Other sports.** `sports/` holds the engines for badminton, pickleball, volleyball (one rally
engine) and football. Their matches are `MatchEvent` rows, replayed by `matches/sport_io.py`, and
scored only in the app. The app's engines (`mobile/src/engine/`) must give the same answers:
`sports/tests/make_vectors.py` writes shared test matches that both sides run.

Knockout slots show their source ("A1", "League #2", "Winner SF1") and fill in by
themselves when the groups or feeder matches finish, from `recompute_match` via
`tournaments.services.fill_placeholders`. They empty again if a result is undone before
the knockout starts. The public page is `/t/<slug>/` (hidden while in draft).

### Tables, leaders and awards

- **Points table** `/t/<slug>/table/`: from `TeamStanding`, rebuilt by `recompute_match`
  whenever a group match finishes or one of its balls is edited, and when the points
  system changes. NRR is runs per over scored minus runs per over conceded; a side bowled
  out is charged its full overs. Teams that go through (read from the knockout
  placeholders) have their position in orange, with a dashed cut line under the last one.
- **Leaders** `/t/<slug>/leaders/`: `stats/leaderboards.py`, summed from
  `PlayerMatchStats` (super overs excluded). Strike rate and economy only list players
  over the tournament's minimum balls (`min_balls_for_strike_rate` / `_economy`).
- **Awards** `/staff/t/<slug>/awards/`: "Close tournament" marks it completed and
  computes Player of the Tournament (MVP), Top batter (runs), Top bowler (wickets) and
  Best fielder (catches + stumpings + run outs) in `tournaments/awards.py`. Staff can give
  any award to someone else with a reason; re-closing keeps overrides.
- **MVP points** `/staff/t/<slug>/mvp/`: edit the weights; saving re-scores every match
  already played.

### Accounts and teams

- **Sign in** at `/accounts/login/`. Players use **Continue with Google** (django-allauth;
  basic `profile`/`email` scopes). Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in
  `.env` (see `.env.example` for the redirect URI). Without them the page says Google
  isn't set up. A folded "Staff sign-in with a password" form stays for staff and the demo
  accounts in `seed_demo.py`; there is no password sign-up.
- **`/me/`**: your profile (name, private phone, role, area), your teams, matches whose XI
  you pick as captain, and links to scoring and staff pages. A profile is made on first
  sign-in.
- **`/p/<slug>/`**: public player page with Qlutch career figures. The phone shows only to
  the player, staff, and captains of a team the player is in (`core.permissions.can_see_phone`).
- **Teams**: `/teams/new/` (you become captain), `/teams/<slug>/` (public),
  `/teams/<slug>/manage/` (captain: invite link with a WhatsApp share button, roles,
  hand over captaincy, remove players). A new link turns the old one off. Joining is
  `/join/<token>/`, after signing in.
- **Tournament entry** (`/captain/`, `tournaments/journey.py`): sign in, name the team, spin.
  A captain takes a place at once (`services.captain_register`) while entries are open and
  the fixtures aren't made: one team each, up to the tournament's limit. Staff mark the fee
  paid and can withdraw a team, which frees its place. Players can be added and removed
  until the tournament is closed; its squad follows the team.
- **Emails** (`tournaments/alerts.py`): Qlutch hears about each new team, and a captain
  hears that they are in and which group they start in. Set `QLUTCH_EMAIL` and
  `QLUTCH_EMAIL_PASSWORD` (a Gmail app password); `QLUTCH_ALERT_EMAILS` names who hears.
  Without them nothing is sent.
- **Captain's XI**: `/m/<id>/squad/` until the toss. Players who haven't signed in are
  listed and can't be picked (`select_squad` refuses them too).
- **API**: `POST /api/v1/auth/google/` with `{"id_token": ...}` from Sign in with Google
  returns `{access, refresh, user}`; `POST /api/v1/auth/refresh/` renews. Accepted client
  ids come from `GOOGLE_ID_TOKEN_AUDIENCES` (defaults to `GOOGLE_CLIENT_ID`).

### Offline scoring

- The scorer keeps working with no signal. Taps are saved on the phone (IndexedDB) and
  sent in order when the signal returns; a strip at the top says how many are waiting.
  Reloading the page with no signal works once the match has been opened online.
- Offline you can score deliveries, wickets and extras, pick batters and bowlers, and
  undo. Retire, penalty, bowler change and starting the next innings need a signal.
- If the server refuses a waiting ball (someone else scored, or the ball isn't legal),
  syncing stops and the scorer can discard the waiting balls and reload.
- Qlutch installs as an app ("Add to Home Screen"); it opens on `/score/`.
- **API** (session or JWT, scorers only): `GET /api/v1/matches/<id>/scoring/`,
  `POST /api/v1/matches/<id>/balls/` `{id, expected_seq, event, recorded_at}`,
  `POST /api/v1/matches/<id>/undo/` `{ball_id}`. Resending any of them is harmless.
- The JS engine (`static/js/scoring-engine.js`) is tested against the Python engine with
  Node: `uv run pytest matches/tests/test_offline_parity.py` (skipped without `node`).

## Project layout

| Path | What |
|---|---|
| `config/` | Settings (`base`, `dev`, `test`, `prod`), URLs, WSGI/ASGI |
| `core/` | Health check, home page, `Sport`, timestamp/slug base models, `AuditLog` |
| `accounts/` | Email `User`, `PlayerProfile`; Google sign-in adapters, `/me/`, `/p/<slug>/` |
| `teams/` | `Team`, `TeamMembership` (one active captain), `TeamInvite`; `services.py` and the team pages |
| `tournaments/` | `Tournament`, `TournamentRules` (mirrors `scoring.Rules`), registrations, stages, groups, awards; `services.py` (registrations, fixtures, placeholders, scorers), `awards.py`, `tables.py` and the `/staff/` pages |
| `matches/` | `Match`, squads, scorers, the `Ball` log. **`services.py` is the only write path** |
| `api/` | DRF `/api/v1/`: Google ID token → JWT exchange; scoring sync for the offline scorer |
| `stats/` | Cached innings summaries, player match stats, points tables; `leaderboards.py`; `rebuild_stats` command |
| `scoring/` | **Pure-Python scoring engine.** No Django imports. 100% branch coverage enforced in CI |
| `templates/`, `static/`, `assets/css/` | Templates, static files, Tailwind source |

## Rebuilding cached stats

Everything in `stats/` (and each match's status and result) is derived from the ball log:

```bash
uv run python manage.py rebuild_stats            # everything
uv run python manage.py rebuild_stats --match 12 # one match and its points table
```

## Scoring engine in one paragraph

Every ball is a `BallEvent`. `replay(setup, events)` folds them into a `MatchState`
(scorecards, partnerships, fall of wickets, over-by-over). `apply(state, event)` is the
strict write path and raises `ScoringError(code, message)` for anything the laws or the
match rules forbid. Undo = replay without the last event; editing a past ball = replace
it and replay. Rules live in `scoring/rules.py` (`Rules` plus the law sets); results in
`result.py`; NRR and points tables in `standings.py`; fixtures in `fixtures.py`; MVP
points in `mvp.py`.
