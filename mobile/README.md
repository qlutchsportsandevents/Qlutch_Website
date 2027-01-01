# Qlutch app

React Native with Expo, in TypeScript. Android first; see `../docs/PLAN-APP.md`.

    npm install
    npm run web        # quick look in a browser
    npm run android    # build and open on an emulator or a plugged-in phone
    npm run check      # types, lint and tests
    npm run e2e:build  # a browser copy for `uv run pytest e2e`, which plays every sport
    npm run apk        # an installable APK, in android/app/build/outputs/apk/release/
    npm run aab        # the bundle Google Play takes; see ../docs/PLAY-STORE.md

In development the app talks to Django on this Mac, port 8010 (`manage.py runserver 8010`).
Set `EXPO_PUBLIC_API_URL` to use another server.

`npm run apk` needs `JAVA_HOME` (Java 21) and `ANDROID_HOME` (`~/Library/Android/sdk`). Its APK talks
to the live site. Without Qlutch's own key on this computer it is signed with the debug key: fine for
testing, not for Google Play.

`android/` is generated from `app.json` and not committed. To use Android Studio, run
`npx expo prebuild --platform android`, then open `mobile/android`.
