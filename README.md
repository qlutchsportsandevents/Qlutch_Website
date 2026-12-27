<p align="center">
  <img src="static/brand/qlutch-mark-alpha.png" alt="Qlutch" width="220">
</p>

<h1 align="center">Qlutch</h1>

<p align="center"><b>Score box-cricket and other sports ball by ball, and follow them live.</b></p>

Qlutch is a website and app for running sports tournaments. It started with box-cricket
tournaments in Chennai. It now also works for badminton, pickleball, volleyball and football.

A scorer records every ball, rally or goal on a phone. It still works with no signal, and it
catches up once the connection is back. Every page shows the live score, scorecards, points
tables, leaderboards and awards. Fans can follow along from a link shared on WhatsApp.

<p align="center">
  <img src="docs/screenshots/home-laptop.png" alt="Home page on a laptop: the live timing tower and the featured live match" width="780">
  &nbsp;
  <img src="docs/screenshots/home-phone.png" alt="Home page on a phone" width="190">
</p>

## What you can do

- **Watch live matches.** See every match at a glance, a score that updates every few
  seconds, the batters at the crease, and the balls of the current over. You can also open
  the full scorecard or the over-by-over view.
- **Run a tournament.** Take registrations, make fixtures (round robin, groups and
  knockouts, or a straight knockout), and keep points tables with net run rate. Leaderboards
  and awards at the end include a Player of the Tournament.
- **Score a match.** The scorer is a simple pad made for box cricket. It knows the rules,
  like short overs, retiring at a set number of runs, and the last batter batting alone. You
  can undo a ball, and scoring works offline.
- **Sign in and make teams.** Sign in with Google, make a team, and invite players with a
  WhatsApp link. Captains pick the playing XI. Every player gets a page with their stats.
- **Organisers.** Staff can run a tournament from start to finish at `/staff/`. Other
  organisers get their own space at `/staff/organisers/`. They only see their own
  tournaments, and each one has a public page.
- **Android app.** The app is in [`mobile/`](mobile/README.md). It scores matches offline
  first. Quick matches can be shared online with a private link.

<p align="center">
  <img src="docs/screenshots/scorecard-laptop.png" alt="Scorecard with batting and bowling side by side" width="49%">
  <img src="docs/screenshots/leaders-laptop.png" alt="Tournament leader boards" width="49%">
</p>

## What it is built with

