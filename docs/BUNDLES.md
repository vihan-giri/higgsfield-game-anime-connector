# Bundles — Lite vs Pro Tool Layer (Stage 3)

Verified on this machine (Linux x86_64) on 2026-12-16. Only claims that
were actually run are marked verified; everything else says so plainly.
Binaries live outside the repo (`~/workspace/tools/` here, a bundle dir
when shipped) and are fetched by `scripts/fetch-tools.sh` / `.ps1` —
never committed.

## Contents

| | Lite | Pro (desktop) |
|---|---|---|
| Platforms | Windows + Android APK (planned) | Windows/Linux desktop |
| Modeling | Forma/Sculta headless (~2 MB npm package) | Full Blender preinstalled (~1.3 GB) |
| Engine | Latest stable Godot preinstalled | Latest stable Godot; Unity/Unreal optional user add-ons |
| Honest limit | Forma: no sculpting, no rigging/animation authoring, no render engine — blockout/mesh ops/export only | Blender size; not Android |

Tier is packaging, not a paywall: connector, playbook, MCP surface and
Higgsfield client are identical and free in both.

## Verified here (2026-12-16, Linux x86_64)

### Forma — now renamed Sculta

- `npx -y forma-3d --help` → `forma 0.4.6 (WASM)`, with npm warning:
  `deprecated forma-3d@0.4.6: Renamed to sculta-3d`. The old name still
  works; new installs should use `sculta-3d`.
- `npm view forma-3d` → version `0.4.6`, unpacked size 1,565,326 bytes,
  license `GPL-3.0-or-later`.
- `npm view sculta-3d` → version `0.4.7`, unpacked size 2,037,741 bytes,
  license `GPL-3.0-or-later` (LICENSE file in the package is the GPLv3 text).
- Installed locally: `npm install sculta-3d@0.4.7` into
  `~/workspace/tools/forma/` → 2,039,581 bytes total; the WASM engine
  `node_modules/sculta-3d/wasm/sculta.wasm` is 1,702,671 bytes (the
  "~1.7 MB" figure). Bins: `sculta`, `sculta-3d`, `sculta-mcp`,
  `sculta-3d-mcp`. `sculta-3d version` → `sculta 0.4.7`.
- Real modeling run (both 0.4.6 via npx and 0.4.7 installed):
  script `part = box(2,2,1) | cut(cyl(0.4,2))`,
  `eval --strict --out part.glb` → watertight (`WT=ok`, genus 1,
  vol 3.501), GLB written: 5,280 bytes (0.4.6) / 5,324 bytes (0.4.7),
  `file` reports glTF binary v2. Outputs were in `/tmp`, not committed.
- Not verified: native Rust binary build, MCP server mode, Android/WASM
  embedding in the app.

### Godot — latest stable 4.8

- Latest stable confirmed via the official GitHub releases API:
  `4.8-stable`, published 2026-12-10. Downloaded the official
  `Godot_v4.8-stable_linux.x86_64.zip` (66,987,858 bytes,
  sha256 `df6cc1aa1dab73ae61bfe9607a4cbcd8e9d8312f1c2792bc7234c2c3bb3b8893`)
  to `~/workspace/tools/godot/`; extracted editor binary is
  138,918,352 bytes. `--version` → `4.8.stable.official.6b1d9928d`.
- Headless smoke: minimal `project.godot` in `/tmp` plus the Blender
  cube GLB → `--headless --editor --path <proj> --import --quit` exit 0,
  asset imported (`.godot/imported/cube.glb-*.scn`, 2,052 bytes).
  Note: plain `--headless --quit` on a project with no main scene exits
  1 with "no main scene defined" — expected project state, not an engine
  failure; the tool layer therefore uses the `--editor --import` form.
- License: MIT (official `LICENSE.txt` at tag `4.8-stable` fetched and
  read: permission-grant MIT text, Godot Engine contributors).
