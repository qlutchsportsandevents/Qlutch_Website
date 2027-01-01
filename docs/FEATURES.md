# What Qlutch can do

## Watching matches

- See every match at a glance, with a score that updates every few seconds.
- See the batters at the crease and the balls of the current over.
- Open the full scorecard or the over-by-over view.
- While a match is live, the page refreshes every 4 seconds, but only when the tab is open.
  If nothing has changed, the server sends back a short "no change" reply to save data.
- Public pages: `/` for all matches, `/m/<id>/` for a summary, `/m/<id>/scorecard/`
  and `/m/<id>/overs/`. Private tournaments are hidden.

Every number comes from replaying the list of balls, so the public page and the scorer
always show the same thing.

## Running a tournament

Staff open `/staff/` to manage tournaments.

1. **New tournament:** set the details, format and rules.
2. **Teams:** add or withdraw teams, mark fees as paid or waived, and set each squad.
3. **Fixtures:** make the matches. You can set a start time and the gap between matches to
   schedule them all at once. You can make fixtures again until the first toss.
4. **Each match:** add scorers by email, change teams, time or venue, or move a match.
   Everything locks at the toss.

Formats: round robin (optionally with a final, semis or quarters), groups plus knockouts,
or a seeded straight knockout for up to 32 teams. Knockout slots show where they come from,
like "A1" or "Winner SF1", and fill in by themselves when the earlier games finish.

- **Points table** at `/t/<slug>/table/`. It updates when a group match finishes or a ball
  is edited. Teams that go through are highlighted.
- **Leaders** at `/t/<slug>/leaders/`. Strike rate and economy only count players who have
  faced or bowled the minimum number of balls.
- **Awards** at `/staff/t/<slug>/awards/`. Closing a tournament works out Player of the
  Tournament, Top batter, Top bowler and Best fielder. Staff can give an award to someone
  else with a reason.
- **MVP points** at `/staff/t/<slug>/mvp/`. Change the points system, and saving re-scores
  every match already played.
- **Other organisers** get their own space at `/staff/organisers/`. They only see their own
  tournaments, and each one has a public page at `/o/<slug>/`.

## Scoring a match

Log in with a scorer account and open `/score/`. Pick the squads, the toss, the openers and
the bowler, then score the balls. Wickets, extras, retirements and penalties are in the
pad's sheets. The ball that ends an innings or the match asks you to confirm. **Undo** takes
back the last ball, even after the result. Admins can score any match. Anyone else needs to
be added as a scorer for that match.

The scoring pad knows box-cricket rules, like short overs, retiring at a set number of runs,
and the last batter batting alone.

### Offline scoring

- The scorer keeps working with no signal. Each tap is saved on the phone and sent in order
  when the signal comes back. A bar at the top shows how many taps are waiting.
- Offline you can score balls, wickets and extras, pick players and undo. Retirements,
  penalties, bowler changes and starting a new innings need a signal.
- If the server rejects a waiting ball (for example, someone else already scored it), syncing
  stops. The scorer can then throw away the waiting balls and reload.
- Qlutch can be added to your home screen as an app. It opens on `/score/`.

### Other sports

Badminton, pickleball, volleyball and football have their own scoring engines in `sports/`.
The Android app follows the same rules. `sports/tests/make_vectors.py` writes test matches
that both the app and the website must score the same way.

## Accounts and teams

- **Sign in** at `/accounts/login/` with Google. A profile is made the first time you sign in.
- **Your page** at `/me/` shows your profile, your teams and the matches where you pick the
  playing XI.
- **Player pages** at `/p/<slug>/` show career stats. Only the player, staff and their
  captains can see a phone number.
- **Teams:** create one at `/teams/new/`. The captain invites players with a link, which has a
  WhatsApp share button. A new invite link cancels the old one.
- **Captain's XI:** `/m/<id>/squad/` until the toss. Players must have signed in to be picked.
- **Tournament entry** at `/captain/`: sign in, name your team, and you get a place while
  entries are open.
- **API:** `POST /api/v1/auth/google/` with a Google ID token returns login tokens.
  `POST /api/v1/auth/refresh/` renews them.

## Android app

The app is in [`mobile/`](../mobile/README.md). It scores every sport offline first. Quick
matches can be shared online with a private link at `/x/<code>/`.
