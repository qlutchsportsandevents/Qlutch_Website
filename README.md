# Qlutch

Qlutch's cricket tournament platform: Django + HTMX + Tailwind. See [docs/PLAN.md](docs/PLAN.md).

## Local setup

```bash
uv sync                          # Python 3.13 + dependencies
docker compose up -d db          # Postgres 16 on localhost:5433
cp .env.example .env
uv run python manage.py migrate
uv run python manage.py tailwind build
uv run python manage.py runserver
```

Health check: http://localhost:8000/healthz/

## Tests and lint (same as CI)

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest --cov
uv run pytest scoring/tests --cov=scoring --cov-branch --cov-fail-under=100
uv run playwright install chromium   # once
uv run pytest e2e                    # scores a full match on a 375 px phone (needs tailwind build)
```

## Scoring a match (M3)

```bash
uv run python manage.py seed_demo    # DEBUG only: Demo Cup, two teams, a scorer and a fresh match
uv run python manage.py runserver
```

Sign in at `/accounts/login/` with the demo scorer (email and password are in
`core/management/commands/seed_demo.py`), then open `/score/`. A match goes squads → toss →
openers and bowler → the run pad. Wicket, extras, retirements and penalties sit in the pad's
sheets; the ball that ends an innings or the match asks for a confirm. Undo removes the last
ball, even after the result. Admins can score any match; others need a `ScorerAssignment`.

## Public match pages (M4)

Anyone can open `/` (live, upcoming and recent matches) and, for each match, `/m/<id>/`
(live summary), `/m/<id>/scorecard/` and `/m/<id>/overs/`. Private tournaments are hidden.

- Every number comes from the engine's replay of the ball log (`matches/public.py`), the
  same state the scorer screen uses.
- The live summary re-requests `/m/<id>/live/` every 4 s while the match is live (only when
  the tab is visible). Each page's ETag is the match `version`, so an unchanged match
  answers `304` with no body after one small query. `static/js/live.js` skips no-change
  swaps and reads the new score to screen readers.
- The rendered live fragment is also cached per match version (default local-memory
  cache). Restart `runserver` after editing `templates/public/_live.html`.

## Running a tournament (M5)

Staff (`is_staff`, or the "Qlutch admin" group) manage tournaments at `/staff/`. The demo
staff login is in `core/management/commands/seed_demo.py`; `seed_demo` also adds two teams
nobody has entered, so there are four to play with.

1. **New tournament**: details, format and rules.
2. **Teams**: enter teams, approve or reject them, mark the fee paid or waived, and trim
   each tournament squad.
3. **Fixtures**: round robin (optionally with a final, semis or quarters), groups +
   knockouts, or a seeded straight knockout. Set a first start time and a gap to schedule
   everything. Fixtures can be made again until the first toss.
4. **Each match**: add scorers by email, change teams, time or venue, swap sides, or move
   it earlier or later. All of it locks at the toss.

Knockout slots show their source ("A1", "League #2", "Winner SF1") and fill in by
themselves when the groups or feeder matches finish, from `recompute_match` via
`tournaments.services.fill_placeholders`. They empty again if a result is undone before
the knockout starts. The public page is `/t/<slug>/` (hidden while in draft).

## Layout

| Path | What |
|---|---|
| `config/` | Settings (`base`, `dev`, `test`, `prod`), URLs, WSGI/ASGI |
| `core/` | Health check, home page, `Sport`, timestamp/slug base models, `AuditLog` |
| `accounts/` | Email-login `User` (Google sign-in comes in M7), `PlayerProfile` |
| `teams/` | `Team`, `TeamMembership` (one active captain), `TeamInvite` |
| `tournaments/` | `Tournament`, `TournamentRules` (mirrors `scoring.Rules`), registrations, stages, groups, awards; `services.py` (registrations, fixtures, placeholders, scorers) and the `/staff/` pages |
| `matches/` | `Match`, squads, scorers, the `Ball` log. **`services.py` is the only write path** |
| `stats/` | Cached innings summaries, player match stats, points tables; `rebuild_stats` command |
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
