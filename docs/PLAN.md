# Qlutch Cricket Platform: Research Report and Phase 1 Plan

Status: **draft, waiting for approval**. No application code has been written.
Date: 2026-12-05

Decisions already made (from the Q&A):

| Topic | Decision |
|---|---|
| Players without a login | **Login required.** Every player in a playing XI must have signed in with Google. `PlayerProfile.user` stays nullable in the schema only so the Phase 2 "claim your profile" flow (for imported past records) is possible. |
| House rules | **Standard laws for now**, but rules must be **easy to change**: every rule is a data field on `TournamentRules`, read by one rules module in the engine, and each match freezes a snapshot of its rules at the toss. |
| Phone numbers | Visible to Qlutch admins and the captain of a team the player belongs to. Never public. |
| MVP formula | I propose one (section 6.4); weights stored per tournament so Qlutch can tune them. |

---

## 1. Open-source research (Step 0)

I searched GitHub for cricket scoring, scorers, tournaments, box/gully cricket, NRR,
Cricsheet, and "scoring engine", across all languages, then cloned and read the scoring
code of the strongest nine. The landscape is thin: **there is no Python/Django project
good enough to fork.** Most repos are student projects with no tests. Three are worth
learning from.

### 1.1 Candidates

Stars, licence and last push are from the GitHub API on 2026-12-05.

