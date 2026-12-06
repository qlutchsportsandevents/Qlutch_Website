---
name: Qlutch
description: Box-cricket tournaments run like a race weekend. Live timing, standings, the leader out front.
colors:
  carbon: "#060606"
  panel: "#0f1011"
  panel-2: "#17181a"
  panel-3: "#222427"
  steel: "#ecedef"
  papaya: "#ff6a13"
  papaya-ink: "#160700"
  leather: "#ef3e36"
typography:
  display:
    fontFamily: "Saira, ui-sans-serif, system-ui, sans-serif"
    fontSize: "6rem"
    fontWeight: 800
    lineHeight: 0.92
    letterSpacing: "-0.005em"
    fontVariation: "'wdth' 70"
  headline:
    fontFamily: "Saira, ui-sans-serif, system-ui, sans-serif"
    fontSize: "3rem"
    fontWeight: 800
    lineHeight: 0.92
    letterSpacing: "-0.005em"
    fontVariation: "'wdth' 70"
  title:
    fontFamily: "Saira, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 800
    lineHeight: 1.4
    letterSpacing: "0.02em"
    fontVariation: "'wdth' 72"
  body:
    fontFamily: "Saira, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "'tnum' 1"
    fontVariation: "'wdth' 96"
  label:
    fontFamily: "Saira, ui-sans-serif, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    letterSpacing: "0.16em"
    fontVariation: "'wdth' 85"
rounded:
  machined: "3px"
  key: "6px"
  sheet: "8px"
spacing:
  gutter: "16px"
  gutter-lg: "32px"
  row-x: "16px"
  row-gap: "12px"
  section: "48px"
  section-lg: "64px"
components:
  button-primary:
    backgroundColor: "{colors.papaya}"
    textColor: "{colors.papaya-ink}"
    rounded: "{rounded.machined}"
    padding: "0 32px"
    height: "48px"
  button-secondary:
    backgroundColor: "{colors.panel-2}"
    textColor: "{colors.steel}"
    rounded: "{rounded.machined}"
    padding: "0 20px"
    height: "48px"
  button-secondary-hover:
    backgroundColor: "{colors.panel-3}"
  button-danger:
    backgroundColor: "{colors.leather}"
    textColor: "#ffffff"
    rounded: "{rounded.machined}"
    height: "56px"
  panel:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.steel}"
    rounded: "{rounded.machined}"
  tower-row:
    textColor: "{colors.steel}"
    typography: "{typography.title}"
    padding: "8px 16px"
    height: "56px"
  tower-row-hover:
    backgroundColor: "{colors.panel-2}"
  tab:
    textColor: "{colors.steel}"
    typography: "{typography.label}"
    padding: "0 16px"
    height: "48px"
  input:
    backgroundColor: "{colors.carbon}"
    textColor: "{colors.steel}"
    rounded: "{rounded.machined}"
    padding: "0 12px"
    height: "48px"
  chip:
    backgroundColor: "{colors.panel-2}"
    rounded: "{rounded.machined}"
    height: "44px"
  chip-selected:
    backgroundColor: "{colors.steel}"
    textColor: "{colors.carbon}"
  sector-boundary:
    backgroundColor: "{colors.papaya}"
    textColor: "{colors.papaya-ink}"
    size: "48px"
  sector-wicket:
    backgroundColor: "{colors.leather}"
    textColor: "#ffffff"
    size: "48px"
  key:
    backgroundColor: "{colors.panel-2}"
    textColor: "{colors.steel}"
    rounded: "{rounded.key}"
    height: "64px"
  key-boundary:
    backgroundColor: "{colors.papaya}"
    textColor: "{colors.papaya-ink}"
    rounded: "{rounded.key}"
    height: "64px"
---

# Design System: Qlutch

## Overview

**Creative North Star: "The Pit Wall"**

A Qlutch tournament is presented like a race weekend seen from the pit wall: live timing down the side, the leader out front, one machined telemetry panel for the match that matters now. The world is the logo's: carbon black ground, brushed chrome reserved for a handful of hero surfaces, and one glowing papaya orbit that means "live". Every number comes from the ball log and is set in tabular figures; the design's job is to make the order of things (who is live, who leads, what is next) readable at a glance.

Density is high but calm. Ranked lists are timing towers of numbered rows, not card grids; panels are near-black plates with a lit top edge rather than floating cards. Display type is condensed, slanted, heavy and uppercase; reading text is Saira at normal width. Public pages are the showcase and may be rich; the scorer is a tool and stays plain, sharing only the palette and the run-pad shapes.

**Key Characteristics:**
- Carbon ground, tonal near-black panels, steel text in opacity tiers.
- One live signal: papaya. Leather red belongs to wickets.
- Timing tower as the universal ranked list, with numbered italic positions.
- Brushed-chrome gradient text on exactly three surfaces.
- Phone and laptop each get their own composition.

## Colors

A near-monochrome carbon-and-steel field with one hot orange signal and one red reserved for the fall of a wicket.

