# 05 — MCP and Agent Packaging

<!-- CHUNK: mcp-overview | tiers: S,M,L | est-tokens: 500 -->
<!-- CHUNK: mcp-tools | tiers: M,L | est-tokens: 800 -->
<!-- CHUNK: mcp-packaging | tiers: M,L | est-tokens: 700 -->

Condition 13: the connector must be addable to Claude and every AI
agent, alongside the standalone Windows/Android app. One MCP server
exposes the connector core; thin skill/plugin wrappers adapt it per
agent family. Agents without MCP/tool support get the playbook as
instructions only — that limit is stated, never hidden.

## MCP server

Transport: stdio for desktop agents; local HTTP only where the host
requires it. The server holds no keys in its config files — keys are
read from OS secure storage at call time and never returned by any
tool (core rule 8).

### Tool list

Higgsfield operation (grounded in RE §3–§4):
- `hf_catalog_list` — models by kind/role from catalog.json
- `hf_model_info` — settings allow-list, media caps, platform paths
- `hf_estimate` — cost estimate before submit, when available
- `hf_upload` — signed-upload flow → `public_url` (RE §4)
- `hf_generate` — validated submit; role caps + allow-list enforced;
  LTX start-frame blocked with warning (RE §2)
- `hf_status` / `hf_poll` — batched polling, 4s interval, 10-min
  deadline, terminal statuses (RE §3)
- `hf_cancel` — `POST /requests/{id}/cancel`
- `hf_download` — output + shot metadata into the project folder

Trainer / playbook:
- `playbook_load` — assemble chunks for task + model tier (S/M/L)
- `playbook_rules` — core rules only (00)
- `project_memory_get` / `project_memory_set` — isolated per-project
  memory (characters, sheets, shot list, decisions)

Model routing:
- `keys_list` — provider/label/check-status metadata only, never values
- `models_check` — re-run model-list check per key; return snapshot
- `route_task` — chosen model + tier + chunks, or plain
  "no eligible model" with the downgrade path

Forma / Godot / Blender pipeline:
- `forma_op` — headless modeling op → exported mesh artifact
- `godot_project` / `godot_import` / `godot_run_check`
- `blender_op` — headless Blender op (Pro) → artifact + proof render
- `pipeline_export` — export chain with per-step proof

Anti-fake:
- `todo_set` — fresh todo from the exact tasks
- `todo_verify` — tick only with a proof artifact attached

## Capability routing in practice

1. On key add / on demand: `models_check` records which models each
   BYOK key can actually reach (free-tier included). Higgsfield key:
   format check + estimate/status probe; "saved ≠ verified" (RE §5).
2. Classify each model Tier S (small context/no tools), M (medium +
   tools), L (large + tools + vision) from observable capabilities.
3. `route_task` matches task → required capabilities → cheapest
   eligible user key; loads playbook chunks sized for the tier
   (S: core + one pipeline chunk, connector executes tools;
   M: core + pipeline + 01; L: full playbook + visual review).
4. No eligible model → say so, offer downgrade (smaller chunks,
   human-in-loop, standalone app steps). Never fake capability.

## Packaging per agent family

- **Claude (Desktop/Code):** MCP config entry (stdio command) + skill
  folder with `SKILL.md` that loads playbook chunks on game/anime tasks.
- **Codex:** MCP entry in `config.toml` + skill/instructions file.
- **Antigravity:** MCP entry in `mcp_config.json` + skill.
- **Kilo Code (VS Code):** MCP server entry in Kilo settings + rules
  file pointing at the playbook.
- **Any MCP agent:** documented stdio command + tool list above;
  verify with `hf_catalog_list` + `playbook_rules` as the smoke test.
- **No-MCP agents:** playbook files as plain instructions; the agent
  plans and writes prompts, the user runs generation/tools in the
  standalone app. State this mode clearly.

Distribution: GitHub repo + Releases — Windows Lite/Pro, Android APK
(Lite; Forma+Godot payload, never 1.3GB Blender), MCP server package,
skill/plugin bundles. Free alternative to paid hosting: local app +
GitHub. Updates to playbook/catalog ship as signed data files; a
tampered playbook must not exfiltrate keys — key-touching tools never
return key values.

## Verification before claiming "connected"

Tick "agent connected" only after: server starts, tool list returns,
`playbook_rules` loads, and one harmless tool call succeeds
(`hf_catalog_list` or `keys_list`). A config file written is not a
connection proven (core rule 4).
