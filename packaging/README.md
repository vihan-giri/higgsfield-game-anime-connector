# Packaging

- **Android Lite APK** — verified build: `bash android/build-apk.sh`
  (see `docs/PACKAGING.md` for proof, size, signature check).
- **Windows Lite EXE** — PyInstaller spec + `build-windows.ps1` provided,
  **UNVERIFIED**: PyInstaller is not installed in this Linux workspace and
  a Linux binary is not a Windows EXE. Build + launch-verify on Windows.
- **Pro desktop** (full Blender ~1.3 GB + Godot) — not packaged yet;
  planned as a larger GitHub Release bundle / first-run download.
- Releases ship via GitHub Releases (free): APK + Windows zip + MCP/skill
  bundles. No paid hosting, no store fee. See `docs/PACKAGING.md`.
