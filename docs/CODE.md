# How the code is organised

## Folders

| Folder | What is in it |
|---|---|
| `config/` | Settings, URLs and the server entry points |
| `core/` | Health check, home page, sports, and shared base models |
| `accounts/` | Users, player profiles, Google sign-in and profile pages |
| `teams/` | Teams, memberships and invite links |
| `tournaments/` | Tournaments, registrations, fixtures, tables, awards and the `/staff/` pages |
| `matches/` | Matches, squads, scorers and the ball log. All writes go through `services.py` |
| `api/` | The `/api/v1/` endpoints, including sign-in and the offline scoring sync |
| `stats/` | Saved stats, points tables and leaderboards |
| `scoring/` | The cricket scoring engine. Plain Python with no Django. Tests cover 100% of it |
| `sports/` | Scoring for badminton, pickleball, volleyball and football |
| `templates/`, `static/`, `assets/css/` | Pages, files for the browser, and the styles |

## How the cricket scoring works

Every ball is saved as an event. The engine replays those events to build the match state,
which holds the scorecards, partnerships, fall of wickets and over-by-over view.

- To add a ball, the engine checks it against the cricket laws and the match rules first,
  and rejects anything not allowed.
- To undo a ball, the engine replays the events without the last one.
- To fix an old ball, you replace it and replay again.

The rules are in `scoring/rules.py`.

## More docs

- [Setup and tests](SETUP.md)
- [What Qlutch can do](FEATURES.md)
- [Design](../DESIGN.md), [product notes](../PRODUCT.md) and [build plan](PLAN.md)
