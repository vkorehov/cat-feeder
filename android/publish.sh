#!/bin/bash
# Publish the app on our own server (user 2026-12-04: Google's free limited-distribution account, no Play Store):
# build the release APK (signed with .secrets/android-release.jks, app/build.gradle.kts), check its signature and that
# its versionCode is above the one published, then put feeder.apk + app.json into the server's FEEDER_APP folder on
# the Pi (server/app.go). Phones get it at https://chaplin-feeder.duckdns.org/app; the installed app offers it
# by itself (Update.kt). Raise versionCode / versionName in app/build.gradle.kts first.
#   android/publish.sh
set -euo pipefail
HOST=pi@192.168.1.159
DIR=feeder-server/app                         # under the pi user's home (FEEDER_APP)
cd "$(dirname "$0")"
[ -s ../.secrets/android-release.properties ] || { echo "no ../.secrets/android-release.properties (release key)"; exit 1; }
./gradlew -q assembleRelease -Pandroid.aapt2FromMavenOverride="$HOME/.local/opt/aapt2-x86/aapt2"
APK=app/build/outputs/apk/release/app-release.apk
apksigner verify "$APK"
# the version as built (the same aapt2 the build uses on this aarch64 host)
BADGE=$("$HOME/.local/opt/aapt2-x86/aapt2" dump badging "$APK" | awk "NR == 1")
CODE=$(sed -n "s/.*versionCode='\([0-9]*\)'.*/\1/p" <<< "$BADGE")
NAME=$(sed -n "s/.*versionName='\([^']*\)'.*/\1/p" <<< "$BADGE")
[ -n "$CODE" ] && [ -n "$NAME" ] || { echo "no version in the APK: $BADGE"; exit 1; }
SUM=$(sha256sum "$APK" | cut -d' ' -f1)
HAVE=$(ssh "$HOST" "cat ~/$DIR/app.json 2>/dev/null || true" | sed -n 's/.*"version_code": *\([0-9]*\).*/\1/p')
if [ -n "$HAVE" ] && [ "$CODE" -le "$HAVE" ]; then
    echo "versionCode $CODE is not above the published $HAVE: raise it in app/build.gradle.kts"
    exit 1
fi
ssh "$HOST" "mkdir -p ~/$DIR"
scp -q "$APK" "$HOST:$DIR/feeder.apk.new"
printf '{"version_code":%s,"version_name":"%s","sha256":"%s"}\n' "$CODE" "$NAME" "$SUM" | ssh "$HOST" "cat > ~/$DIR/app.json.new"
# the APK first, then its version: a phone never sees a version whose APK is not there yet
ssh "$HOST" "mv ~/$DIR/feeder.apk.new ~/$DIR/feeder.apk && mv ~/$DIR/app.json.new ~/$DIR/app.json"
echo "published $NAME ($CODE), sha256 ${SUM:0:16}: https://$(cat ../.secrets/feeder_domain)/app"