- Not verified: Windows/macOS/Android builds, export templates,
  running an actual game scene.

### Blender — Pro, already installed

- `~/workspace/tools/blender-5.3.1-linux-x64/blender --version` →
  `Blender 5.3.1`, build date 2026-12-08. Install dir 1,305,676,749
  bytes (~1.3 GB, matches the blueprint); binary 196,778,176 bytes.
- Headless smoke: `blender -b --python <script>` deleting the scene,
  adding a cube, exporting GLB → `/tmp/blender_cube.glb`, 1,756 bytes,
  glTF binary v2. That same GLB was then imported by Godot (above), so
  the Blender → Godot handoff is verified end to end for a trivial mesh.
- License: GPL-3.0-or-later for Blender itself, per
  `license/license.md` inside the install (third-party deps vary).
- Not verified: Windows Blender zip layout (fetch script assumes the
  standard `blender-<ver>-windows-x64.zip`), rigging/animation export.

### Unity / Unreal (optional, never bundled)

- Unity editor 6000.3.30f1 is present on this machine under
  `~/workspace/tools/unity-editors/`; the tool layer detects its
  presence only and deliberately does not launch it (licence/first-run
  flows). Unreal was not found on this machine. Neither is fetched by
  the scripts; the free alternative is always Godot.

## Fetch scripts

- `scripts/fetch-tools.sh` — Linux/macOS. `--lite` (default: Forma +
  Godot), `--pro` (adds Blender), `--only forma|godot|blender`,
  `TOOLS_DIR` override, pinned versions overridable by env
  (`GODOT_VERSION`, `FORMA_PACKAGE`, `BLENDER_VERSION`).
  Verified: `bash -n` clean, and a real run
  `TOOLS_DIR=/tmp/stage3-fetch-test bash scripts/fetch-tools.sh --only forma`
  installed sculta-3d 0.4.7 and printed `sculta 0.4.7`.
  The Godot/Blender branches mirror the manual commands verified above
  but were not re-run through the script (would re-download ~400 MB).
  macOS Blender is a `.dmg`: the script says so and stops short of
  installing it. Note: `download.blender.org` has returned 403 from
  this network before; if the Blender download fails, use an official
  mirror and set the same filename in `TOOLS_DIR`.
- `scripts/fetch-tools.ps1` — Windows equivalent (`-Pro`, `-Only`).
  **Not yet run on Windows** — written to the same pinned versions and
  official URLs; treat as unverified until run there.

## Tool layer code

`tools/` package: `detect_tools()` returns per-tool path, probed
version, executable size, install-dir size (Forma/Godot/Blender only —
walking Unity/Unreal installs is wasteful), source
(`env`/`bundle`/`path`/`npx`) and optional flag. Search order: env vars
(`FORMA_BIN`/`SCULTA_BIN`, `GODOT_BIN`, `BLENDER_BIN`, `UNITY_BIN`,
`UNREAL_BIN`), then bundle roots (`$HIGGSFIELD_TOOLS_DIR`,
`~/workspace/tools`, `./bundle/tools`, `./tools-bundle`), then PATH.
Forma falls back to `npx:sculta-3d` when only Node/npx is present;
detection never triggers that download. Run helpers `forma_eval`,
`blender_python`, `godot_headless_check` all take hard timeouts and
return a `RunResult`; callers must verify the output artifact exists
before ticking anything done (anti-fake rule).

Tests: `tests/test_tool_layer.py` (mocked subprocess + one real,
missing-tolerant detect).

## What is NOT verified yet

- Windows bundle end to end (`.ps1`, Godot/Blender Windows builds).
- Android Lite payload (Forma WASM in-app, Godot Android editor/export).
- Forma MCP server mode; native (non-WASM) Forma binary.
- Any real character pipeline (rig/animate/export) — only trivial
  cube/part meshes so far.
- Godot export templates and running a built game.
