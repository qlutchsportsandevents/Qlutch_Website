# Qlutch for every sport and every organiser: build plan

Status: **built on 2026-12-26, not yet deployed.** S0 to S9 are done, though the
backup was only rehearsed locally, not against Neon. S10 (real matches) hasn't started. See
[REPORT-2026-12-26.md](REPORT-2026-12-26.md).
Follows on from [PLAN.md](PLAN.md), which covers the cricket platform.

> **This is now the server half.** The new sports are scored in the Android app (iPhone later), in
> [PLAN-APP.md](PLAN-APP.md). Where the two differ, the app plan wins: its build order replaces
> S5 and S7, and no web scorers are built for the new sports.

## 1. What we are building

Anyone can sign in, pick a sport, score a match on their phone and share a live link. Anyone
we allow can run a whole tournament. Qlutch's own events run on the same app, and the landing
page stays at `/`.

**Pitch:** one app for a whole multi-sport day, such as a corporate sports day with cricket,
football and badminton under one organiser.

**Sports:** cricket (done), badminton, pickleball, volleyball, football.

**Not in this build:** online payments, paid plans, player
ratings, detailed statistics for the new sports, video, chat.

### Rules we hold to

1. **Cricket scoring does not change.** `scoring/`, the `Ball` table and the cricket scorer
   stay as they are. The February inter-corporate cricket tournament depends on them.
2. **Every number still comes from an event log.** The new sports store events and replay
   them, as cricket does.
3. **Extend, don't rewrite.** Django, HTMX, Tailwind, Postgres and Vercel stay.
4. **Nothing reaches `main` half done.** Work happens on a `multi-sport` branch with its own
   Neon database branch, because pushing `main` may deploy to the live site.

## 2. Starting point

Checked on 2026-12-26: all 693 non-browser tests pass. The browser tests were not run.

| Already works for any sport | Tied to cricket or to Qlutch today |
|---|---|
| Google sign-in, profiles, teams, invite links | `Match` toss, `Innings`, `Ball`, `recompute_match` |
| Fixtures: round robin, groups, knockouts | `TournamentRules`: overs, wides, retirements |
| Scorer roles, audit log, match `version` and ETags | `TeamStanding`: runs, balls, net run rate |
| Captains adding players by name, claimed later | Awards, leaderboards, MVP |
| Installable app and service worker for `/score/` | `static/js/offline.js` and its cricket engine |

### Problems that opening up would cause

These come from the current code. Each one must be fixed before outsiders get access.

| Problem | Where | Fix |
|---|---|---|
| An admin controls every tournament | `core/permissions.py`, `staff_required` | Permission checked per tournament (section 4) |
| A tournament's Crew page can make someone a Qlutch admin | `staff_views.admin_action` | Platform admins only |
| Other people's live matches would appear on Qlutch's landing page | `api/live.py` | Landing feed shows official Qlutch events only |
| A non-cricket match would break the live feed and `/live/` | `live_screen` replays cricket | Route by sport (section 5) |
| Other people's tournaments would appear on Qlutch's captain page | `journey.open_tournaments` | Official events only there; others enter by link |
| Entry emails and the fee message send people to Qlutch | `tournaments/alerts.py`, `journey.whatsapp` | Use the organiser's own contact details |
| Team names are unique across the whole app | `create_team`, `create_team_for` | Unique per organiser or creator |
| The "add team" list shows every team in the app | `AddTeamForm` | Only the organiser's teams; others join by link |
| Adding a scorer reveals whether an email has an account | `services._account` | Invite link instead of an email lookup |
| Match links are numbered, so unlisted ones can be guessed | `/m/<id>/` | Random share code for quick matches |

## 3. Data model

All changes add to the schema. Existing rows keep working, and the old code can still write
while a deploy rolls out.

**New app `organisers`**

- `Organiser`: name, slug, contact WhatsApp, contact email, `is_active`.
- `OrganiserMember`: organiser, user, role (`owner` or `manager`).
- A tournament with no organiser is run by Qlutch itself. Current tournaments need no change,
  and only platform admins can run them.

**Changed models**

- `Sport`: add `badminton`, `pickleball`, `volleyball`, `football`.
- `Tournament.organiser`: optional; empty means Qlutch. An organiser with tournaments can't be
  deleted, so theirs can never turn into Qlutch's.
- `TournamentRules.sport_rules`: JSON for the non-cricket rules, checked by the sport's module.
- `Team.kind`: `club` (today's teams), `entry` (a badminton single or pair) or `casual` (made
  by a quick match and never listed). `Team.organiser` is optional.
- `Match`: `created_by`, `share_code`, `is_listed`, `summary` (the current score as JSON, for
  lists and feeds). `decided_by` gains `penalties` and `extra_time`.
- `TeamStanding`: `score_for`, `score_against`, `sets_for`, `sets_against`.

