<p align="center">
  <img src="static/brand/qlutch-mark-alpha.png" alt="Qlutch" width="220">
</p>

<h1 align="center">Qlutch</h1>

<p align="center"><b>Box-cricket tournaments in Chennai, scored ball by ball and followed live.</b></p>

Qlutch started with our own box-cricket tournaments. A scorer records every ball on a phone,
even with no signal. The site then shows the live score, scorecards, points tables and
awards, and fans follow along from a link on WhatsApp. It now also works for badminton,
pickleball, volleyball and football.

<p align="center">
  <img src="docs/screenshots/home-laptop.png" alt="Home page on a laptop" width="780">
</p>

## What the site does

- **Watch** matches live, with the score, scorecard and overs.
- **Run** a tournament, from registrations and fixtures to awards.
- **Score** a match on a phone, even offline.

Want the details? See [what Qlutch can do](docs/FEATURES.md).

## Getting started

You need [uv](https://docs.astral.sh/uv/) and Docker. Then:

```bash
uv sync && docker compose up -d db && uv run python manage.py migrate
uv run python manage.py runserver 8010
```

Open http://localhost:8010. For the full steps, tests and settings, see [setup and tests](docs/SETUP.md).

## Docs

- [What Qlutch can do](docs/FEATURES.md)
- [Setup and tests](docs/SETUP.md)
- [How the code is organised](docs/CODE.md)
- [Android app](mobile/README.md)

Built with Django, HTMX and Tailwind CSS.
