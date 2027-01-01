# Setup and tests

## Run it on your computer

You need [uv](https://docs.astral.sh/uv/) and [Docker](https://www.docker.com/) (for the database).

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

- **Staff login:** go to `/accounts/login/` and choose **Staff sign-in with a password**.
  The demo logins are in `core/management/commands/seed_demo.py`.
- **Google sign-in:** add `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` to `.env`.
  `.env.example` shows how.
- **Emails:** set `QLUTCH_EMAIL`, `QLUTCH_EMAIL_PASSWORD` and `QLUTCH_ALERT_EMAILS` in `.env`.
  Without them, no emails are sent.

## Run the tests

These are the same checks that run in CI:

```bash
uv run ruff check . && uv run ruff format --check .      # style check
uv run pytest --cov                                      # all tests with coverage
uv run pytest scoring/tests --cov=scoring --cov-branch --cov-fail-under=100
uv run playwright install chromium                       # only needed once
uv run pytest e2e                                        # full match on a phone, plus an offline test
```

The end-to-end tests need the Tailwind build from the setup steps.

## Rebuild the saved stats

All the saved stats come from the list of balls. If they ever look wrong, rebuild them:

```bash
uv run python manage.py rebuild_stats            # rebuild everything
uv run python manage.py rebuild_stats --match 12 # rebuild one match and its points table
```
