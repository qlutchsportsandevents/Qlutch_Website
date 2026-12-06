# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Players, captains and fans** following Qlutch tournaments: live scores, scorecards,
  points tables, leaderboards, awards, team and player pages. They open links shared on
  WhatsApp, on phones at the ground and on laptops at home or work. These pages are the
  public face of Qlutch and should impress them.
- **Scorers** at the turf: one person per match, scoring ball by ball on a phone, often at
  night under floodlights, sometimes with no signal. Their screen must stay simple and fast.
- **Captains** managing a team: invite links, the match XI, tournament entry.
- **Qlutch staff** (Aaditya and helpers) running tournaments: registrations, fixtures,
  scorers, awards.

## Product Purpose

Qlutch is the home of box-cricket tournaments that Qlutch itself runs in Chennai. It
scores every match ball by ball and turns that log into live pages, tables, leaderboards
and awards, so teams and fans can follow a Qlutch tournament end to end.

## Positioning

Qlutch runs the tournaments. It is the organiser's own platform for its own events, not a
generic scoring app anyone uses for any game, and the scoring follows box-cricket rules
(short overs, retire-at-runs, last batter bats alone, consecutive-over limits).

## Operating Context

- Box cricket in caged turfs around Chennai, many games at night.
- Links travel through WhatsApp groups; viewers arrive on phones first, laptops second.
- The scorer may lose signal; scoring continues offline and syncs later (M8).
- Sign-in is Google for players; a password form exists for staff and demo accounts.

## Capabilities and Constraints

- Django templates + HTMX + Tailwind 4; no SPA framework. Small vanilla-JS islands only.
- Public pages must work well at phone and laptop widths, each with its own layout, not a
  phone column stretched or centred on a laptop.
- Live match pages poll every few seconds and must stay light.
- The scorer screen stays simple, one-handed and high-contrast; other surfaces may be rich.

## Brand Commitments

- Name: Qlutch. Logo is final: a brushed-chrome "Q" crossed by a glowing orange orbit/swoosh
  on black (`static/brand/qlutch-logo-source.png`, 384×256, from the owner).
- The site's colours follow the logo: black, chrome/silver, glowing orange.

## Evidence on Hand

- Real product data from the dev database and seed command (`seed_demo.py`): demo teams,
  tournaments and matches. No real testimonials, sponsors, prize money or player photos
  exist; do not invent them.

## Product Principles

1. Every number comes from the ball log; pages never show figures the engine didn't produce.
2. The scorer is a tool: speed and certainty beat decoration.
3. Public pages are the showcase for Qlutch's tournaments and should feel like an event.
4. Works on the phone at the ground and on the laptop at home, each designed for its size.
