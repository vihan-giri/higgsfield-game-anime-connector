#!/usr/bin/env bash
# Build the Android Lite APK without Gradle: aapt2 + javac + d8 + zipalign
# + apksigner. Debug-signed; keystore lives OUTSIDE the repo (/tmp default).
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
JAVA_HOME="${JAVA_HOME:-$HOME/workspace/tools/scooper-toolchain/jdk17}"
ANDROID_SDK_ROOT="${ANDROID_SDK_ROOT:-$HOME/workspace/tools/scooper-toolchain/android-sdk}"
export PATH="$JAVA_HOME/bin:$PATH"  # d8/apksigner shell wrappers need java
BT="$ANDROID_SDK_ROOT/build-tools/34.0.0"
ANDROID_JAR="$ANDROID_SDK_ROOT/platforms/android-34/android.jar"
KEYSTORE="${HF_KEYSTORE:-/tmp/higgsfield-connector-debug.keystore}"
BUILD=build; DIST=dist
rm -rf "$BUILD"; mkdir -p "$BUILD/assets" "$BUILD/classes" "$BUILD/dex" "$DIST"

# 1. Bundle UI + embedded catalog/playbook (offline; no fake data)
cp "$ROOT/app/index.html" "$ROOT/app/app.js" "$ROOT/app/style.css" "$BUILD/assets/"
python3 - "$ROOT" "$BUILD/assets" <<'PY'
import json, pathlib, sys
root, assets = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
catalog = json.loads((root/"data/catalog.json").read_text())
chapters, text = [], {}
for p in sorted((root/"playbook").glob("*.md")):
    t = p.read_text(); text[p.stem] = t
    title = next((l[2:].strip() for l in t.splitlines() if l.startswith("# ")), p.stem)
    chapters.append({"id": p.stem, "file": p.name, "title": title,
                     "bytes": len(t.encode())})
embedded = {"catalog": catalog, "chapters": chapters, "chapterText": text}
(assets/"data.js").write_text("window.EMBEDDED=" + json.dumps(embedded) + ";\n")
html = (assets/"index.html").read_text()
(assets/"index.html").write_text(html.replace(
    '<script src="app.js"></script>',
    '<script src="data.js"></script><script src="app.js"></script>'))
print(f"embedded {len(catalog['models'])} models, {len(chapters)} chapters")
PY

# 2. Compile + dex
"$JAVA_HOME/bin/javac" -source 17 -target 17 -cp "$ANDROID_JAR" -d "$BUILD/classes" \
  app/src/main/java/com/vihan/higgsfieldconnector/MainActivity.java
"$BT/d8" --lib "$ANDROID_JAR" --output "$BUILD/dex" \
  $(find "$BUILD/classes" -name '*.class')

# 3. Package resources/assets + manifest, add dex
"$BT/aapt2" link -o "$BUILD/unsigned.apk" -I "$ANDROID_JAR" \
  --manifest app/src/main/AndroidManifest.xml -A "$BUILD/assets" \
  --min-sdk-version 26 --target-sdk-version 34
(cd "$BUILD/dex" && zip -q ../unsigned.apk classes.dex)

# 4. Align + debug-sign (keystore outside repo, never committed)
"$BT/zipalign" -f 4 "$BUILD/unsigned.apk" "$BUILD/aligned.apk"
if [ ! -f "$KEYSTORE" ]; then
  "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$KEYSTORE" \
    -storepass android -keypass android -alias androiddebugkey \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Android Debug,O=Higgsfield Connector,C=IN" >/dev/null 2>&1
fi
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass pass:android \
  --key-pass pass:android --out "$DIST/higgsfield-connector-lite.apk" \
  "$BUILD/aligned.apk"
"$BT/apksigner" verify --verbose "$DIST/higgsfield-connector-lite.apk"
"$BT/aapt" dump badging "$DIST/higgsfield-connector-lite.apk" | head -n 3
ls -lh "$DIST/higgsfield-connector-lite.apk"