### Primary
- **Orbit Papaya** (#ff6a13): the single live/leader/primary signal. Live dots and "Live" text, the lit live tower row, leader positions (`.pos.is-lead`, qualifying table positions), the cut line, the primary button, boundary sector lights and boundary keys, focus rings, the active tab/nav underline, selection and caret. Also the orbit light-trail SVG (fading to #ffb07a at its tip).
- **Papaya Ink** (#160700): text on papaya fills.

### Tertiary
- **Leather Red** (#ef3e36): wicket sector lights, wicket cells and the scorer's wicket key. Errors (toasts at /15 fill with a /30-/40 ring) and destructive actions (`.btn-danger`) are its only other use.

### Neutral
- **Carbon** (#060606): page ground, inputs, `theme-color`.
- **Panel** (#0f1011): raised plates, sheets, the laptop tower column (at /60).
- **Panel 2** (#17181a): keys, chips, row buttons, secondary buttons, row hover, empty sector fills.
- **Panel 3** (#222427): pressed and selected states, run sectors, leader band on leader boards.
- **Steel** (#ecedef): all text. Lower tiers by opacity only: /80 secondary figures, /70 /65 /60 meta, /55 labels and captions, /40 idle positions, /30-/35 the "v" between team codes and unit suffixes. Hairlines are steel at /8-/10, rings at /12-/25.

### Named Rules
**The One Signal Rule.** Papaya means live, leader, or the one primary action. It never decorates; if a papaya element is not one of those three, it is wrong.

**The Wicket Rule.** Leather marks wickets. It never appears as emphasis, branding or a second accent; outside the ball log it is limited to errors and destructive actions.

**The Three Chromes Rule.** `.chrome` brushed-gradient text (172deg, #ffffff → #e4e6e9 → #a9adb3 → #c9ccd0 → #f2f3f5) is sanctioned on the wordmark, the live hero score and the tournament title only, echoing the logo's chrome Q. Every other figure, including leader values and points, is solid steel.

## Typography

**Display Font:** Saira variable (self-hosted, wght 100-900, wdth 50-125%), italic
**Body Font:** Saira, upright, `font-stretch: 96%`
**Label Font:** Saira, upright, `font-stretch: 85%`

**Character:** One family doing two voices: a condensed, slanted, heavy livery face for names and numbers, and a near-normal-width text face for reading. Tabular figures are on for the whole body.

### Hierarchy
- **Hero figure** (`.display.chrome`, 104px phone / 136px sm / 200px lg): the live score only.
- **Display** (`.display`: italic 800, wdth 70%, line-height 0.92, -0.005em, uppercase; 48px → 96px): tournament title, empty-state hero line, result text (up to 72px).
- **Headline** (`.display`, 30-60px): section heads ("Tournaments" 36→60px), innings team names, page h2s at 30px.
- **Title** (`.code` italic 800 wdth 72% 20px, 0.02em; `.pos` 20px steel/40; `.figure` italic 700 wdth 80% 18px right-aligned): tower rows and board heads (`.display` 24px).
- **Body** (400, 16px, 1.5; meta at 14px/12px in steel/55-70): sentences, meta lines, rules text (max ~48rem).
- **Label** (`.label`: 600, 11px, 0.16em, uppercase, steel/55): small section captions inside panels, table heads (0.14em), role tags. Nav and tabs use the same voice at 12-13px, 0.08-0.14em.

### Named Rules
**The Meta Below Rule.** No eyebrow or kicker labels above headings. Context (tournament, match number, venue, status) goes in a sentence-case meta line below or beside the heading.

## Layout

Container `max-w-7xl` (1280px), gutters 16px phone / 32px laptop; sections breathe at 48px / 64px vertically. `lg` (1024px) is the phone/laptop switch, and each side gets its own composition rather than a stretched column.

- **Home pit wall.** Laptop: a 22rem (352px) timing tower column with side hairlines and a panel/60 fill, then the featured telemetry panel. Phone: the tower becomes a horizontal snap strip (`snap-x snap-mandatory`, rows min 16.5rem, 1px steel/8 seams) under the header, and the telemetry stacks below.
- **Content grids.** Main + 22-26rem side column on laptop (`minmax(0,1fr)_22rem`); leaders as a 1/2/3-column board grid with the first board spanning two.
- **Rows.** Tower rows are a three-track grid (2.25rem position, flexible name, auto figure), min-height 56px, 16px side padding, 12px gaps.
- Headers are sticky (64px), carbon/90 with backdrop blur.

## Elevation & Depth

Depth is tonal first: carbon → panel → panel-2 → panel-3, separated by steel hairlines. Panels carry a machined edge rather than a lift.

### Shadow Vocabulary
- **Machined plate** (`inset 0 1px 0 rgb(255 255 255 / .07), 0 1px 0 rgb(0 0 0 / .6), 0 18px 40px -24px rgb(0 0 0 / .9)`): `.panel`.
- **Lit edge** (`inset 0 1px 0 rgb(255 255 255 / .06)`; sheets at /.10): keys and bottom sheets.
- **Papaya glow** (`0 10px 30px -12px rgb(255 106 19 / .7)`): the primary button only.
- **Live row wash** (`linear-gradient(90deg, rgb(255 106 19 / .16), rgb(255 106 19 / .02) 70%)`): the live tower row.

## Shapes

Hard-edged and machined: 3px (`--radius-machined`) on panels, buttons, chips, inputs, cells and toasts. Scorer keys use 6px, bottom sheets an 8px top radius, live dots are circles. Sector lights are square-cornered. Underlines for active nav and tabs are 2px inset papaya bars. The orbit is the one curve: a rotated SVG ellipse light trail behind the home hero and tournament header (laptop only).

## Components

### Buttons
- **Shape:** machined 3px; 56px tall full-width by default, 48px inline (`.btn-inline`).
- **Voice:** italic 700, wdth 78%, 16px, 0.06em, uppercase.
- **Primary:** papaya fill, papaya-ink text, papaya glow; hover `brightness(1.08)`; press `scale(.98)` on the snap ease.
- **Secondary:** panel-2 with a steel/15 inset ring; hover panel-3.
- **Danger:** leather fill, white text, for destructive confirmations only.
- **Row button** (`.row-btn`): full-width panel-2 choice row, 56px; checked state is panel-3 with a 2px papaya inset ring.

### Timing Tower (signature)
Every ranked list (matches, standings preview, leaders, squads, at the crease) is a `.tower` of `.tower-row`s: italic position, name/code, right-aligned figure, steel/8 hairline between rows. The live row gets the papaya wash and a papaya position; the leader gets `.pos.is-lead`. Link rows hover to panel-2.

### Sector Lights (signature)
An over as one light per ball (`.sectors`): 48px squares, 6px gaps, max 5.5rem wide. Full fills only: boundary papaya, wicket leather, run and extra panel-3, dot panel-2, empty an inset steel/10 ring. The newest light scales in (`cell-in`, 180ms).

### Tabs and Navigation
`.nav-link` and `.tab`: 44-48px tall, uppercase label voice in steel/55-60, steel on hover; current page adds a 2px inset papaya underline. Phone nav stays inline with tighter tracking; tabs scroll horizontally.

### Tables
`.card-table`: name column left, numbers right in tabular figures, steel/8 row rules, label-voice heads. `.points-table` lights qualifying positions papaya and draws a dashed papaya/60 `.cutline` under the last qualifier, with a matching legend below.

### Inputs and Chips
Inputs: carbon fill, steel/20 inset ring, 48px; focus is a 2px papaya ring. Chips (scorer extras): panel-2, 44px; checked flips to steel fill with carbon text.

### Toasts
3px, 14px medium text; neutral on panel/panel-2, errors as leather/15 with a leather ring.

### Scorer (deliberately plain)
Run pad of 64px keys (italic 28px figures) in a 3-column grid; boundary keys papaya, the wicket key leather/15 with a leather ring, quiet utility keys at 48px. No chrome, no orbit, no tower styling. Speed and certainty over decoration.

### Motion
One ease, `--ease-out-snap` `cubic-bezier(0.16, 1, 0.3, 1)`. The orbit trail draws once (1400ms, 150ms delay); a score that changes sweeps its row papaya (`.just-scored`, 900ms); live dots breathe (2s); results settle in (420ms); sheets rise (260ms). Under `prefers-reduced-motion` entrances become a 120ms fade, the sweep and pulse stop, and the orbit renders fully drawn.

## Do's and Don'ts

### Do:
- **Do** use papaya only for live, leader, or the single primary action on a view.
- **Do** render every ranked list as a timing tower with numbered italic positions and right-aligned tabular figures.
- **Do** draw sector lights as full fills, one per ball.
- **Do** put meta lines (tournament, match, venue, status) below or beside headings, in sentence case.
- **Do** draw icons as inline SVG with `currentColor` strokes.
- **Do** design the phone and laptop layouts separately: snap-strip tower on phone, vertical tower column on laptop.
- **Do** keep public page HTML free of user state, so cached pages stay shareable; public ETags include the release fingerprint (`matches/public.py` `release()`) so new markup never pairs with old styles.
- **Do** keep the scorer simple: palette and pad only.

### Don't:
- **Don't** apply `.chrome` gradient text anywhere but the wordmark, the live hero score and the tournament title.
- **Don't** use leather red for anything but wickets, errors and destructive actions.
- **Don't** draw sector lights as one-sided bars, borders or partial fills.
- **Don't** place eyebrow or kicker labels above headings.
- **Don't** use text glyphs (arrows, stars, ticks) as icons.
- **Don't** render signed-in names, staff links or other per-user state into cached public page HTML.
- **Don't** stretch or centre a phone column on a laptop.
- **Don't** add decoration, chrome or motion to the scorer.
