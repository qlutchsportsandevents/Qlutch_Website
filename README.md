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
```

## Layout

| Path | What |
|---|---|
| `config/` | Settings (`base`, `dev`, `test`, `prod`), URLs, WSGI/ASGI |
| `core/` | Health check, home page, `Sport`, timestamp/slug base models, `AuditLog` |
| `accounts/` | Email-login `User` (Google sign-in comes in M7), `PlayerProfile` |
| `teams/` | `Team`, `TeamMembership` (one active captain), `TeamInvite` |
| `tournaments/` | `Tournament`, `TournamentRules` (mirrors `scoring.Rules`), registrations, stages, groups, awards |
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
