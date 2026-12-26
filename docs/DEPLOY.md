# Deploying Qlutch: Vercel + Neon

Two Vercel projects from this one repository, and one Neon database.

| Project | Root directory | What it serves |
| --- | --- | --- |
| `qlutch` (landing) | `landing/` | The public domain. The Next.js landing page at `/`, and it forwards Django's paths (see `landing/vercel.json`) to the Django project. |
| `qlutch-django` | repo root | Django as one Python function in `bom1` (Mumbai). Vercel finds `manage.py`, builds the Tailwind CSS (`[tool.vercel.scripts]` in `pyproject.toml`) and runs `collectstatic`. |

Visitors only ever see the landing project's domain; Django's own `*.vercel.app` address stays behind it.

## 1. Neon

1. Create a project at neon.tech, region **AWS Asia Pacific (Singapore)** (closest to Mumbai).
2. Copy the **pooled** connection string (its host contains `-pooler`). It ends in `?sslmode=require`.

## 2. Django project on Vercel

1. vercel.com → Add New → Project → import `MassGethu/Qlutch_Sports`.
2. Name it **`qlutch-django`** (the landing rewrites point at `qlutch-django.vercel.app`; if Vercel gives a different address, change it in `landing/vercel.json`). Root directory: the repo root. Framework: Django (detected).
3. Environment variables (Production):

   | Name | Value |
   | --- | --- |
   | `DJANGO_SETTINGS_MODULE` | `config.settings.prod` |
   | `DJANGO_SECRET_KEY` | a long random string: `uv run python -c "import secrets; print(secrets.token_urlsafe(50))"` |
   | `DATABASE_URL` | the Neon pooled string |
   | `DJANGO_ALLOWED_HOSTS` | your public domain, e.g. `qlutch.in,www.qlutch.in` (Vercel's own hostnames are added automatically) |
   | `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://qlutch.in,https://www.qlutch.in` |
   | `LANDING_URL` | `/` |
   | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | from Google Cloud; add `https://<domain>/accounts/google/login/callback/` as a redirect URI |

4. Deploy. Check `https://qlutch-django.vercel.app/healthz/` says the database is ok.

## 3. Database setup (from your laptop, once and after every migration)

```bash
DATABASE_URL='<neon pooled string>' DJANGO_SETTINGS_MODULE=config.settings.prod DJANGO_SECRET_KEY=x DJANGO_ALLOWED_HOSTS=localhost uv run python manage.py migrate
```

```bash
DATABASE_URL='<neon pooled string>' DJANGO_SETTINGS_MODULE=config.settings.prod DJANGO_SECRET_KEY=x DJANGO_ALLOWED_HOSTS=localhost uv run python manage.py createsuperuser
```

Run `migrate` before deploying code that needs new migrations.

## 4. Landing project on Vercel

1. Add New → Project → the same repo again. Name it `qlutch`, **root directory `landing`**. Framework: Next.js (detected).
2. No environment variables needed: in production the landing page calls the API on its own domain.
3. Deploy, then Settings → Domains → add your domain here (not on the Django project).

## 5. Deploying the multi-sport version (December 2026)

In this order. The new code needs the new tables, and the old code keeps working with them: this was
rehearsed on a local copy with Season 1 in it, with old and new code scoring the same matches in turn.
Still, don't do it while a match is on.

1. In Neon, make a branch of the database first. It's a copy you can go back to.
2. Run `migrate` against Neon (section 3). It adds tables and columns and changes no existing rows.
3. Deploy `qlutch-django`.
4. Deploy `qlutch` (the landing project): `landing/vercel.json` now also forwards `/invite`, `/x`,
   `/o`, `/privacy`, `/rules`, `/app` and `/delete-account`.
5. Open `/privacy/`, then sign in from the app.

## 6. Check it

- `/` shows the landing page; with a match live, the score card replaces the ball.
- `/live/`, `/m/<id>/`, `/score/`, `/admin/` load Django, on your domain.
- Sign in with Google, and score a ball: the landing card updates within ~5 seconds.

## 7. Backups

Neon can take the database back to an earlier moment, but only as far as your plan's history goes. Keep
your own copy too: before every migration, and after every tournament day. It's one file. It holds
people's emails and phone numbers, so keep it private and never put it in git.

Use Neon's **direct** connection string (without `-pooler`), and a `pg_dump` at least as new as Neon's
Postgres.

```bash
pg_dump --format=custom --no-owner --no-acl --file="$HOME/qlutch-$(date +%F).dump" '<neon direct string>'
```

To bring it back, restore into a **new, empty** database, never over the live one. Look at it, then point
`DATABASE_URL` at it:

```bash
pg_restore --no-owner --no-acl --exit-on-error -d '<new database string>' "$HOME/qlutch-2026-12-26.dump"
```

Rehearsed on 26 December 2026 with a local copy: every row came back the same. It hasn't been tried
against Neon yet.

## 8. Hearing about failures

With `QLUTCH_EMAIL` and `QLUTCH_EMAIL_PASSWORD` set on `qlutch-django`, any page that breaks sends an email
to `QLUTCH_ALERT_EMAILS` (or the sending account): what failed and where, at most once every 15 minutes for
the same failure (`core/error_mail.py`). If the whole site is down it can't send one, so have a free uptime
checker open `/healthz/` as well.

## Known gaps

- **Uploads.** Player photos and team logos (`ImageField`) are saved to the function's disk, which is thrown away. Until media moves to object storage (Vercel Blob or Cloudflare R2), don't rely on uploads in production.
- **Commercial use** needs Vercel Pro; Hobby is fine for testing.
- If a Django page on your domain redirects to `qlutch-django.vercel.app`, the forwarded host isn't arriving; tell Claude and we'll switch to Vercel Services.
