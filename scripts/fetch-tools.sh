#!/usr/bin/env bash
# Fetch the free tool layer into a bundle/tools directory OUTSIDE the repo.
# Binaries are never committed; this script is how a fresh machine gets them.
#
# Usage:
#   scripts/fetch-tools.sh [--lite|--pro|--all] [--only forma|godot|blender]
#   TOOLS_DIR=/path/to/tools scripts/fetch-tools.sh --lite
#
# Lite = Forma/Sculta (npm, ~2 MB) + Godot (official release zip, ~64 MB)
# Pro  = Lite + Blender (official tar.xz, ~350 MB download / ~1.3 GB installed)
# Unity/Unreal are optional user-installed add-ons and are never fetched here.
#
# Pinned versions (override via env): verified 2026-12-16, see docs/BUNDLES.md.
set -euo pipefail

GODOT_VERSION="${GODOT_VERSION:-4.8-stable}"
FORMA_PACKAGE="${FORMA_PACKAGE:-sculta-3d@0.4.7}"   # formerly forma-3d (<=0.4.6)
BLENDER_VERSION="${BLENDER_VERSION:-5.3.1}"
TOOLS_DIR="${TOOLS_DIR:-$HOME/workspace/tools}"

TIER="lite"
ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --lite) TIER="lite" ;;
    --pro|--all) TIER="pro" ;;
    --only) ONLY="${2:?--only needs forma|godot|blender}"; shift ;;
    -h|--help) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

want() { [ -z "$ONLY" ] || [ "$ONLY" = "$1" ]; }

OS="$(uname -s)"
ARCH="$(uname -m)"
case "$OS/$ARCH" in
  Linux/x86_64)  GODOT_ASSET="Godot_v${GODOT_VERSION}_linux.x86_64.zip"
                 BLENDER_ASSET="blender-${BLENDER_VERSION}-linux-x64.tar.xz" ;;
  Linux/aarch64) GODOT_ASSET="Godot_v${GODOT_VERSION}_linux.arm64.zip"
                 BLENDER_ASSET="blender-${BLENDER_VERSION}-linux-arm64.tar.xz" ;;
  Darwin/arm64)  GODOT_ASSET="Godot_v${GODOT_VERSION}_macos.arm64.zip"
                 BLENDER_ASSET="blender-${BLENDER_VERSION}-macos-arm64.dmg" ;;
  Darwin/x86_64) GODOT_ASSET="Godot_v${GODOT_VERSION}_macos.x86_64.zip"
                 BLENDER_ASSET="blender-${BLENDER_VERSION}-macos-x64.dmg" ;;
  *) echo "unsupported platform $OS/$ARCH; on Windows use fetch-tools.ps1" >&2; exit 1 ;;
esac

mkdir -p "$TOOLS_DIR"
echo "tools dir: $TOOLS_DIR (tier: $TIER${ONLY:+, only: $ONLY})"

if want forma; then
  echo "== Forma/Sculta ($FORMA_PACKAGE) via npm =="
  command -v npm >/dev/null || { echo "npm not found; install Node.js first" >&2; exit 1; }
  mkdir -p "$TOOLS_DIR/forma"
  (cd "$TOOLS_DIR/forma" && [ -f package.json ] || npm init -y >/dev/null)
  (cd "$TOOLS_DIR/forma" && npm install "$FORMA_PACKAGE")
  "$TOOLS_DIR/forma/node_modules/.bin/sculta-3d" version \
    || "$TOOLS_DIR/forma/node_modules/.bin/forma-3d" version
fi

if want godot; then
  echo "== Godot $GODOT_VERSION (official GitHub release) =="
  mkdir -p "$TOOLS_DIR/godot"
  URL="https://github.com/godotengine/godot/releases/download/${GODOT_VERSION}/${GODOT_ASSET}"
  curl -fL -o "$TOOLS_DIR/godot/$GODOT_ASSET" "$URL"
  (cd "$TOOLS_DIR/godot" && unzip -o "$GODOT_ASSET")
  BIN="$(find "$TOOLS_DIR/godot" -maxdepth 2 -type f -name 'Godot_v*' ! -name '*.zip' | head -1)"
  [ -n "$BIN" ] && chmod +x "$BIN" && "$BIN" --version || true
fi

if [ "$TIER" = "pro" ] && want blender; then
  echo "== Blender $BLENDER_VERSION (Pro desktop, ~1.3 GB installed) =="
  case "$BLENDER_ASSET" in
    *.dmg) echo "macOS: download $BLENDER_ASSET from https://www.blender.org/download/ and install manually" >&2 ;;
    *)
      MAJOR_MINOR="$(echo "$BLENDER_VERSION" | cut -d. -f1,2)"
      URL="https://download.blender.org/release/Blender${MAJOR_MINOR}/${BLENDER_ASSET}"
      curl -fL -o "$TOOLS_DIR/$BLENDER_ASSET" "$URL"
      tar -xf "$TOOLS_DIR/$BLENDER_ASSET" -C "$TOOLS_DIR"
      "$TOOLS_DIR/blender-${BLENDER_VERSION}-linux-x64/blender" --version | head -1 \
        || "$TOOLS_DIR/blender-${BLENDER_VERSION}-linux-arm64/blender" --version | head -1
      ;;
  esac
fi

echo "done. Verify with: python3 -c \"from tools import detect_tools; [print(v.to_dict()) for v in detect_tools().values()]\""
