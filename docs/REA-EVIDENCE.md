# REA Evidence Log (2026-12-16)

Vihan's order: REA reverse-engineering first, using REA itself as the main
tool; then (15:01 IST) both methods permitted — REA plus source/public
reading, whichever works best. Two targets, labelled throughout:

- **Target 1 — Open Higgsfield** (our local install,
  `~/workspace/projects/open-higgsfield`): source + REA JS analysis.
- **Target 2 — Higgsfield itself** (higgsfield.ai / platform API): public
  pages only. Its server is closed; REA cannot reach it, and no binary/app
  of Higgsfield's was available or analyzed. Findings about Target 2 in the
  RE map come from public docs/pages (URLs in RE map §9), never from REA.

## REA commands actually run (outputs in `data/rea-evidence/`)

| Command | Result | Output file |
|---|---|---|
| `~/.local/bin/rea --version` | exit 0, `7.1.0` | `rea-version.txt` |
| `~/.local/bin/rea --help` | exit 0, 231-command surface listed | `rea-help.txt` |
| `~/.local/bin/rea analyze-javascript-application ~/workspace/projects/open-higgsfield/src --json` | exit 0, ~20s, coverage 499/499 complete-within-view, evidence `ev_b276e919…` (parent `ev_8a1b8cb7…`); static graph candidates only, added no facts beyond source reading | `rea-js-src.json` (+ `.stderr` progress) |
| `timeout 180 ~/.local/bin/rea analyze-javascript-application ~/workspace/projects/open-higgsfield/.next --json` | **timed out at 180s (exit 124), analysis cancelled**; partial observation only (coverage view 1665/1665, evidence `ev_2aa3e353…`, parent `ev_20b2a33f…`); built-bundle analysis NOT completed — do not cite as verified | `rea-js-next-build.json` (+ `.stderr`) |
| `~/.local/bin/rea doctor` | exit 1, `healthy: false` — Ghidra/Hopper/IDA/JADX/Kuna not installed/configured; node 24.22.1 + ubuntu 24.04 OK | `rea-doctor.txt` |
| `~/.local/bin/rea capabilities` | exit 0, provider capabilities listed | `rea-capabilities.txt` |

## What REA could not reach (plain limits)

- Higgsfield's closed server/models: no artifact exists locally; REA has
  nothing to open. Public docs/pages are the only evidence for Target 2.
- No live generation: no platform key/balance (Vihan has none), so request
  mappings are source/docs-verified, not account-verified.
- Native decompilation providers (Ghidra/Hopper/IDA/JADX/Kuna) not installed;
  irrelevant for Target 1 (complete source available), would matter only if
  a shipped binary target appears.
- The `.next` built bundle is large; REA JS analysis of it did not finish
  within 180s. Source-tree analysis (499/499) is the completed REA evidence.
