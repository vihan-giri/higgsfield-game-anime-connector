# Android Lite app

Offline WebView APK wrapping `../app/` UI with the catalog + playbook
embedded at build time. No INTERNET permission, no JS bridge, no key
storage — dry-run validation only, nothing is ever submitted.

Build (verified route, no Gradle needed):

```bash
bash android/build-apk.sh
# -> android/dist/higgsfield-connector-lite.apk  (debug-signed)
```

Needs JDK 17 + Android SDK build-tools 34 + platform android-34.
Defaults point at `~/workspace/tools/scooper-toolchain/` (the toolchain
that built the Scooper APKs); override with `JAVA_HOME` / `ANDROID_SDK_ROOT`.
The debug keystore is generated under `/tmp` (override `HF_KEYSTORE`) and
is never committed. A release build needs Vihan's own release keystore,
kept outside the repo. Gradle files are provided for a future Gradle
build but are UNVERIFIED (no Gradle in this workspace).
