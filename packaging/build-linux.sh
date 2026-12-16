#!/usr/bin/env bash
# Optional Linux binary via the same spec (proves the spec parses/packs;
# a Linux binary is NOT a Windows EXE and must never be shipped as one).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m PyInstaller --clean --noconfirm packaging/higgsfield-connector.spec
ls -lh dist/higgsfield-connector
