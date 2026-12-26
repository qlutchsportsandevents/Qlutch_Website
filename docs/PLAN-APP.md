# The Qlutch app: Android first, iPhone later

Status: **built on 2026-12-26, not yet released.** A0 to A8 are done, apart from trying the app and sign-in on a
real phone's screen and links that open the app. A9 (notifications) is part done: the phone reminds scorers before a
match and the server emails them when they're given one; live alerts such as results need a Firebase account. Blocking people was
left out, because nobody can contact anyone in the app. What was checked and what is left: [REPORT-2026-12-26.md](REPORT-2026-12-26.md). The iPhone version comes later (section 12).
Date: 2026-12-26. Works with [PLAN-MULTISPORT.md](PLAN-MULTISPORT.md), which covers the
server: organisers, permissions, the event log and the sports engines.

## 1. What we are building

A real Android app, downloaded from Google Play. People use it to **score** matches
in any sport and **follow** them live. It works with no signal.

| Piece | Job |
|---|---|
| **App** (new, `mobile/`) | Scoring, following, your teams and matches |
| **Landing page** (`landing/`) | Marketing at `/`, with a download button |
| **Django** (this repo) | Accounts, data, rules, the API, and the public web pages |

**Public match pages stay on the web.** Someone who gets a WhatsApp link should see the score
at once, without installing anything. With the app installed, the same link opens in the app.

**Running a tournament stays on the web at first** (`/staff/`). Fixtures and registrations suit
a bigger screen, and those pages already work.

## 2. How to build it

**Recommended: React Native with Expo, in TypeScript.** We release
Android only, and the same code can become the iPhone app later.

| Option | For | Against |
|---|---|---|
| **React Native + Expo** | Real native app; one codebase; `landing/` already uses React and TypeScript; can reuse our JavaScript cricket engine | Screens are built again, not copied from the web |
| Wrap the website | Fastest | Offline stays fragile, and Apple refuses repackaged websites later |
| Flutter | Good native apps | New language; nothing we have can be reused |
| Kotlin | Most native on Android | An iPhone app would mean starting again |
| Installable website (today) | Already works | Not in the stores |

- **Version:** Expo SDK 58, the current stable one. SDK 59 is in beta and due in early January,
  so we upgrade after the first release, not during it.
- **Your Mac is ready:** Android Studio and its tools are installed.

## 3. How it works

```
 tap ─► engine on the phone ─► saved in SQLite ─► screen updates at once
                                     │
                                     └─► outbox ─► Django API ─► checks and stores the event
                                                                    │
                                          web and app viewers ◄─────┘
```

1. **The phone comes first.** Each tap is saved on the phone before anything is sent, so a
   lost signal, a crash or a dead battery can't lose a point.
2. **The server decides.** Django replays every event through the Python engine. If another
   phone has scored the same match, the app shows the conflict and never overwrites silently.
3. **Resending is always safe.** Every event has an id made on the phone. The current cricket
   API already works this way.
4. **Both engines must agree.** Shared test matches, stored as JSON, run through the Python
   and TypeScript engines. Different answers fail the build.

### What we can reuse

| Exists today | Used for |
|---|---|
| `POST /api/v1/auth/google/` and `/auth/refresh/` | App sign-in; built for native apps from the start |
| `/api/v1/matches/<id>/scoring/`, `/balls/`, `/undo/` | Cricket scoring and sync |
| `static/js/scoring-engine.js` | Cricket on the phone, already checked against Python |
| `matches`, `teams` and `tournaments` services | Every new API endpoint calls these |
| `DESIGN.md` | Colours, the Saira typeface and the scorer's rules |

### New API endpoints

- `GET /me/`, `DELETE /me/`: profile, and account deletion.
- `GET /matches/`: mine, live, upcoming and finished. `POST /matches/`: a quick match.
- `GET /matches/<id>/`: the full state for the live screen.
- `POST /matches/<id>/events/` and `/undo-event/`: scoring for the new sports.
- `POST /matches/<id>/squad/`, `/toss/`, `/bowl-out/`: cricket steps that are web-only today.
- `GET /tournaments/<slug>/`: fixtures and tables.
- `POST /reports/`, `POST /blocks/`, `POST /devices/`: safety and notifications.

The cricket sync accepts only deliveries, so retirements, penalties and bowler changes need
adding to the API before cricket can be scored fully in the app.

## 4. Version 1

**Tabs:** Live, My matches, Account, with **Score** as the main button.

| Screen | What it does |
|---|---|
| Live | Matches on now, and tournaments you follow |
| New match | Pick a sport, name two sides, start |
| Scorers | Rally (badminton, pickleball, volleyball), football, cricket |
| Match | Live score, timeline or scorecard, share |
| Tournament | Fixtures, tables, results |
| My matches | To score, in progress, finished, waiting to sync |
| Account | Profile, teams, blocked people, privacy, delete account |

**Watching needs no account. Neither does trying the scorer:** you can score a match on your
own phone and only sign in to share it. That makes for a better first minute.

**What being native adds:** vibration on each tap, a screen that stays awake while scoring,
real offline storage, the share sheet, links that open in the app, and notifications.

**Later:** live score in the notification bar, home screen widgets,
watch scoring, running tournaments in the app, photos, payments.

## 5. Store rules we must meet

| Google Play rule | What we do |
|---|---|
| Delete your account inside the app, and from a web page | Build both, including what we keep and why |
| Say what data we collect | Privacy policy and the Data safety form |
| New **personal** accounts need 12 testers for 14 days in a row before release | Use a company account if possible, or start this early |

