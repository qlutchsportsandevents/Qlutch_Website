# Qlutch interface system (superseded)

> **Superseded in December 2026 by the "Pit Wall" redesign.** The current design system is
> recorded in `DESIGN.md` (with `.impeccable/design.json`); tokens still live in
> `assets/css/source.css`. The old "night turf" tokens below were renamed: `night`→`carbon`,
> `turf`→`panel`, `chalk`→`steel`, `ball`→`papaya`. This file is kept for the scorer's
> reasoning (one-handed, glare, certainty), which still holds.

The source of truth for tokens and components is `assets/css/source.css`. This file records
the *why*, so new screens (public match pages in M4, tournaments in M5) stay consistent.

## Direction

**Who:** a volunteer scorer at a Chennai box-cricket turf at night, phone in one hand,
watching the game, not the screen. Floodlights, glare, sweat, a crowd shouting the score.

**Feel:** a night turf cage. Dark and calm, with one bright accent you can find without
looking. Fast and certain, never decorative.

**Signature:** the scorebook over row. One round cell per delivery, toned by what happened
(dot, runs, extra, boundary, wicket), like the pencilled row in a paper scorebook.

## Tokens

| Token | Value | Use |
|---|---|---|
| `night` | `#08110d` | Page background (the cage at night) |
| `turf` | `#0f1a14` | Raised surface: score strip, sheets, result rows |
| `turf-2` | `#16251d` | Keys, chips, list rows |
| `turf-3` | `#1f3429` | Pressed or selected |
| `chalk` | `#eef2ea` | Text. Tiers by opacity: `chalk`, `/80`, `/70`, `/60`, `/50` (the floor for text: 4.6–4.9:1 on the turf surfaces). Lower only for large or decorative marks |
| `ball` | `#d9f03c` | Tennis-ball yellow. The **only** accent: boundaries, the primary action, the winner |
| `ball-ink` | `#1a2205` | Text on `ball` |
| `leather` | `#e5484d` | Wickets, and errors. Nothing else |
| `--ease-out-snap` | `cubic-bezier(0.16, 1, 0.3, 1)` | Every enter and press |

Rules:
- Elevation is surface-colour steps (`night` → `turf` → `turf-2` → `turf-3`), not shadows or
  borders. Rings appear only for selection (`ring-ball`) and the wicket key (`ring-leather/40`).
- Yellow is scarce. If two yellow things compete on one screen, one is wrong. Allowed together:
  the 4 and 6 keys (they are one idea, "boundary").
- Red means a wicket or something went wrong. Never use it for decoration or "delete" styling
  outside those.

## Type

- System sans (`ui-sans-serif, system-ui`). Numbers use `tabular-nums` everywhere.
- Hierarchy by weight and opacity first, size second:
  - the score: very large, bold, the one focal point of the scoring screen;
  - values: semibold `chalk`;
  - names and labels: medium `chalk/70`;
  - meta: `.label` (11 px, semibold, uppercase, 0.14em tracking, `chalk/50`).
- Headings use `text-wrap: balance`.

## Layout

- Mobile first, single column, `max-w-screen-sm`. Spacing on a 4 px grid; groups `gap-2`,
  sections `px-4`, cards `p-4`/`p-5`.
- **Thumb zone:** everything tapped often lives in the bottom half: pad, primary buttons,
  sheet submit buttons (sticky). Reading content (score strip, over row) sits at the top.
- Respect `env(safe-area-inset-bottom)` on anything pinned to the bottom.
- Radii: `rounded-xl` for chips and rows, `rounded-2xl` for keys and buttons, `rounded-t-3xl`
  for sheets, `rounded-full` for over cells.

## Components

| Class | What it is |
|---|---|
| `.key` | Run-pad key: `h-16`, 2xl bold numerals. Grid of 3 |
| `.key-boundary` | 4 and 6, yellow |
| `.key-quiet` | Smaller utility keys (Undo, Wicket, More): `h-12` |
| `.key-wicket` | Leather-tinted Wicket key |
| `.chip` | Extras toggle (radio styled as a chip). Checked = chalk fill, night text. Tap again to clear (`data-toggle` in `static/js/scorer.js`) |
| `.btn` + `.btn-primary` / `.btn-secondary` / `.btn-danger` | Full-width `h-14` buttons. One primary per screen |
| `.row-btn` | A full-width choice in a list (players, teams). Checked = `turf-3` + yellow ring |
| `.label` | Small uppercase section label |
| `.cell` + `.cell-empty/-dot/-run/-extra/-boundary/-wicket` | Over-row cells, `size-10` |
| `.sheet` | Bottom sheet on native `<dialog>`; open with `data-open="<id>"`, close with `data-close` or a backdrop tap |
| `.toast` | Inline message above the pad (`turf` for info, leather for errors) |
| `.tab` | Summary / Scorecard / Overs switch on public pages; `aria-current="page"` marks the active one |
| `.card-table` | Batting and bowling cards: name column left (`<th scope="row">`, dismissal under it), numbers right, `tabular-nums` |
| `.cell-sm` | 32 px over cell for over-by-over lists |
| `.live-dot` | Slow 2 s breathing dot next to "Live" (still under reduced motion) |
| `.input` | Text inputs and selects on staff pages: `h-12`, `bg-night` (one step darker than the card, because inputs receive content), ring that turns yellow on focus |
| `.check` | Checkboxes, ball-yellow accent |

