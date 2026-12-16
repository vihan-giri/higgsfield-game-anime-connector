# Push Manifest — Stages 2–4 + SEO (for parent to upload file-by-file)

Repo: vihan-giri/higgsfield-game-anime-connector (branch main).
Upload individually, professional structure, no zip/single-folder dump.
Secret scan: CLEAN (see docs/FINAL-REPORT.md for command + result).
Suggested commit message: `Stages 2-4: connector core, MCP, tool layer, app, SEO`

## Changed files (replace existing)
- README.md
- tests/test_builder_crew.py  (fake fixture shortened; scan-clean)

## New files
### connector/
- connector/__init__.py
- connector/__main__.py
- connector/cli.py
- connector/higgsfield.py
- connector/keys.py
- connector/mcp_server.py
- connector/playbook.py
- connector/providers.py
- connector/router.py
- connector/scope.py
### skill/
- skill/SKILL.md
- skill/references/game-anime-pipelines.md
- skill/references/higgsfield-operation.md
- skill/references/strict-rules.md
### app/
- app/app.js
- app/index.html
- app/server.py
- app/style.css
### android/ (source only; APK goes to GitHub Releases, not repo)
- android/.gitignore
- android/README.md
- android/build-apk.sh
- android/build.gradle
- android/settings.gradle
- android/app/build.gradle
- android/app/src/main/AndroidManifest.xml
- android/app/src/main/java/com/vihan/higgsfieldconnector/MainActivity.java
### tools/ + scripts/
- tools/__init__.py
- tools/core.py
- scripts/fetch-tools.ps1
- scripts/fetch-tools.sh
### packaging/
- packaging/README.md
- packaging/build-linux.sh
- packaging/build-windows.ps1
- packaging/higgsfield-connector.spec
### site/
- site/index.html
### docs/
- docs/BUNDLES.md
- docs/FINAL-REPORT.md
- docs/INSTALL-AGENTS.md
- docs/PACKAGING.md
- docs/PUSH-MANIFEST.md
- docs/SEO.md
- docs/launch-article.md
### tests/
- tests/test_app_ui.py
- tests/test_connector_core.py
- tests/test_mcp_server.py
- tests/test_tool_layer.py

## Release asset (NOT a repo file)
- android/dist/higgsfield-connector-lite.apk (29,343 B, debug-signed) →
  GitHub Releases after Vihan's phone test + release keystore decision.

## Do NOT upload
- data/rea-evidence/* (local evidence, large stderr logs)
- __pycache__/, .env*, *.keystore, *.jks, *.pem, *.key (none present)
- Downloaded tool binaries (Forma/Godot/Blender live in ~/workspace/tools/)
