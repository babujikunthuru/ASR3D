# Chinthapalli Maps (Android)

- `src/` the app: `router.js` finds routes on the phone, `guide.js` turn-by-turn guidance, `words.js` English and Telugu speech, `app.js` screens
- `src/world/` the 3D view: `build-worker.js` builds the ground, roads and houses around the traveller, `world.js` moves and draws them. Heights outside Chinthapalli are estimated
- `android/` Android project; `NavPlugin.java` GPS every second, voice, guidance with the screen off
- `data-build/` makes the map files. `static/` holds the results
- `server.json` address of the backend, built into the app
- `keys/` signing key. **Back this folder up and never share it.** Without it, updates cannot be installed over the old app

## Area
The app holds Alluri Sitharama Raju district and 17 km around it. The larger map (Rajahmundry to Srikakulam) is kept in `data-build/full/`. To change the area, edit `DISTRICTS` or `AROUND` in `data-build/area.py`, run `python data-build/area.py`, then the steps below. `data-build/fetch_district.py` downloads the district borders again.

## Signing in
Only a Gmail address, once. It works without a server; the app registers with the server by itself when it can reach it.

## Rebuild after changing the Excel place lists or the server address
```
cd data-build && python build_region.py && cd ..
node build.mjs --all
npx cap sync android
cd android && JAVA_HOME=../tools/jdk-21 ./gradlew assembleRelease
```
The app is then `android/app/build/outputs/apk/release/app-release.apk`. Raise `versionCode` in `android/app/build.gradle` for each update.

The 3D data changes only when the houses or shops do: `python data-build/build_world.py` (houses), `python data-build/fetch_photo.py` (ground colours), `node data-build/towns.mjs` (Chinthapalli and Paderu with their shops), then the steps above from `node build.mjs --all`.

To refresh the roads themselves, download the Geofabrik southern-zone and eastern-zone files, run `extract_osm.py` on each (to `raw/south.pickle` and `raw/east.pickle`), then the steps above.

## Tests
`npm test` (routing, guidance, search). `test/ui/account.mjs` checks signing in, including after installing again. `test/ui/*.mjs` run the real screens in Chrome with the real backend. `game.mjs live|play|sim|trip` checks the 3D view, `phone.mjs ride3|trip3|play3` the same on the Android emulator (debug build). Start the emulator with `-gpu host -feature GuestAngle`, else its graphics freeze for seconds.