**New model `MatchEvent`** (every sport except cricket)

- UUID `id` minted on the phone, `match`, `seq`, `kind`, `side`, optional `player`, `data`
  (JSON), `scored_by`, `client_recorded_at`, `server_recorded_at`, `undone_at`.
- `(match, seq)` is unique among events that aren't undone.
- Undo sets `undone_at` instead of deleting. A late copy of an undone event is then refused,
  and the history stays available for disputes.

**Why casual matches still create teams:** fixtures, results and tables all point at `Team`.
Keeping that one path is simpler than giving a match a second way to name its sides. Casual
teams get a random slug, because `unique_slug` tries `-2`, `-3` and so on, which would be slow
once there are hundreds called "Team A".

## 4. Who can do what

| Role | Can do |
|---|---|
| Platform admin (today's `is_admin`) | Everything; approve or suspend organisers |
| Organiser owner | Run their tournaments; add managers |
| Organiser manager | Run their tournaments |
| Scorer | Score the matches they were given |
| Quick match creator | Score, edit and delete that match; share scoring by link |
| Captain, player, viewer | As today |

- New checks `can_run(user, tournament)` and `can_manage_match(user, match)` go in
  `core/permissions.py`. `can_score` gains the organiser and the quick match creator.
- `staff_required` becomes `organiser_required`, which loads the tournament and checks it.
  The `/staff/m/<id>/` views check the match's tournament.
- **The test that matters most:** loop over every `/staff/` URL as organiser B against
  organiser A's tournament, and expect 403 or 404 each time. The test reads the URL list, so
  a new page is covered automatically.

## 5. Scoring engines

New package `sports/`: pure Python with no Django imports, like `scoring/`.

```
sports/
  base.py     the shared interface: rules, replay, apply, result, summary
  rally.py    badminton, pickleball, volleyball
  goals.py    football
  tables.py   points tables for both
```

Cricket keeps its own path. A small registry sends each match to the cricket code or to a
`sports` module.

### Rally sports: one engine, three rule sets

Events: `start` (who serves first), `point`, `retire`, `walkover`.

| | Games | Points | Win by | Cap | Default notes |
|---|---|---|---|---|---|
| Badminton | Best of 3 | 15 | 2 | 21 | New official format from 4 January 2027 |
| Badminton (classic) | Best of 3 | 21 | 2 | 30 | One-tap preset |
| Pickleball | 1, or best of 3 | 11 | 2 | None | Side-out scoring; rally scoring optional |
| Volleyball | Best of 3 or 5 | 25, last set 15 | 2 | None | Best of 3 suits a one-day event |

- Every value can be changed per tournament or match, then freezes when the match starts.
- The engine tracks the serving side. Pickleball doubles also tracks server 1 or 2, starting
  with a single server. The scorer taps who won the rally, and the engine decides whether
  that is a point.
- Later: naming the individual server and receiver in doubles, and volleyball rotations.

### Football

Events: `period_start`, `period_end`, `goal` (with own goal and penalty flags), `card`,
`shootout_kick`.

- Settings: number of periods, minutes per period, players per side, extra time, shoot-out.
- The clock comes from the period's start time, so a locked phone or a reload can't lose it.
  It runs without stopping, as turf games do.
- Scorer names are optional, so a goal is always one tap and the name can follow.

### Points tables

| Sport | Order |
|---|---|
| Football | Points (3/1/0), goal difference, goals for, head-to-head, organiser's decision |
| Rally sports | Wins, set difference, point difference, head-to-head, organiser's decision |
| Cricket | Unchanged |

## 6. Scorer and offline

**Replaced by [PLAN-APP.md](PLAN-APP.md), sections 3 and 4**, except for the API below. The new
sports are scored in the app, so the web outbox and web scorer screens aren't built.

- API: `GET /api/v1/matches/<id>/state/`, `POST .../events/`, `POST .../undo-event/`. Every
  write is safe to resend.
- `offline.js` stays for the cricket web scorer.

## 7. Pages

| URL | Page |
|---|---|
| `/x/<code>/` | Public live page for a quick match |
| `/m/<id>/` | Live page for tournament matches, now for every sport |
| `/organise/` | Become an organiser; your tournaments |
| `/o/<slug>/` | An organiser's public page |
| `/staff/...` | Same tools, limited to your own tournaments |

- **Each new path must be added to `landing/vercel.json`**, or it will 404 on the live site.
- Quick matches are unlisted: anyone with the link can watch, and search engines are told not
  to index them. The create page says so.
- The landing page gets a download button once the app is on Google Play.

## 8. Build order

**The order now comes from [PLAN-APP.md](PLAN-APP.md), section 6.** S1 to S4, S6, S9 and S10
below still describe the server work.

Each milestone leaves the app working. "Done" means its tests pass and I've used it in a real
browser at phone size.

### Today: the big push

| # | Milestone | Done when |
|---|---|---|
| **S0** | Branch, local Postgres, faster tests | Cricket tests pass on the branch, split into parallel groups |
| **S1** | Organisers and permissions | Organiser B is refused on every page of organiser A's; Qlutch's tournaments work as before |
| **S2** | Event log, sport registry, API | A resent event is stored once; undo is safe to repeat; the live feed survives a mix of sports |
| **S3** | Rally engine | Badminton, pickleball and volleyball rules pass, including deuce, caps and side-outs |
| **S4** | Football engine | Goals, own goals, cards, periods and shoot-outs pass |
| **S5** | Quick match, scorers and live pages | A match in each new sport is created, scored, undone and finished on a phone-sized screen while a second browser follows it live |

**If today runs short,** S4 and football's part of S5 move to the next day. S1 never gets cut.

### Next days

| # | Milestone | Done when |
|---|---|---|
| **S6** | Tournaments for the new sports | A groups-and-knockout event runs start to finish in each sport, with correct tables |
| **S7** | Offline for the new sports | Score offline, reload, reconnect: no lost or repeated events |
| **S8** | Quick cricket matches | Two typed-in line-ups can play a friendly with the current cricket scorer |
| **S9** | Opening up safely | Creation limits, report and suspend tools, privacy and terms pages, account deletion, error alerts, tested backup |
| **S10** | Pilot | Real matches scored at the turf in every sport, and problems fixed |

### Working in parallel

S0 to S2 are done in order, because everything rests on them. After S2 the work splits
cleanly, which is where ultracode helps:

- **Rally:** `sports/rally.py`, its TypeScript engine and app scorer.
- **Football:** `sports/goals.py`, its TypeScript engine and app scorer.
- **Quick match:** the app's new match screen, `/x/<code>/`, sharing.

Migrations, `core/permissions.py`, `config/urls.py` and `landing/vercel.json` are edited in
one place only, so parallel work can't collide there.

## 9. Testing

- `sports/` needs 100% branch coverage, the same bar CI sets for `scoring/`, plus
  property tests: undoing any event equals never having scored it.
- Every existing cricket test must pass **unchanged**. If one needs editing, that is a warning.
- Test groups run side by side, each with its own database, so the full suite stays quick.
- New browser tests: one full match per sport at 375 px, and an offline drill in S7.

## 10. Release

1. Test the migrations on a Neon branch copied from production.
2. Back up production, then migrate before deploying the code (see `DEPLOY.md`).
3. Release with creation limited to Qlutch and a few invited organisers .
4. Use it for Qlutch's own events first.
5. Open quick match to everyone after S9, then tournaments.

**Cricket freeze:** from one week before the February tournament until it ends, only fixes go
live. Its date isn't set in the code yet ("To be announced").

## 11. Risks

| Risk | Plan |
|---|---|
| One organiser sees or changes another's data | S1 comes first, with the every-URL test |
| Cricket breaks before February | Separate path, unchanged tests, a freeze |
| Fake or abusive matches under the Qlutch name | Unlisted by default, creation limits, report and suspend in S9 |
| Children's names on public pages | Unlisted links, first-name hint, removal on request, privacy page before opening |
| Live pages polling every 4 seconds get expensive | ETag replies already keep this small; measure during the pilot |
| Logos and photos vanish on Vercel | Known gap in `DEPLOY.md`; no uploads for organisers until storage is added |
| Hosting plan | `DEPLOY.md` says commercial use needs Vercel Pro |

## 12. Decisions

I'll use these defaults unless you change them.

| # | Question | Default |
|---|---|---|
| 1 | Who can create things at first? | Qlutch and invited organisers; everyone after S9 |
| 2 | Must a scorer sign in? | Yes, with Google. Watching never needs it |
| 3 | Badminton scoring | 3×15, with 3×21 one tap away |
| 4 | Pickleball scoring | Side-out to 11, with rally scoring as an option |
| 5 | Football format | Two halves, with length and players per side set by the organiser |
| 6 | Whose brand on others' events? | Organiser's name first, "Scored on Qlutch" below |

On approval, `PRODUCT.md` also changes: it currently says Qlutch is "not a generic scoring
app anyone uses for any game".

## Sources

- Badminton 3×15: [BWF approval](https://bwfbadminton.com/news-single/2026/04/25/bwf-members-approve-3x15-scoring-system),
  [BWF key changes](https://bwfbadminton.com/news-single/2026/04/26/key-changes-under-the-3x15-scoring-system)
- Pickleball: [2026 rulebook, Pickleball Canada](https://pickleballcanada.org/wp-content/uploads/2026/03/2026-Official-Rulebook-EN.pdf),
  [USA Pickleball scoring](https://usapickleball.org/?p=17818)
- Volleyball and football defaults are the commonly used rules; check them against each
  sport's rulebook when building S3 and S4.