| Repo | Stack | Licence | ★ | Last push | Covers | Quality / tests | Reuse |
|---|---|---|---|---|---|---|---|
| [CodeNeuron58/open-innings](https://github.com/CodeNeuron58/open-innings) | TypeScript: Next.js, Expo (React Native), Postgres (Drizzle/Supabase) | **AGPL-3.0** ⚠️ | 0 | 2026-09-30 (248 commits) | Ball-by-ball; all extras; 14 dismissal types; free hit; undo **and correct any past ball** by replaying the log; offline queue with client-minted ball UUIDs; live share link; career stats. **No** tournaments, NRR or leaderboards. | **Best by far.** Engine is a dependency-free pure function `applyBall(state, event)`; laws live in one `rules.ts` as named sets; ~170 engine tests incl. law-by-law and property tests; "validate on write, tolerate on read" replay mode. | **Ideas only, no code.** AGPL means that if we copied its code into our server, we would have to publish Qlutch's full source to every user of the site. Its design matches the brief almost exactly, which confirms the approach. |
| [danielflower/cricket-scorer](https://github.com/danielflower/cricket-scorer) | Java library | MIT | 7 | 2021-05-30 | Event-fed `MatchControl`; innings, partnerships, bowling spells, all dismissals, match results. No UI, no tournaments. | Good. 78 tests incl. end-to-end tests that re-score real T20/Test scorecards and "unusual dismissals". | **Test ideas and model naming** (MIT, attribution in `NOTICE`). The "re-score a real scorecard and compare" e2e pattern is what we'll copy. |
| [vivekg7/cricscore](https://github.com/vivekg7/cricscore) | Kotlin (Android) | MIT | 0 | 2026-11-10 | Event replay; undo = drop last event; **configurable gully rules** (wide runs, wide re-ball, no-ball runs/re-ball, free hit on/off, last man stands, retire). | Small and clean (~330-line engine, ~30 focused tests: strike rotation, wide-counts-as-ball, run-out on wide, last-man-standing, chase won on a wide…). | **Port its test scenarios and rule-flag design** (MIT). Its `Rules` class is very close to our `TournamentRules`. |
| [masumtanjim7/CricketOps-by-SpideyTech](https://github.com/masumtanjim7/CricketOps-by-SpideyTech) | Django + DRF + Flutter | GPL-3.0 ⚠️ | 1 | 2026-11-10 | Claims "ledger-first" scoring, tournaments, realtime. | Scoring service is one small class; every `tests.py` is an empty stub. | Nothing (and GPL would force us to open-source anything we link it into). |
| [manvenpratap/TallyPitch](https://github.com/manvenpratap/TallyPitch) | Vanilla JS (one 17,700-line `index.html`) + Express/Supabase | MIT | 0 | 2026-10-22 | Claims NRR, groups, knockouts, offline, PWA, OBS overlays, NRR "what-if" calculator. | Logic is mixed into the UI file; tests are Playwright click-throughs, not scoring-rule tests. | Feature checklist only (the NRR qualification calculator is a good Phase 2 idea). |
| [Sahilll15/Cricket_Scorer](https://github.com/Sahilll15/Cricket_Scorer) | Django | MIT | 4 | 2026-06-28 | Matches, live score, scorecards. | Stores running totals directly on `Batter`/`Bowler` rows (the opposite of event sourcing); `tests.py` is empty. | Nothing; it's an example of the design we're avoiding. |
| [soham2k06/ballbyball](https://github.com/soham2k06/ballbyball) | Next.js / TypeScript | **none** | 2 | 2026-07-19 (658 commits) | Ball events, teams, player stats, Google login. | No tests. | Nothing (no licence = all rights reserved). UI inspiration only. |
| [singhraj09293/ScoreKar](https://github.com/singhraj09293/ScoreKar) | Flutter, offline | **none** | 1 | 2026-11-24 | Box/gully scoring, big one-tap buttons, Player-of-the-Match share card. | A few unit tests. | UI ideas only (one-handed button layout, POTM card for Phase 2). |
| [altafjava/gully-cricket-score-board](https://github.com/altafjava/gully-cricket-score-board) | React | **none** | 42 | 2022-01-14 | Simple single-match scoreboard. | No tests. | Nothing. |
| [ryasmi/Scorebook](https://github.com/ryasmi/Scorebook) | JS library | **none** | 27 | archived 2017 | Early scoring library. | One test file. | Nothing. |

Also checked: about eight NRR calculator repos (all trivial; none handle the all-out rule
cleanly) and the **Cricsheet** ball-by-ball JSON format (cricsheet.org). Cricsheet is a
data specification, not code; we'll reuse its field naming where it fits, and add a
Cricsheet-style export later.

### 1.2 Licence notes

- **AGPL-3.0 (open-innings):** the strongest licence there is. Running modified code as a
  web service obliges you to offer the full source to its users. Don't copy code from it.
  Reading it to learn the design is fine.
- **GPL-3.0 (CricketOps, cricfunboard):** copying code into our app would make the whole
  app GPL on distribution. Avoid.
- **No licence (ballbyball, ScoreKar, gully-score-board, Scorebook):** all rights reserved;
  we can't legally reuse the code.
- **MIT (danielflower, cricscore):** safe to port logic and tests with a copyright notice
  in a `NOTICE` file.

### 1.3 Recommendation: build from scratch in Django, borrowing ideas

**Build our own.** Nothing is forkable: the one excellent engine is TypeScript and AGPL,
the Django projects are weak, and no project covers tournaments, NRR, leaderboards
and scoring together.

What we borrow:

1. **From open-innings (ideas only):** the pure `apply(state, event)` fold; laws as
   named sets in one module; **strict mode on write, lenient replay mode on read**
   (a rule tightened later never breaks an old scorecard); client-minted UUID per ball
   for idempotent offline sync; "correct any ball by replaying".
2. **From cricscore (MIT, port):** rule-flag names and its ~30 gully-rule test scenarios,
   rewritten as pytest cases.
3. **From danielflower (MIT, pattern):** golden-scorecard end-to-end tests. We'll do the
   same with real Qlutch matches taken from CricHeroes.

---

## 2. Stack (confirmed, with versions)

| Concern | Choice | Notes |
|---|---|---|
| Language | Python 3.13 | |
| Framework | **Django 5.2 LTS** | The current LTS (supported to April 2028). Move to 6.2 LTS after it ships in April 2027. |
| DB | PostgreSQL 16+ | |
| UI | Django templates + HTMX 2 + Tailwind CSS (standalone CLI via `django-tailwind-cli`, no Node toolchain) | The scorer screen is the one small vanilla-JS island, needed for offline (section 7). |
| Auth | django-allauth (Google only) | Uses only basic profile scopes, so no Google app verification review. |
| API | Django REST Framework, `/api/v1/`, OpenAPI schema via drf-spectacular | Session auth for the web app; JWT (djangorestframework-simplejwt) for native clients, issued by exchanging a Google ID token. |
| Live | HTMX polling every 4 s with ETag/304 | Channels only if polling load ever becomes a problem. |
| Static / media | WhiteNoise for static files; Cloudflare R2 (S3-compatible) for profile photos | Serverless disks are ephemeral, so photos can't live on the web server. |
| Deploy | **Vercel** (Next.js landing at `/`, Django as a Python function in `bom1`, joined by rewrites) + **Neon** Postgres (pooled) | Neither sleeps the way Render's free tier does; Neon wakes in about a second. Vercel Pro for commercial use. |
| Quality | ruff, pytest, pytest-django, Hypothesis, coverage, Playwright (e2e), GitHub Actions CI | |
| Time zone | `Asia/Kolkata` | |

---

## 3. Architecture

```
qlutch_app/
  config/                 settings (base/dev/prod), urls, wsgi/asgi
  scoring/                PURE PYTHON. No Django imports. Exhaustively unit-tested.
    rules.py              Rules dataclass + law sets (which dismissals are legal off a wide, etc.)
    events.py             BallEvent / Setup dataclasses (the engine's input)
    state.py              MatchState / InningsState (the engine's output)
    engine.py             apply(state, event, mode) -> state ; replay(setup, events) -> state
    scorecard.py          batting/bowling cards, FoW, partnerships, over-by-over from state
    nrr.py                net run rate (ball-based integer maths)
    fixtures.py           round robin (circle method), groups, knockout bracket
    mvp.py                MVP points from per-match lines + weights
    errors.py             ScoringError(code, scorer_friendly_message)
  core/                   Sport enum (seam), permissions (one module used by views AND API), base models, audit
  accounts/               User, PlayerProfile, allauth adapters, profile views
  teams/                  Team, TeamMembership, TeamInvite, captain views
  tournaments/            Tournament, TournamentRules, Registration, Stage, Group, fixture services, awards
  matches/                Match, MatchSquad, Innings, Ball, ScorerAssignment, BallEditLog
                          services.py: record_ball, undo_last_ball, edit_ball, recompute_match
  stats/                  PlayerMatchStats, InningsSummary, TeamStanding (all cached + rebuildable)
                          services.py: rebuild_match_stats, rebuild_standings; leaderboard queries
  api/                    DRF v1: serializers + thin viewsets that call the same services
  templates/, static/     Tailwind, HTMX, scorer.js, service worker, manifest
```

**Layering rule:** views and API viewsets do only HTTP work (parse the request, check
permissions, call a service, render the result). Services own transactions and DB I/O.
The `scoring` package owns cricket logic and is called only from services. The web UI
and the API therefore share one code path.

**Data flow for one ball:**

```
scorer taps "4" ─► POST (ball UUID, expected seq) ─► matches.services.record_ball()
   ├─ lock Innings row (select_for_update)
   ├─ UUID already stored? → return the stored result (idempotent)
   ├─ seq != expected?      → 409 Conflict (client re-syncs)
   ├─ engine.replay(rules_snapshot, stored_balls) → state; engine.apply(state, new, strict)
   ├─ insert Ball; bump Innings.version
   └─ rebuild cached rows for this match (PlayerMatchStats, InningsSummary)
        └─ if the match is now complete → rebuild TeamStanding for its group
```

Replaying a whole innings for every ball is cheap: at most ~60 deliveries in a 6-over
match, well under a millisecond. Replaying keeps the code simple and makes the cache
impossible to drift.

---

## 4. Scoring engine design

### 4.1 Input: a ball event names everything explicitly

Each event carries **striker, non-striker and bowler** IDs. The engine checks that they
agree with the state (for example, a dismissed batter can't reappear and the bowler can't
change mid-over) instead of inferring them. This keeps undo, edits and replays trivial.

```
BallEvent(
  id: UUID, kind: DELIVERY | RETIREMENT | PENALTY,   # retirements/penalties happen between balls
  striker, non_striker, bowler,
  runs_off_bat: 0-7, is_boundary: bool,              # a "4" all-run vs a boundary 4
  extra: NONE | WIDE | NO_BALL | BYE | LEG_BYE,
  extra_runs: int,                                   # runs run on a wide / byes / leg-byes
  overthrow_runs: int,
  penalty_runs: int, penalty_to: BATTING | FIELDING,
  wicket: None | Wicket(type, player_out, fielder, crease_end)
)
```

### 4.2 Rules (all on `TournamentRules`, overridable per match, frozen at the toss)

`overs_per_innings`, `players_per_side`, `max_overs_per_bowler`, `wide_runs`,
`wide_rebowl`, `no_ball_runs`, `no_ball_rebowl`, `free_hit`, `last_batter_bats_alone`,
`retire_at_runs` (nullable), `retired_may_return`, `tie_handling`
(SUPER_OVER | SHARED | BOWL_OUT), `super_over_overs` (default 1),
`super_over_wickets` (default 2), `ball_type`, `points_win/tie/no_result/loss`,
`mvp_weights` (JSON).

**Changing rules later (the "easily changeable" requirement):**
- Adding a house rule (e.g. "ball hits the roof on the full = out") means one new field
  on `TournamentRules`, one new field on `scoring.rules.Rules`, one branch in the engine,
  and tests. No other module changes.
- `Match.rules_snapshot` (JSON) is written at the toss, so editing a tournament's rules
  never rewrites completed matches.
- Replay mode tolerates stored balls that a later rule would reject: it records a
  `violation` for the admin instead of failing to render.

### 4.3 What the engine handles

Runs 0–6 (plus 7 for rare all-run cases); wides with runs; no-balls with runs off the bat,
byes or leg-byes; byes; leg-byes; overthrows (credited to the bat if struck, otherwise to
the extra type); penalty runs to either side; all dismissals with legality checked against
the delivery (stumped and hit wicket allowed off a wide; only run out and obstructing off
a no-ball or free hit); run out at either end, including off extras; retired hurt (not a
wicket, may return) and retired out (a wicket); timed out; strike rotation (odd runs and
end of over, including runs on wides and byes); bowler rules (no consecutive overs, quota,
changing bowler mid-over only on injury); new batter selection; last batter bats alone;
retire at N runs; innings end (all out, overs done, target reached mid-over); target and
required rate; super over (as extra innings, flagged); abandoned/no result; and result
text ("won by 3 wickets (5 balls left)").

### 4.4 Engine test suite (pytest + Hypothesis)

- **Law-by-law tests**, one class per area: extras, each dismissal type, strike, bowler,
  innings end, chase, super over, retirements, last batter alone. Target ≥ 200 cases and
  **100% branch coverage** of `scoring/`.
- **Tricky sequences**: wicket on the last ball of an over (the new batter goes to the
  non-striker's end); run out of the non-striker off a wide with 1 run; a no-ball hit for
  six followed by a free hit called wide (free hit carries over); a chase won on a wide;
  last batter alone, then out; a retired-hurt batter returning at the fall of the next
  wicket; a bowler injured mid-over; a tie followed by a super over, then a tied super
  over.
- **Property tests (Hypothesis)** over random valid sequences:
  `team runs == sum(batter runs) + extras`, `legal balls ≤ overs × 6`,
  `wickets ≤ players − 1` (or `players` when the last batter bats alone),
  `replay(events[:-1]) == undo(replay(events))`, and editing ball *k* then replaying
  equals scoring that corrected sequence fresh.
- **Ported scenarios** from cricscore (MIT), credited in `NOTICE`.
- **Golden scorecards:** re-enter 3 past Qlutch matches ball by ball from CricHeroes and
  assert every batter's, bowler's and extras line matches exactly.
- **NRR tests:** all-out teams are charged the full over quota; overs are converted from
  balls (5.3 overs = 33 balls, not 5.3); abandoned matches are excluded; super overs are
  excluded; worked examples checked against an ICC-published case.

---

## 5. Models (final list for Phase 1, with the Phase 2 seams)

`(c)` = cached/derived and rebuildable from `Ball` rows. `P2` = designed now, built in
Phase 2. Every model gets `created_at`/`updated_at`.

### accounts
- **User**: custom `AbstractUser` (email as the identifier, from Google).
- **PlayerProfile**: `user` (1:1, **nullable** for Phase 2 claimable imports, but Phase 1
  squad selection requires it to be set), `display_name`, `phone` (private), `photo`,
  `playing_role` (BAT/BOWL/AR/WK), `batting_hand`, `bowling_style`, `area`,
  `looking_for_team` (bool; the P2 board uses it), `slug`.

### core
- **Sport** (`TextChoices`, only `CRICKET` for now). A `sport` field sits on `Tournament`,
  `Team` and `Match`; cricket-only tables (`Innings`, `Ball`) hang off `Match`.
- **AuditLog**: actor, action, object reference, before/after JSON. Admin edits write here.

### teams
- **Team**: `name`, `slug`, `sport`, `logo`, `home_area`, `created_by`. (Phase 3 adds a
  nullable `organization` FK; nothing blocks that.)
- **TeamMembership**: team, player, `role` (CAPTAIN/VICE/PLAYER), `status`
  (ACTIVE/LEFT), `joined_at`. Unique active membership per (team, player).
- **TeamInvite**: team, `token` (random, URL-safe), `created_by`, `expires_at`,
  `max_uses`, `uses`. The WhatsApp share link is `/join/<token>/`.

### tournaments
- **Tournament**: `name`, `slug`, `sport`, `venue`, `starts_on`/`ends_on`, `status`
  (DRAFT/REGISTRATION/LIVE/COMPLETED), `entry_fee`, `max_teams`, `is_public`,
  `format` (ROUND_ROBIN / GROUPS_KNOCKOUT / KNOCKOUT).
- **TournamentRules**: 1:1 with Tournament; the fields in section 4.2.
- **Registration**: tournament, team, `status` (PENDING/APPROVED/REJECTED/WITHDRAWN),
  `payment_status` (UNPAID/PAID/WAIVED), `paid_marked_by`, `paid_at`, `squad` (M2M to
  PlayerProfile, the registered tournament squad). P2 adds a `Payment` row (Razorpay).
- **Stage**: tournament, `kind` (LEAGUE/GROUP/SEMI/FINAL/…), `order`, `name`.
- **Group**: stage, `name` (A/B), teams (M2M through `GroupTeam` with `seed`).
- **Award**: tournament, `kind` (PLAYER_OF_TOURNAMENT/TOP_BATTER/TOP_BOWLER/…), player,
  `computed_value`, `is_override`, `override_reason`, `awarded_by`.

### matches
- **Match**: tournament (nullable for friendlies), stage, group, `sport`, `number`,
  `team_a`/`team_b` (nullable until known), `team_a_source`/`team_b_source` (e.g.
  "Winner SF1", "A1") for knockout placeholders, `scheduled_at`, `venue`, `status`
  (SCHEDULED/TOSS/LIVE/INNINGS_BREAK/COMPLETED/ABANDONED), `toss_winner`,
  `toss_decision`, `rules_snapshot` (JSON), `rules_override` (JSON),
  `result_type` (WIN/TIE/NO_RESULT/ABANDONED/AWARDED), `winner`, `result_text`,
  `decided_by` (NORMAL/SUPER_OVER/BOWL_OUT/SHARED), `player_of_match`.
- **ScorerAssignment**: match, user, `assigned_by`, `active`. (Granting a captain scoring
  rights for a match is just another assignment.)
- **MatchSquad**: match, team, player, `is_playing` (XI vs bench), `batting_order`
  (optional), `is_captain`, `is_keeper`. Validated as a subset of the registered squad.
- **Innings**: match, `number` (1, 2, then 3–4 for super overs), `is_super_over`,
  `batting_team`, `bowling_team`, `target` (nullable), `status`, `version` (int, bumped on
  every change; drives polling ETags and offline conflict checks).
- **Ball** (the append-only log): `id` (UUID, **minted by the client**; the idempotency
  key), innings, `seq` (unique per innings), `kind`, `striker`, `non_striker`, `bowler`,
  `runs_off_bat`, `is_boundary`, `extra`, `extra_runs`, `overthrow_runs`,
  `penalty_runs`, `penalty_to`, `wicket_type`, `player_out`, `fielder`, `crease_end`,
  plus engine-filled display fields `over_number` and `ball_in_over`, plus `scored_by`,
  `client_recorded_at`, `server_recorded_at`, `edited` (bool).
  Constraints: `UNIQUE(innings, seq)` and a CHECK that the wicket fields are consistent.
- **BallEditLog**: ball, editor, `action` (EDIT/DELETE/INSERT), `before`/`after` JSON,
  `reason`.

### stats (all `(c)`)
- **InningsSummary**: innings 1:1, `runs`, `wickets`, `legal_balls`, `extras` breakdown,
  `fall_of_wickets` (JSON), `partnerships` (JSON), `overs` (JSON, over by over).
- **PlayerMatchStats**: match, player, team, plus batting (`runs`, `balls`, `fours`,
  `sixes`, `out`, `dismissal_text`, `batting_position`), bowling (`legal_balls`,
  `runs_conceded`, `wickets`, `dots`, `maidens`, `wides`, `no_balls`), fielding
  (`catches`, `stumpings`, `run_outs_direct`, `run_outs_assist`), `mvp_points`.
- **TeamStanding**: group (or stage), team, `played`, `won`, `lost`, `tied`,
  `no_result`, `points`, `runs_for`, `balls_faced`, `runs_against`, `balls_bowled`,
  `nrr` (Decimal, 3 dp), `position`.

### Changes made while building M2
- **`Ball` belongs to `Match`, not `Innings`** (`UNIQUE(match, seq)`, deferred so an
  inserted ball can shift later ones). The engine decides where an innings ends, and an
  edit to an early ball can move that boundary. `Innings` rows are derived, like the
  stats tables, and `Ball.innings_number`/`over_number`/`ball_in_over`/`mark` are filled
  in from the replay. So the API's ball endpoints become `matches/{id}/balls` and
  `matches/{id}/balls/last`.
- **`version` lives on `Match`** (the row that is locked for every write).
- **Overthrows are part of `runs`** (or `extra_runs`), as in the engine; there is no
  separate `overthrow_runs` column.
- **Fielders:** `fielder` plus `second_fielder` (one run-out assist). Three fielders on
  one dismissal is refused with a clear error.
- **A plain league is a LEAGUE stage with one group**, so `TeamStanding` always hangs off
  a `Group`, and `Group.manual_order` stores the admin's tiebreak decision.
- **Abandoned** is a match status; the result type is then `no_result` unless a result
  already stood. **Awarded** matches count as a win with no effect on NRR.
- `Match.bowl_out_winner` stores a bowl-out result for the engine.

### Phase 2 (designed, not built)
- **TeamRequest**: `kind` (PLAYER_SEEKS_TEAM / TEAM_SEEKS_PLAYER / INVITE / JOIN_REQUEST),
  `from_player`, `team`, `roles_needed`, `area`, `message`, `status`, `expires_at`.
- **Payment**: registration, `provider` (RAZORPAY), `order_id`, `payment_id`, `amount`,
  `status`, `raw_webhook` (JSON).
- **ProfileClaim**: profile (one with no user), `token`, `invited_contact`, `claimed_by`,
  `claimed_at`. The user always opts in; we never create an account on someone's behalf.
- **Notification**: user, `kind`, `payload`, `channel` (EMAIL/WHATSAPP_LINK), `sent_at`.
- Career stats need no new tables: they aggregate `PlayerMatchStats` across tournaments.

---

## 6. Feature design notes

### 6.1 Roles and permissions (`core/permissions.py`, used by views and API alike)
- **Admin:** `is_staff` plus the "Qlutch admin" group. Full control, edits any ball.
- **Scorer:** has an active `ScorerAssignment` for the match. Can record and undo balls in
  that match while it is live; cannot edit past overs (admin only).
- **Captain:** an active captain membership of the team. Manages the team, invites,
  registration and the match squad before the toss.
- **Player:** owns their profile.
- **Viewer:** anonymous. Read-only public pages and public `GET` API endpoints. Phone
  numbers are never serialised to the public.

### 6.2 Fixtures (`scoring/fixtures.py`, pure, then saved by a service)
- Round robin by the circle method; balanced so no team plays twice in a row where avoidable.
- Groups: snake seeding into N groups, round robin inside each.
- Knockouts: top 2 per group gives semis A1 v B2 and B1 v A2; a single league gives
  1 v 4 and 2 v 3; then the final. Placeholder sources fill in automatically when the
  feeder matches complete.
- After generation the admin can swap teams, reorder matches and change times. Edits are
  blocked once a match has started.

### 6.3 Points table and NRR
NRR = (runs scored ÷ overs faced) − (runs conceded ÷ overs bowled), summed over the
tournament, with all overs computed from **balls ÷ 6**. A team bowled out is charged the
full over quota. No-result and abandoned matches count for points but are excluded from
NRR. Super-over runs are excluded. Ties in the table are broken by points, then NRR, then
head-to-head, then a stored admin decision.

### 6.4 Leaderboards and the proposed MVP formula
Leaderboards (public, free): most runs, most wickets, best strike rate (min 18 balls
faced, configurable), best economy (min 3 overs, configurable), most sixes, catches, and
MVP.

**Proposed MVP points** (defaults, tunable per tournament, sized for 6-over cricket):

| Batting | Bowling | Fielding |
|---|---|---|
| +1 per run | +20 per wicket | +8 per catch |
| +1 per four, +2 per six | +1 per dot ball | +10 per stumping |
| Strike-rate term: +0.5 × (runs − 1.25 × balls) (rewards scoring faster than 7.5 an over; can go negative) | Economy term: +0.5 × (1.5 × legal balls − runs conceded) (rewards conceding less than 9 an over) | +10 direct run out, +5 assist |
| +10 bonus at 30 runs | +10 maiden; +10 bonus at 3 wickets | |

Before launch I'll calibrate these weights against the golden-scorecard matches so the
top 3 "feel right" to Aaditya.

### 6.5 Awards
When the admin closes a tournament: Player of the Tournament is the top total MVP; top
batter is most runs (ties broken by strike rate); top bowler is most wickets (ties broken
by economy). The admin can override any award, with a reason.

### 6.6 Admin tools
Built as custom staff pages, not just the Django admin. **Edit ball**, **delete ball** and
**insert missed ball** each run the engine replay in lenient mode, show the new scorecard
as a preview (old vs new totals), then commit inside a transaction, write a `BallEditLog`
entry, and rebuild the match stats and standings. Staff can also reassign scorers, correct
squads, and set a result manually (abandoned, awarded, bowl-out winner).

---

## 7. Scorer UI and offline sync

- **One-handed layout:** the score strip at the top; a big run pad 0, 1, 2, 3, 4, 6 within
  thumb reach; Wide, No-ball, Bye, Leg-bye toggles that modify the next tap; a Wicket
  button opens a bottom sheet (type, then who's out, then the fielder, then the new
  batter); a large Undo button. Confirmation only for wickets and innings end.
- **Offline (the honest version):** HTMX alone can't queue requests while offline, so the
  scorer screen is a small vanilla-JS island (`static/js/scorer.js`):
  1. Each tap creates a ball with a **UUID** and `expected_seq`, writes it to an
     **IndexedDB** outbox, and updates a provisional on-screen score (simple arithmetic,
     marked "unsynced").
  2. A sync loop sends the outbox **in order** to `POST /api/v1/matches/{id}/balls/` (built
     in M8 with match ids; see the M8 notes).
     A duplicate UUID returns the stored ball (so a retry is safe); a `seq` mismatch
     returns 409, and the client pulls the server's ball list and shows a "resolve"
     prompt. In practice that only happens if two people score the same match.
  3. Undo while offline removes the newest unsynced ball locally. If that ball has already
     synced, undo is itself queued as a `DELETE` carrying `expected_seq`.
  4. The service worker precaches the scorer shell and the match data (squads, rules) when
     the match opens, so a page reload with no signal still works.
  5. The **server engine stays the authority.** If it rejects a queued ball (say, an
     illegal dismissal), syncing stops at that ball and the scorer fixes it.
- Live viewers poll a fragment every 4 s. The endpoint returns `304 Not Modified` while
  `Innings.version` hasn't changed, so idle polling costs almost nothing.

---

## 8. URLs (web) and API

**Public:** `/` (live and upcoming), `/t/<slug>/` (overview, fixtures),
`/t/<slug>/table/`, `/t/<slug>/leaders/`, `/m/<id>/` (live summary, polls),
`/m/<id>/scorecard/`, `/m/<id>/overs/`, `/p/<slug>/` (player profile),
`/teams/<slug>/`.

**Logged in:** `/accounts/…` (allauth), `/me/` (edit profile), `/teams/new/`,
`/teams/<slug>/manage/`, `/join/<token>/`, `/t/<slug>/register/`,
`/m/<id>/squad/` (captain), `/score/` (my assigned matches),
`/score/<match_id>/` (toss → XIs → scoring → innings break → result).

**Staff:** `/staff/tournaments/…` (create, rules, registrations, mark paid, fixtures,
close and awards), `/staff/m/<id>/balls/` (edit, delete, insert with preview),
`/staff/m/<id>/scorers/`, `/staff/m/<id>/squads/`.

**API `/api/v1/`:** `auth/google/` (ID token → JWT pair), `auth/refresh/`,
`tournaments/`, `tournaments/{slug}/table|leaders|fixtures`, `matches/{id}`,
`matches/{id}/live` (ETag), `matches/{id}/scorecard`, `players/{slug}`,
`teams/{slug}`, plus the scoring endpoints: `matches/{id}/toss`,
`matches/{id}/squads`, `innings/{id}/balls` (GET/POST),
`innings/{id}/balls/last` (DELETE = undo), `matches/{id}/result`.
The OpenAPI schema is published at `/api/v1/schema/`.

---

## 9. Milestones (build order and acceptance criteria)

Each milestone ends with a passing CI run plus a short demo/summary. The API endpoints for
each feature ship in the same milestone as its HTML views.

| # | Milestone | Acceptance criteria |
|---|---|---|
| **M0** | Project skeleton | `uv`-managed project; Django 5.2 + Postgres via docker-compose; settings split; ruff + pytest + coverage in GitHub Actions; Tailwind building; health-check page; `NOTICE` file. |
| **M1** | **Scoring engine + tests** (`scoring/`, pure Python) | Everything in section 4.3; ≥ 200 tests; 100% branch coverage on `scoring/`; Hypothesis invariants pass; NRR, fixtures and MVP modules tested; 3 golden scorecards match CricHeroes exactly. **I'll check in with you after M1 before building on top of it.** |
| **M2** | Models, migrations, services, Django admin | All Phase 1 models; `record_ball`/`undo`/`edit`/`recompute` services; test that "edit ball 7 then recompute" equals a fresh replay of the corrected log; idempotency and `seq`-conflict tests; caches can be rebuilt from scratch with `manage.py rebuild_stats`. |
| **M3** | Scorer UI (online first) | Toss, XIs, scoring, undo, wicket sheet, innings break, super over, result. A full 6-over match can be scored on a 375 px phone viewport one-handed (Playwright e2e). |
| **M4** | Public match views | Live summary polling with 304s; full scorecard, over-by-over, partnerships and FoW match the engine output; pages pass a mobile Lighthouse accessibility check (≥ 90). |
| **M5** | Tournaments and fixtures | Create a tournament with rules; registrations, approval, mark paid; generate round-robin, groups and knockouts; manual edits; scorer assignment; knockout placeholders fill in automatically. |
| **M6** | Points table, leaderboards, awards | NRR matches hand-calculated examples; table updates when a match completes or a ball is edited; leaderboards with minimum qualifications; MVP; close tournament → awards with override. |
| **M7** | Auth, profiles and teams | Google login; profile with private phone (visibility tests per role); create a team; invite link → WhatsApp share → join; captain transfer; **squad selection only allows signed-in players**; JWT exchange endpoint. |
| **M8** | PWA and offline | Manifest + service worker; installable; Playwright test: go offline mid-over, score 8 balls including a wicket and an undo, reload the page, reconnect, and get exactly 8 server balls in the right order with no duplicates; retry storm test (each request sent 3×) leaves no duplicates. |
| **M9** | Deploy | `vercel.json` rewrites + Neon; prod settings (HTTPS, HSTS, secure cookies, CSRF, `ALLOWED_HOSTS`); R2 media; Sentry (free tier) for errors; daily DB backup confirmed restorable; seed command for a demo tournament. |
| **M10** | Pilot (section 11) | Go/no-go decision with Aaditya. |

**M3 build notes.**
- The scorer screen is stateless: the stage and the next pick come from the ball log plus a few
  query parameters, so a reload or a second device always shows the truth.
- Undo is always one tap on the pad, and also works from the innings break and the result.
- A bowler change mid-over is only allowed through "Bowler injured" (the engine's rule).
- There is no "timed out" button yet; it is rare in box cricket and can be added to the More sheet.
- Sign-in is a plain email/password page until Google login arrives in M7 (done: see M7).

**M4 build notes.**
- Public pages read the engine's replay directly rather than `InningsSummary`: the cached
  rows don't record who is on strike or whether a "4" was a boundary, and a box-cricket
  replay takes milliseconds. `InningsSummary` stays for leaderboards and stats (M6).
- Polling: ETag = `Match.version` (the plan said `Innings.version`; the match-level version
  already bumps on every ball, edit and result change). Fragments are cached per version.
- Mobile Lighthouse accessibility, checked locally with `npx lighthouse@12`: 100 on `/`,
  live, result, scorecard and overs pages. It is not in CI.
- Raised the contrast of secondary text to at least 4.5:1 (scorer screens too).
- The DRF endpoints for these pages arrive with the API milestone, as agreed.

**M5 build notes.**
- Staff enter teams into tournaments in M5; captains entering their own teams
  (`/t/<slug>/register/`) arrives with captain accounts in M7. Teams themselves are still
  created in the Django admin until then.
- Knockout placeholders are stored as their labels in `team_a_source` / `team_b_source`
  and parsed back by `parse_slot`; no schema change. A team picked by hand replaces the
  label, so it no longer changes with results.
- A group or league counts as finished when every match in it is completed or abandoned;
  positions then come from `TeamStanding` (including `manual_order` tie-breaks).
- If a team in a not-yet-started match changes (by hand or because a result was undone),
  that team's picked XI for the match is cleared.
- MVP weights stay in the Django admin (JSON) until the awards work in M6 (done: see M6).
- Draft tournaments are hidden from the public; staff see a preview.

**M6 build notes.**
- Leaderboards are computed on request from `PlayerMatchStats` totals (rates from totals,
  not averaged per match); no new tables. Each board shows the top 5.
- Ties: runs → strike rate; wickets → economy; MVP → runs, then wickets; then name.
- Best fielder counts catches, stumpings and run outs (direct and assists).
- Which teams "go through" on the table is read from the knockout placeholders, so a
  plain league with no play-offs marks nobody.
- Closing works with matches still unplayed (with a warning); awards can be recomputed
  any time and overrides survive. The status chips can still set "Completed" without
  awards.
- Changing the points system on the rules form rebuilds every group's table.
- MVP weights now have a staff form; the Django admin JSON still works.

**M7 build notes.**
- Players sign in with Google only (allauth, `SOCIALACCOUNT_ONLY`). Our own sign-in page
  keeps a folded email + password form for staff and demo accounts, as agreed; allauth's
  local sign-up is closed. An existing account with the same email is linked on first
  Google sign-in.
- Phone visibility: the player, admins, and the captain of any team the player is an
  *active* member of. Teammates and other captains never see it.
- A captain hands over by making someone else captain; they become vice-captain. A captain
  can't leave or be removed until they hand over.
- Invite links last 14 days / 20 joins; making a new link expires the old ones.
- Captain XI page lists players in name order; batting order is that order (the scorer
  can still set it at the toss). Unsigned players are shown but disabled.
- JWT exchange verifies the Google ID token ourselves with PyJWT against Google's JWKS
  (signature, issuer, audience, expiry, verified email) instead of adding google-auth.
- Not in M7: profile photos (need R2 storage), a delete-my-account flow, the rest of
  `/api/v1/`.

**M8 build notes.**
- Online with nothing waiting, the scorer is the same HTMX screen as before. Offline, or
  while balls wait to sync, `static/js/offline.js` draws the panel itself and queues taps
  in IndexedDB; it hands back to the HTMX screen once the queue is empty.
- The offline score is not "simple arithmetic": `static/js/scoring-engine.js` is a small
  port of the engine's delivery path (strike, overs, free hit, retire rule, bat-alone,
  maidens, innings end). `matches/tests/test_offline_parity.py` plays ~1,000 random
  innings in Python and checks the JS result field by field after every delivery.
- Offline covers deliveries only. Retire, penalty, bowler change, the toss and the next
  innings need a signal; the screen says so ("Innings over: connect to carry on").
- The API uses match ids, not innings ids: `GET /api/v1/matches/<id>/scoring/` (the
  snapshot the browser starts from), `POST .../balls/` `{id, expected_seq, event}`, and
  `POST .../undo/` `{ball_id}` (a POST rather than a DELETE, so it carries a body). The
  page embeds the same snapshot, so going offline needs no extra request.
- Undo offline drops a ball that was never sent. A ball that was sent (even if the answer
  was lost) is undone on the server by id; a resent undo answers `undone: false`, and a
  late copy of an undone ball is refused (`ball_undone`), so neither can remove or restore
  a second ball. Offline undo reaches back one synced ball (the snapshot carries the
  innings before the last ball).
- A refused ball (422) or a sequence conflict (409, someone else scored) stops syncing and
  offers "Discard them and reload". 5xx and network errors retry with backoff.
- Service worker at `/sw.js`: scorer pages network-first with the last copy as fallback;
  static files served from cache and refreshed in the background. The page also saves
  itself and its assets into the cache on load, so the first visit already works offline.
- PWA icons are drawn by a short Pillow script (a tennis ball on the night background).

---

## 10. Risks and mitigations

| Risk | Mitigation |
|---|---|
| **Scoring correctness** | Pure engine, 100% branch coverage, property tests, golden scorecards from real matches; totals are never stored by hand, only rebuilt from balls. |
| **Offline sync: duplicates and ordering** | Client UUID as the idempotency key; `UNIQUE(innings, seq)`; `expected_seq` gives optimistic concurrency; ordered outbox; server engine is the authority; e2e offline tests. |
| **Scorer errors on match day** | Big targets, confirmation for wickets, Undo always visible, a "last 6 balls" strip to spot mistakes, admin edit-any-ball with preview and audit log. |
| **Login-required friction** (a player turns up without having signed in) | Squads lock 24 h before the match, with a dashboard showing captains which players haven't signed in; a sign-in QR code at the turf (Google sign-in takes ~30 s); an admin can swap in a substitute who signs in on the spot. If this still hurts in the pilot, revisit the "unclaimed profile" option (the schema already allows it). |
| **Two people scoring the same match** | One active scorer per match by default; a second device gets read-only mode unless the admin hands over. |
| **Rules changing mid-season** | Rules are frozen per match at the toss; replay mode tolerates old balls. |
| **Polling load at finals** | ETag/304s plus a short cache on the fragment. 300 viewers at 4 s is ~75 requests/s of mostly 304s, which one small instance handles. |
| **Privacy (India DPDP Act 2023)** | Collect only needed data; phone hidden from the public; a delete-my-account flow; consent text at sign-up. |
| **Scope creep** | Phase 2 and 3 items stay as models/design notes only. |

---

## 11. Pre-launch test plan

1. **Automated:** engine unit and property tests, service integration tests, API tests,
   permission matrix tests (every role × every endpoint), and Playwright e2e on a mobile
   viewport, including offline.
2. **Golden replays:** re-score 3 completed Qlutch matches from CricHeroes ball by ball;
   every batting, bowling, extras and FoW line must match.
3. **Parallel live scoring:** score **at least 2 real matches** (ideally a full tournament
   day) on the app while the usual scorer uses CricHeroes or paper. Afterwards a
   `compare_scorecards` command prints a field-by-field diff. Any mismatch gets a root
   cause (our bug vs a scorer mistake on either side) and, if it's ours, a regression test.
4. **Offline drill:** at the turf, switch the scorer's phone to airplane mode for 2 overs,
   then reconnect; check there are no lost or duplicated balls.
5. **Go-live gate:** zero unexplained diffs across two consecutive match days, and
   Aaditya signs off. CricHeroes stays as the backup for the first live tournament.

---

## 12. Out of scope for Phase 1
Razorpay, the "looking for a team" board, cross-event career pages, notifications, share
image cards, profile claiming, Play Store packaging (TWA via Bubblewrap is Phase 2),
native apps, companies, multi-sport, sponsors. The models above leave room for all of them.