- **Backend:** Django 5.2, Django REST Framework and PostgreSQL 16
- **Frontend:** HTMX 2 and Tailwind CSS 4
- **Sign-in:** Google, through django-allauth
- **Scoring:** a Python scoring engine, with a JavaScript copy so the scorer works offline
- **Python:** 3.13, managed with [uv](https://docs.astral.sh/uv/)

The look and feel is described in [DESIGN.md](DESIGN.md). The product details are in
[PRODUCT.md](PRODUCT.md), and the build plan is in [docs/PLAN.md](docs/PLAN.md).

## Getting started

You need [uv](https://docs.astral.sh/uv/) and [Docker](https://www.docker.com/) (for the
database).

```bash
uv sync                                   # install Python 3.13 and the packages
docker compose up -d db                   # start Postgres on localhost:5433
cp .env.example .env                      # make your settings file
uv run python manage.py migrate           # set up the database
uv run python manage.py tailwind build    # build the styles
uv run python manage.py seed_demo         # add a demo tournament, teams and matches (debug only)
uv run python manage.py runserver 8010    # start the site
```

Then open http://localhost:8010. The health check is at http://localhost:8010/healthz/.

To log in as a demo staff member, go to `/accounts/login/` and choose **Staff sign-in with a
password**. The demo logins are in `core/management/commands/seed_demo.py`. To use Google
sign-in, add `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` to `.env`. The file
`.env.example` shows how.

## Running the tests

These are the same checks that run in CI:

```bash
uv run ruff check . && uv run ruff format --check .      # style check
uv run pytest --cov                                      # all tests with coverage
uv run pytest scoring/tests --cov=scoring --cov-branch --cov-fail-under=100
uv run playwright install chromium                       # only needed once
uv run pytest e2e                                        # full match on a phone, plus an offline test
```

The end-to-end tests need the Tailwind build from the setup steps.

## How the main parts work

### Scoring a match

Log in with a scorer account, then open `/score/`. Pick the squads, the toss, the openers and
the bowler, and then score the balls. Wickets, extras, retirements and penalties are in the
pad's sheets. The ball that ends an innings or the match asks you to confirm. **Undo** takes
back the last ball, even after the result. Admins can score any match. Anyone else needs to
be added as a scorer for that match.

### Public match pages

Anyone can open `/` to see live, upcoming and recent matches. Each match has a summary at
`/m/<id>/`, a scorecard at `/m/<id>/scorecard/` and an overs view at `/m/<id>/overs/`.
Private tournaments are hidden.

- Every number comes from replaying the list of balls, so the public page and the scorer
  always show the same thing.
- While a match is live, the page refreshes every 4 seconds, but only when the tab is open.
  If nothing has changed, the server sends back a short "no change" reply to save data.

### Running a tournament

Staff open `/staff/` to manage tournaments. The demo staff login is in `seed_demo.py`, and
that command also adds two extra teams so there are four to play with.

1. **New tournament:** set the details, format and rules.
2. **Teams:** add or withdraw teams, mark fees as paid or waived, and set each squad.
3. **Fixtures:** make the matches. You can set a start time and the gap between matches to
   schedule them all at once. You can make fixtures again until the first toss.
4. **Each match:** add scorers by email, change teams, time or venue, or move a match. Everything
   locks at the toss.

Knockout slots show where they come from, like "A1" or "Winner SF1". They fill in by
themselves when the group games or earlier rounds finish.

**Other sports.** The engines for badminton, pickleball, volleyball and football live in
`sports/`. The Android app uses the same rules, and `sports/tests/make_vectors.py` writes
test matches that both the app and the website must score the same way.

### Tables, leaders and awards

- **Points table** at `/t/<slug>/table/`. It updates when a group match finishes or when a
  ball is edited. Teams that go through to the knockouts are highlighted.
- **Leaders** at `/t/<slug>/leaders/`. It shows top runs, wickets and more. Strike rate and
  economy only count players who have faced or bowled the minimum number of balls.
- **Awards** at `/staff/t/<slug>/awards/`. Closing a tournament works out Player of the
  Tournament, Top batter, Top bowler and Best fielder. Staff can give an award to someone
  else and add a reason.
- **MVP points** at `/staff/t/<slug>/mvp/`. You can change the points system, and saving
  re-scores every match already played.

### Accounts and teams

- **Sign in** at `/accounts/login/` with Google. A profile is made the first time you sign in.
- **Your page** at `/me/` shows your profile, your teams and the matches where you pick the
  playing XI.
- **Player pages** at `/p/<slug>/` show career stats. Only the player, staff and their
  captains can see a phone number.
- **Teams:** create one at `/teams/new/`. The captain can invite players with a link, which
  has a WhatsApp share button. A new invite link cancels the old one.
- **Tournament entry** at `/captain/`: sign in, name your team, and you get a place while
  entries are open.
- **Emails:** Qlutch emails the organiser about each new team, and captains get an email
  when they are in. This needs `QLUTCH_EMAIL`, `QLUTCH_EMAIL_PASSWORD` and
  `QLUTCH_ALERT_EMAILS` in `.env`. Without them, no emails are sent.

### Offline scoring

- The scorer keeps working with no signal. Each tap is saved on the phone and sent in order
  when the signal comes back. A bar at the top shows how many taps are waiting.
- Offline you can score balls, wickets and extras, pick players and undo. Retirements,
  penalties, bowler changes and starting a new innings need a signal.
- If the server rejects a waiting ball (for example, someone else already scored it), syncing
  stops. The scorer can then throw away the waiting balls and reload.
- Qlutch can be added to your home screen as an app. It opens on `/score/`.

## Project layout

| Folder | What is in it |
|---|---|
| `config/` | Settings, URLs and the server entry points |
| `core/` | Health check, home page, sports, and shared base models |
| `accounts/` | Users, player profiles, Google sign-in and profile pages |
| `teams/` | Teams, memberships and invite links |
| `tournaments/` | Tournaments, registrations, fixtures, tables, awards and the `/staff/` pages |
| `matches/` | Matches, squads, scorers and the ball log. All writes go through `services.py` |
| `api/` | The `/api/v1/` endpoints, including the sign-in and the offline scoring sync |
| `stats/` | Saved stats, points tables and leaderboards |
| `scoring/` | The cricket scoring engine. It is plain Python with no Django, and tests cover 100% of it |
| `sports/` | Scoring for badminton, pickleball, volleyball and football |
| `templates/`, `static/`, `assets/css/` | Pages, files for the browser, and the styles |

## Rebuilding saved stats

All the saved stats come from the list of balls. If they ever look wrong, rebuild them:

```bash
uv run python manage.py rebuild_stats            # rebuild everything
uv run python manage.py rebuild_stats --match 12 # rebuild one match and its points table
```

## How the cricket scoring works

Every ball is saved as an event. The engine replays those events to build the match state,
which holds the scorecards, partnerships, fall of wickets and over-by-over view. To add a ball,
the engine checks it against the cricket laws and the match rules first, and rejects anything
that is not allowed. To undo a ball, the engine replays the events without the last one. To
fix an old ball, you replace it and replay again. The rules are in `scoring/rules.py`.
