# Packaging — app, Android APK, Windows

Date: 2026-12-16. Anti-fake rule: a build is claimed only when the file
exists and was checked. Everything else is marked UNVERIFIED.

## Verified / unverified table

| Artifact | Status | Proof |
|---|---|---|
| Local web UI (`app/`) | ✅ VERIFIED 2026-12-16 | Server started on 127.0.0.1:8765; `curl /` returned the UI; `/api/health` → `{"ok": true, "models": 38, "playbook_chapters": 6, "dry_run_only": true}`; dry-run OK for seedance-2.5; LTX start-frame, bad scope/setting, and secret-field submissions all rejected HTTP 422. Server stopped after checks. |
| Android Lite APK | ✅ BUILT + SIGNATURE-VERIFIED, ⚠️ not yet run on a phone | `android/dist/higgsfield-connector-lite.apk`, 29,343 bytes, sha256 `6a2269804d1da5e968326099f275139d0e07129e826f79878beb57cea61018f1`; `apksigner verify` → Verifies, v2+v3 true, 1 signer (debug key); `aapt dump badging` → package `com.vihan.higgsfieldconnector`, versionCode 1, versionName 0.1.0, minSdk 26, targetSdk 34. Contents: manifest, classes.dex, assets (index/app.js/style + embedded data.js with 38 models + 6 chapters). |
| Windows EXE | ❌ UNVERIFIED — does not exist yet | PyInstaller is not installed in this Linux workspace (`ModuleNotFoundError`), and a Linux binary would not be a Windows EXE anyway. Spec + build script provided; build and launch-verify on Windows. |
| Gradle Android build | ❌ UNVERIFIED | No Gradle in workspace. Gradle files provided for later; the verified route is `android/build-apk.sh` (manual aapt2/javac/d8/zipalign/apksigner). |
| Pro desktop bundle (Blender+Godot) | ❌ Not packaged yet | Planned GitHub Release bundle / first-run download (Blender ~1.3 GB, desktop only, never in the APK). |
| Forma + Godot in Lite | ❌ Not bundled yet | This APK/server build is connector UI + catalog + playbook + dry-run only. Tool-layer bundling is a later stage; do not claim Forma/Godot are inside. |

## The app (`app/`)

Static no-build UI (`index.html` + `app.js` + `style.css`) plus a tiny
stdlib Python server (`app/server.py`, no dependencies):

```bash
python3 app/server.py            # http://127.0.0.1:8765/
```

Endpoints: `GET /`, `/api/health`, `/api/catalog` (38 models from
`data/catalog.json`), `/api/playbook`, `/api/playbook/<chapter>`,
`GET/POST /api/keys` (metadata only), `POST /api/dry-run`.

UI sections: scope guard (game+anime only), key-metadata form
(provider/label/env-ref/purpose — **never paste a real key**; secret-like
fields are rejected server-side and nothing is persisted to disk),
model catalog browser, dry-run request builder (settings allow-list +
media caps + LTX start-frame block, validated against the real catalog),
playbook chapter viewer, Lite/Pro table.

Dry-run only: the server never calls Higgsfield or any external API,
never submits a generation, and spends no credits. Real generation needs
the user's own Higgsfield platform `id:secret` key + balance, estimate
first, through a native/secure-storage layer — never the browser/WebView.

Tests: `python3 -m unittest tests.test_app_ui` → 8 tests OK (2026-12-16).
(pytest is not installed in this workspace; stdlib unittest is the route.)

## Android (`android/`)

Offline WebView shell (`MainActivity.java`, no JS bridge, DOM storage
off, **no INTERNET permission**) over the same UI with catalog + playbook
embedded at build time as `assets/data.js`; dry-run validation then runs
locally with the same catalog rules.

```bash
bash android/build-apk.sh
# -> android/dist/higgsfield-connector-lite.apk (debug-signed, gitignored)
```

Toolchain: JDK 17 + Android SDK build-tools 34.0.0 + platform android-34
from `~/workspace/tools/scooper-toolchain/` (the toolchain that built the
Scooper APKs on 2026-12-15); override with `JAVA_HOME`/`ANDROID_SDK_ROOT`.
The debug keystore is generated outside the repo (`/tmp`, override
`HF_KEYSTORE`) and must never be committed. A public release needs
Vihan's own release keystore, also kept outside the repo, and a first run
on his Redmi 9 before calling the APK verified on-device.

## Windows (`packaging/`)

PyInstaller spec (`higgsfield-connector.spec`, entry `app/server.py`,
UI/catalog/playbook as data) + `build-windows.ps1`. Exact steps, on a
Windows machine from the repo root:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build-windows.ps1
# installs PyInstaller (free), builds dist\higgsfield-connector.exe
.\dist\higgsfield-connector.exe   # then open http://127.0.0.1:8765/
```

Verify `/api/health` and one dry-run before claiming the EXE works.
`build-linux.sh` exists only to prove the spec packs on Linux; a Linux
binary is not a Windows EXE and must never be shipped as one.

## How releases ship via GitHub (free)

1. Tag a version; build the APK (`android/build-apk.sh`, release-signed)
   and the Windows EXE (on Windows) from that tag.
2. Create a GitHub Release on the public repo and attach:
   `higgsfield-connector-lite.apk`, Windows zip (EXE + README),
   MCP/skill bundles; Pro bundle as a separate larger asset or first-run
   Blender/Godot download. Publish sha256 checksums in the release notes.
3. Android distribution is sideload-from-GitHub (no Play Store fee, no
   store listing promised); users enable install-from-browser once.
4. No paid hosting anywhere: local app + GitHub Releases. The only paid
   parts remain the user's own keys (LLM BYOK incl. free tiers;
   Higgsfield generation credits) at the moment of use.