People can create public content, so version 1 also has a name filter, a report button, blocking
and a contact page.

- **Deleted accounts:** the name comes off, but the match result stays as "Player", because
  other people's scorecards depend on it.
- **Entry fees:** version 1 takes no payments. We check Google's payment rules before adding them.

## 6. Build order

"Done" means its tests pass and I've used it on an Android emulator.

### Today: the big push

| # | Milestone | Done when |
|---|---|---|
| **A0** | App skeleton | `mobile/` opens on an emulator, with tabs, Qlutch's look and its own checks in CI |
| **A1** | Server base (S1 and S2 of the server plan) | Permissions, the event log and the new endpoints pass their tests |
| **A2** | Design | You pick from 2–3 directions for the scorer and match screens |
| **A3** | Rally and football engines, in Python and TypeScript | Both give the same answer on every shared test match |
| **A4** | Quick match and scorers | A match in each new sport can be scored offline, synced, and watched on the web |

**By the end of today, if A4 is done:** you can install a test version on any Android
phone from a file (an APK). It won't be on Google Play yet.

### Next days

| # | Milestone | Done when |
|---|---|---|
| **A5** | Sign-in | Google sign-in works on a real phone |
| **A6** | Cricket | A full match, with toss, wickets, retirements, undo and an offline spell, matches the web scorer |
| **A7** | Following | Live tab, tournaments, tables, and links that open the app |
| **A8** | Safety and privacy | Everything in section 5 works |
| **A9** | Notifications | Match starting, result, you're the scorer |
| **A10** | Beta | Real scorers use it at the turf through Google Play's testing track |
| **A11** | Google Play release | Listing, screenshots and review |

If time runs short, notifications move to version 1.1. Cricket doesn't: it is Qlutch's main sport.

**The February tournament keeps using the web scorer** unless the app has scored several real
cricket matches without a problem first. The web scorer stays as the backup.

## 7. What only you can do

1. **Google Play developer account**, about US$25 once. Start this now.
2. **Company or personal account.** A company account shows "Qlutch" as the developer, but needs
   a registered business and a D-U-N-S number, which can take weeks. A personal account is
   faster, but has the 14-day test with 12 people.
3. **A Google sign-in id for Android**, made in Google Cloud. I'll give you the steps.
4. **A permanent domain.** Links that open the app are tied to it.
5. **The app's permanent id.** Working id: `in.qlutch.app`. It can't change after release.

## 8. Repo and releases

- `mobile/` lives in this repo, so an API change and the app change that needs it land
  together. It is added to `.vercelignore`, so it never reaches the live site.
- Builds run on this Mac or on Expo's service, whose free plan includes 15 Android
  builds a month.
- Small fixes can go out over the air. Native changes need a new store version.
- **People keep old versions installed for months.** So `/api/v1/` only gains things, and the
  server can tell a very old app to update.

## 9. Testing

- **Engines:** 100% branch coverage, shared test matches, and random matches with undo.
- **Sync:** offline for a full match, app closed mid-point, every request sent three times,
  two phones scoring one match.
- **Screens:** one full match per sport, on a small and a large emulator.
- **Real life:** bright sun, sweaty hands, an old cheap Android phone, turf signal.

## 10. Risks

| Risk | Plan |
|---|---|
| The Play account or review holds up launch | Start the account now; share the APK meanwhile |
| Scorers with iPhones can't use the app | Lend an Android phone, or use the web scorer for cricket |
| The phone and server disagree on a score | Shared test matches; the server decides |
| Two scorers for cricket to look after | Freeze web scorer features; retire it once the app has proved itself |
| Too much for the first version | Section 4 is the limit; everything else waits |

## 11. Decisions

I'll use these defaults unless you change them.

| # | Question | Default |
|---|---|---|
| 1 | Technology | React Native with Expo |
| 2 | Which phones | Android first (decided) |
| 3 | Price | Free |
| 4 | App name | "Qlutch", if Google Play has it free |
| 5 | Scoring without an account | Allowed on your own phone; sign in to share |
| 6 | Store account type | Company, if Qlutch is registered |

## 12. iPhone, later

The app code is shared, so the iPhone version is an addition, not a rewrite. To keep it cheap:

- Use only libraries that support both platforms, and keep Android-only code in its own files.
- Open the app in the iPhone simulator now and then, so problems show up early.

**What it will need:** Apple's developer account (about US$99 a year), Sign in with Apple next to
Google, content filtering, reporting and blocking, account deletion in the app, and Apple's review.

**Until then, iPhone users** can watch every match on the web, and score cricket with the web
scorer. They can't score the new sports.

**When to start:** once the Android app has been through real matches at the turf.

## Sources

- Apple, for later: [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)
  (1.2, 4.2, 4.8, 5.1.1),
  [account deletion](https://developer.apple.com/support/offering-account-deletion-in-your-app)
- Google Play: [testing for new personal accounts](https://support.google.com/googleplay/android-developer/answer/14151465?hl=en),
  [account deletion](https://support.google.com/googleplay/android-developer/answer/13327111?hl=en)
- Expo: [SDK 58](https://expo.dev/changelog/sdk-58),
  [SDK 59 beta](https://expo.dev/changelog/sdk-59-beta), [pricing](https://expo.dev/pricing)
- Not checked against an official page: the two store account prices, and how long a D-U-N-S
  number takes.
