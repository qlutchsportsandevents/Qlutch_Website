# Putting the app on Google Play

Everything here needs you: an account, a payment, a key only you hold. The code is ready for it.

## Decide first

1. **App id: `in.qlutch.app`.** It can never change after the first upload.
2. **Whose account.** A new *personal* developer account must run a closed test with at least 12
   people for 14 days in a row before the app can go public. A *company* account doesn't have to, but
   Google checks the company first and asks for a D-U-N-S number.
3. **The address.** The app has `https://qlutch.vercel.app` built in (`mobile/src/lib/api.ts`). If you
   are getting your own domain, get it before the first release.

## Before the first upload

1. The new server is deployed ([DEPLOY.md](DEPLOY.md), section 5). Without it the app can score, but
   nobody can sign in or share.
2. `/privacy/`, `/rules/` and `/delete-account/` open on the live site. Read the privacy page and the
   rules yourself: they make promises in Qlutch's name.

## The key

Make it once. Keep the file and its passwords somewhere safe, and out of this repository.

```bash
keytool -genkeypair -v -keystore ~/qlutch-upload.jks -alias qlutch -keyalg RSA -keysize 2048 -validity 10000
```

Then put these lines in `~/.gradle/gradle.properties`:

```
QLUTCH_KEYSTORE=/Users/you/qlutch-upload.jks
QLUTCH_KEYSTORE_PASSWORD=...
QLUTCH_KEY_ALIAS=qlutch
QLUTCH_KEY_PASSWORD=...
```

A phone with the test version must uninstall it before it can take one signed with the new key.
Matches that were never sent to the server are lost with it.

## Build and upload

1. Raise `versionCode` in `mobile/app.json`. Google Play refuses a number it has seen.
2. In `mobile/`, with `JAVA_HOME` and `ANDROID_HOME` set:

   ```bash
   npm run aab
   ```

   It stops if the key isn't set up. The bundle lands in
   `mobile/android/app/build/outputs/bundle/release/app-release.aab`.
3. In the Play Console: create the app, turn on Play App Signing, and upload to **Internal testing**
   first, then **Closed testing**.

If a released version ever has to be stopped, set `MIN_APP_BUILD` on the `qlutch-django` Vercel
project to the oldest `versionCode` that is still fine, and redeploy. Older apps then ask their users
to update; matches on their phones are kept.

## Answers for the forms

| Form | Answer |
|---|---|
| Category | Sports |
| Ads | None |
| Sign-in needed to use it? | No. Reviewers need a sign-in for sharing and tournament matches, so give them a test Google account |
| Account deletion | In the app: Account, Delete account. On the web: `/delete-account/` |
| Content people make | Yes: team and player names in quick matches. Abusive names are refused, people agree to `/rules/` before they put a match online, every shared match has a report link, three signed-in reports hide a match, and Qlutch can hide any match in the admin |
| Privacy policy | `/privacy/` on the live site |

**Permissions.** The app asks for one: to show notifications, and only when someone turns on match
reminders. The phone sets those itself, so nothing extra is collected.

**Data safety form.** Check this against the privacy page before sending it.

| Data | Collected | Why | Optional |
|---|---|---|---|
| Name, email address | Yes, with an account | The account, and emails about entries and matches to score | Yes: scoring works without one |
| Phone number, photo | Only if typed into the website profile | Team captains and Qlutch | Yes |
| Match scores and player names | Yes, once shared or in a tournament | How the app works | Yes |
| Location, contacts, advertising id, analytics | No | | |

Data is encrypted on the way. It isn't sold.

## The listing

The text, icon, banner and screenshots are in [play-store/](play-store/listing.md).