Patterns:
- **Rare choices go in sheets** (wicket details, other runs, retire, penalty). The pad only
  shows what happens most balls (Hick's law).
- **Sheets ask only what the choice needs**: the wicket sheet shows "who's out", "runs
  completed" and "fielder" only for dismissals that need them (`:has()` rules in source.css).
- **Irreversible moments confirm**, everything else is one tap plus Undo. The ball that ends
  an innings or the match shows a confirm card with the last ball spelled out.
- **Errors use names, not codes** ("Ravi can't take over mid-over…"), see `FRIENDLY` in
  `matches/scorer.py`.

## Touch targets

- At least 44 px tall (keys are 64 px, quiet keys 48 px, chips 44 px, buttons 56 px).
- The e2e test (`e2e/test_score_full_match.py`, `assert_one_handed`) enforces size and the
  bottom-half position of the pad. Keep it passing when the pad changes.

## Motion

| What | Duration | Easing |
|---|---|---|
| Key / button press | 100 ms, `scale(0.97–0.99)` | ease-out-snap |
| Newest over cell | 180 ms, scale from 0.85 + fade | ease-out-snap |
| Sheet rise (from the bottom, where the pad is) | 260 ms, backdrop fades 200 ms | ease-out-snap |
| Result card (the peak moment) | 420 ms, rise 8 px + slight scale | ease-out-snap |

- Only `transform` and `opacity` animate. Frequent actions stay near-instant.
- `prefers-reduced-motion`: animations become a 120 ms fade, press transitions are removed.
- The pad is disabled only while a ball is in flight (`hx-disabled-elt`), to stop double taps.

## Public pages

- Same night turf as the scorer, so a viewer and a scorer see one product.
- No user-specific content (no CSRF header, no sign-in state) so a match version renders the
  same for everyone and can be answered with 304.
- Tournament pages share one header and a Fixtures | Table | Leaders tab bar (`.tab`);
  the Table tab only exists when there is a league or group.
- Points table: `.card-table.points-table`; a 4px ball-yellow edge marks the teams that go
  through, with a one-line key under the table. NRR always carries its sign.
- Leaderboards: the leader's row sits on turf-2 with its figure in ball yellow at 2xl; the
  rest are plain rows. Qualification notes sit under the board title, never truncated.
- Awards card on the overview: Player of the Tournament leads at xl/extrabold, the rest
  are quiet rows; overrides read "Organisers' choice".
- Live summary: the score strip is the focal point; one "Live" marker; previous innings and
  the toss as quiet supporting lines. Score changes are announced from one `role="status"`
  element outside the polled region.

## Staff pages

- Same night turf, on a phone at the ground. Plain forms with post/redirect/get and a
  message strip at the top, so a reload or the back button never repeats an action.
- One primary action per screen (Create, Make fixtures, Save fixture); everything else
  is a `chip` or `btn-secondary`.
- Rows in a CSS grid that hold truncated text need `min-w-0` (or `grid-cols-1`), or the
  long names push them past the screen edge.
- Missing scorers show in leather red on the fixtures list: it's the one thing that will
  stop a match from starting.

- Awards: one card per award with a `<details>` disclosure to pick someone else (reason
  required); the single primary action is Close / Recompute at the bottom.

## Account and team pages

- One shared shell, `app/layout.html` (back, kicker, heading, optional header action,
  message strip). Staff pages extend it.
- Sign-in: one card, one action: "Continue with Google" in chalk (white) with the Google
  mark, so it reads as Google's button and not our primary yellow. The staff password form
  hides in a `<details>`.
- Team manage: the invite card leads (yellow WhatsApp button is the one primary action);
  members follow, with role changes behind a "Change…" disclosure and a `confirm()` on
  Make captain and Remove.
- Players who haven't signed in are called out once in leather red, and their XI checkbox
  is disabled at 60% opacity.

## Offline scorer

- Offline, the panel is drawn by JS with the same markup and classes as the server's, so
  nothing moves when the signal drops. The only addition is a one-line strip under the
  header: a grey dot and "No signal · 3 saved on this phone", or a ball-yellow breathing
  dot and "Sending 3 balls…" while it syncs.
- A refused sync is the one loud state: a leather-red card that says what happened and
  offers "Discard them and reload" (secondary button, so it is never tapped by accident).
- A dismissal the pad can't accept (a catch with no catcher, LBW off a wide) is explained
  inside the wicket sheet above Out, and the sheet stays open with its choices.
- App icon: a tennis ball (ball yellow, night seams) on the night background; the maskable
  icon has a wider margin.
