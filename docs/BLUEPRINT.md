# Blueprint — Higgsfield Free Connector (Game + Anime Only)

Date: 2026-12-16. Stage 1, step 2 (after reverse engineering).
Foundation, cited throughout as **RE §n**:
`docs/REVERSE-ENGINEERING-MAP.md` (417 lines) and `data/catalog.json`
(38 models verified from Open Higgsfield source: 8 image, 30 video).
Conditions: `docs/CONDITIONS-CHECKLIST.md` (13 conditions).
Playbook seed: `playbook/00`–`05`.

**What this is.** A free connector/app that (a) operates Higgsfield
generation through the user's own platform key, (b) trains/guides the
user's own LLM (BYOK, one or many keys) with a strict game+anime
playbook, routed by each model's capability, (c) connects that agent to
a local 3D/game tool layer (Forma + Godot in Lite, full Blender in Pro),
and (d) is addable to Claude and every MCP-capable agent as an MCP
server + skill/plugin package, alongside a standalone Windows/Android
app distributed via GitHub.

**What this is not.** No credit/paywall bypass, no change to Higgsfield
server code, no erasing/retraining an API model's parameters or memory
(impossible via a key — the equivalent is system prompt + playbook/skills
+ tools + isolated memory, RE §7). Higgsfield generation itself needs a
platform `id:secret` key with prepaid balance (RE §4; Vihan has none
today); the connector around it is free.

---

## 1. Architecture overview

```
┌─────────────────────────── user surfaces ───────────────────────────┐
│ Standalone app (Windows / Android APK)   Claude · Codex ·           │
│                                          Antigravity · Kilo · any   │
│                                          MCP agent (via MCP server) │
└──────────────┬───────────────────────────────────┬──────────────────┘
               │                                   │ MCP (stdio / local HTTP)
┌──────────────▼───────────────────────────────────▼──────────────────┐
│ Connector core (one codebase, local-first, no paid hosting)         │
│  1. Key registry      multi-API keys, secure storage, model check   │
│  2. Capability router picks model+playbook chunks per task          │
│  3. Playbook/trainer  strict game+anime rules, chunked by context   │
│  4. Higgsfield client official API, signed uploads, poll, download  │
│  5. Tool layer        Forma / Godot / Blender (Lite vs Pro)         │
│  6. Anti-fake ledger  todo → verified proof, no simulated work      │
└──────┬──────────────────┬───────────────────┬───────────────────────┘
       │ user's LLM APIs  │ api.higgsfield.ai │ local binaries
       │ (BYOK)           │ (user's id:secret)│ Forma/Godot/Blender
```

Design principles: local-first (no server of ours to pay for); every
paid dependency is the user's own key, used only at the moment of use;
catalog and playbook are data files, refreshable without an app update
(RE §4: official catalog is 50+ models and newer than the local 38, so
the catalog must not be frozen).

## 2. Lite vs Pro

| | Lite | Pro (desktop) |
|---|---|---|
| Platforms | Windows + Android APK | Windows desktop |
| Modeling | Forma (~1.7MB headless modeling tool) | Full Blender preinstalled (GPL, ~1.3GB; not Android) |
| Engine | Latest Godot preinstalled | Latest Godot; Unity/Unreal optional add-ons |
| Higgsfield | Same client, same playbook | Same |
| MCP server | Yes (desktop side; on Android, app-internal tools) | Yes |
| Honest limit | Forma: no sculpting, no animation, no render engine — blockout/mesh ops/export only | 1.3GB download; desktop only |

Both tiers share connector core, playbook, catalog, and MCP surface.
Tier is a packaging difference, not a feature paywall: everything the
connector itself does is free in both.

## 3. Multi-API key registry + model-list check + capability router

**Registry.** User adds one or many keys, each tagged by provider and
purpose: `llm` keys (any OpenAI-compatible / provider API the user owns,
including free-tier), one `higgsfield` key (`id:secret` pair, RE §4),
optional `engine` tokens. Keys live only in OS secure storage (§9),
never in chat, files, logs, or prompts. The registry stores metadata
only outside secure storage: provider, label, added date, last check
result, model list snapshot.

**Model-list check.** On adding a key and on demand, the connector calls
the provider's model-list endpoint (for LLM keys) and records exactly
which models that key can reach. For the Higgsfield key there is no
verified model-list call in the RE map; the check is: format validation
(`id:secret`, RE §5 — saving proves nothing), then a cheap
estimate/status probe if available, never a paid generation as a test
(RE §5 lesson). UI must show "key saved ≠ key verified" until a probe
succeeds. Model lists are re-checked, not assumed: a model that
disappears is dropped from routing with a visible note.

**Capability router.** Each discovered model is classified by capability
tier from observable facts (context size if reported, tool/function
support, vision input, output limits) plus a user-overridable profile:

- **Tier S (small context / no tools):** gets core rules + one pipeline
  chunk at a time; connector executes tools on its behalf and feeds back
  results; strict step-by-step, one decision per turn.
- **Tier M (medium context, tools):** core + relevant pipeline + Higgsfield
  operation chunks; calls MCP tools itself.
- **Tier L (large context, tools, vision):** full playbook; can review
  generated stills/clips visually and iterate.

Routing rules: task type → required capabilities (e.g. "review this
frame" needs vision; "run 12-shot cutscene batch" needs tools + long
context); among eligible models prefer free-tier / cheapest user key;
if no eligible model, say so plainly and offer the downgrade path
(smaller chunks, human-in-loop) instead of pretending. Higgsfield model
choice is routed the same way by input shape from `catalog.json`
(media roles + settings allow-lists, RE §2), never by hype (RE §7).

## 4. Playbook / trainer loader with capability chunking

The playbook (`playbook/00`–`05`) is the trainer. Loading is chunked:
each file carries `<!-- CHUNK: id | tiers: S/M/L | est-tokens: n -->`
markers. The loader assembles, per model tier and task:

1. `00-core-rules` always (scope lock: game+anime only, anti-fake,
   key hygiene, free-vs-paid boundary) — the "forget everything else"
   equivalent: system prompt instructs the model that inside this
   connector it is a game/anime production agent and must refuse or
   redirect out-of-scope work (RE §7 rule 7).
2. The one pipeline chunk matching the task (`02` game or `03` anime),
   plus `01` when Higgsfield generation is involved, `04` when
   Forma/Godot/Blender work is involved, `05` when packaging/connecting
   agents.
3. Catalog slice: only the Higgsfield models relevant to the shot type
   (from `catalog.json`), not all 38, for Tier S/M.

Isolated memory: per-project memory file (characters, reference sheets,
shot list, decisions) stored locally, injected with the chunks; it is
the connector's memory, not the model's — switching keys/models keeps
the project intact. This is the honest equivalent of "training": system
prompt + playbook + tools + isolated memory (RE §7).

## 5. Higgsfield integration

Two routes, one client core:

- **Official API (primary):** base `https://api.higgsfield.ai`, console
  `https://open.higgsfield.ai`, docs `https://docs.higgsfield.ai`
  (RE §4). Auth `Authorization: Key id:secret`. Submit
  `POST /{model-path}`, poll `GET /requests/{id}/status` (RE §3–§4).
- **Open Higgsfield studio (companion UI):** the BYOK Next.js studio
  (RE §1) can be bundled/launched for manual composing; it is a front
  end over the same platform API, not a model. Its local quirks are not
  inherited blindly (below).

Client rules, each grounded in the RE map:

- **Signed uploads preferred:** `POST /files/generate-upload-url`
  `{content_type}` → PUT file to `upload_url` with returned headers, no
  auth header → use `public_url` (RE §4). Not Vercel Blob (needs a
  separate account/token; the local studio's upload route is openly
  callable, RE §5 — we do not ship an open upload endpoint).
- **Catalog-driven:** model ids, media roles/caps, settings allow-lists
  and platform paths come from `catalog.json` (RE §2), validated
  client-side before submit; never invent a model id, path, or
  parameter (RE §7 rule 2). Catalog is refreshable data (official
  catalog 50+, RE §4).
- **Estimate before submit** where the estimate endpoint is available,
  show cost, draft cheap (720p/short), final once (RE §3, §7 rule 1).
  Pricing is never hardcoded — secondary sources conflict (RE §6, §8);
  link to console / use estimate.
- **Polling:** batched, 4s interval, 10-minute deadline, terminal
  statuses `completed | failed | nsfw | canceled` (RE §3). Add the
  cancel call `POST /requests/{id}/cancel` that the local studio lacks
  (RE §3); stopping polling alone does not cancel.
- **Download immediately:** outputs are guaranteed ≥7 days only
  (RE §1, §4); save to project folders with shot metadata (model,
  prompt, settings, request_id) for reproducibility (RE §7 rule 5).
- **No duplicate submit** on ambiguous timeout; handle
  failed/nsfw/canceled without blind retry; failures are refunded per
  official help (RE §4, §7 rule 4).
- **Known quirk — LTX:** LTX 2.5 Fast/Pro declare `start≤1` but their
  paths end `/fast`/`/pro`, so no image path is derived and a start
  frame would be silently dropped (RE §2). Connector must warn and
  block start-frame use on LTX until the real endpoint schema is
  verified; never silently drop user media.
- **Image-only models:** DoP and Kling 2.5 are image-to-video only;
  Kling O1/O3 first/last-frame only; Grok Imagine Video 1.5
  reference-only (RE §2). Require the declared media; do not rely on
  the unverified prompt-only fallback (RE §8).
- **Website-only features:** Cinema Studio 4.0 (Director's Panel, 30+
  camera presets) and Soul ID character training have **no API endpoint
  found** (RE §6, §8). The playbook teaches the workaround: prompt-level
  camera grammar using Cinema Studio's preset vocabulary, and
  reference-sheet consistency (locked character sheet passed as
  references/start frames) instead of Soul ID (RE §7). Never present
  these as API features.
- **Honesty about 3D:** Higgsfield outputs images/video, not
  meshes/rigs (RE §7). 3D characters are made in the tool layer (§6);
  Higgsfield supplies concept, texture reference, cutscene, trailer.
- Key handling: server-side / secure storage only, never in client
  bundle, browser/mobile code paths that expose it, logs, or prompts
  (RE §3, §5). On Android the key stays in Keystore-backed storage and
  calls go through the app's native layer, not a WebView.

## 6. Forma / Godot / Blender tool layer

- **Forma (Lite):** ~1.7MB headless modeling — primitive/blockout mesh
  creation, transforms, simple edits, UV basics, glTF/OBJ export.
  Honest limit: no sculpting, no rigging/animation authoring, no render
  engine. Good for props, level blockout, placeholder characters that
  Godot/Blender later refine.
- **Godot (Lite + Pro):** latest stable preinstalled; the default
  engine. Connector scaffolds projects, imports glTF, sets up scenes,
  runs headless export checks. Free and open source — the free
  alternative to Unity/Unreal.
- **Blender (Pro):** full Blender preinstalled (GPL, ~1.3GB, desktop
  only). Connector drives it headless (`blender -b --python`) for
  modeling ops, rigging, animation, texture baking, glTF/FBX export to
  Godot/Unity/Unreal. This is where real 3D character creation happens:
  concept sheet (Higgsfield image) → model/sculpt → rig → animate →
  export → engine import, each step verified by file existence + render
  /screenshot proof, not assertion.
- **Unity/Unreal (optional):** user-installed add-ons; connector can
  export to them and document the import path, but never bundles or
  requires them. Free alternative is always Godot.
- Pipeline contract: every tool operation returns a verifiable artifact
  (file path, size, screenshot/render, engine import log) recorded in
  the anti-fake ledger (§8).

## 7. MCP server surface + skill/plugin packaging

One MCP server (stdio for desktop agents; local HTTP where the host
requires it) exposes the connector core. Tool list:

**Higgsfield operation**
- `hf_catalog_list` — models by kind/role from catalog.json (refreshable)
- `hf_model_info` — settings allow-list, media caps, paths for one model
- `hf_estimate` — cost estimate before submit (when endpoint available)
- `hf_upload` — signed-upload flow, returns public_url (RE §4)
- `hf_generate` — validated submit (role caps + allow-list enforced,
  LTX start-frame blocked with warning)
- `hf_status` / `hf_poll` — batched status, 4s/10-min discipline (RE §3)
- `hf_cancel` — `POST /requests/{id}/cancel`
- `hf_download` — save output + shot metadata to project folder

**Trainer / playbook**
- `playbook_load` — assemble chunks for a task + model tier (§4)
- `playbook_rules` — core rules only (scope lock, anti-fake, key hygiene)
- `project_memory_get` / `project_memory_set` — isolated per-project memory

**Model routing**
- `keys_list` — providers/labels/check status (never key values)
- `models_check` — re-run model-list check per key, return snapshot
- `route_task` — given task type, return chosen model + tier + chunks,
  or plain "no eligible model" with downgrade path

**Forma / Godot / Blender pipeline**
- `forma_op` — headless modeling op → exported mesh artifact
- `godot_project` / `godot_import` / `godot_run_check` — scaffold,
  import asset, headless verification
- `blender_op` — headless Blender python op (Pro) → artifact + proof render
- `pipeline_export` — character/asset export chain with per-step proof

**Anti-fake**
- `todo_set` / `todo_verify` — fresh todo from exact tasks; tick only
  with proof artifact attached (§8)

**Packaging per agent family** (same server + playbook, thin wrappers):
- **Claude (Desktop/Code):** MCP config entry + skill folder
  (`SKILL.md` pointing at playbook chunks).
- **Codex:** MCP entry in `config.toml` + skill/instructions file.
- **Antigravity:** MCP entry in its `mcp_config.json` + skill.
- **Kilo Code (VS Code):** MCP server entry in Kilo settings + rules file.
- **Any MCP agent:** documented stdio command + tool list above.
- **No-MCP agents (honest limit):** playbook as plain instructions only —
  the agent can follow the method but cannot call Higgsfield/tools
  through the connector; user runs those steps in the standalone app.

## 8. Strict rulebook outline (full text: playbook/00)

1. Scope lock: game + anime only; refuse/redirect everything else.
2. Anti-fake: fresh todo from the exact tasks; tick only after verified
   completion with proof (file, screenshot, status, log); no simulated
   work, no fake activity; idle means idle.
3. No paywall/credit bypass, ever; generation uses the user's own
   Higgsfield key + balance only.
4. Never invent model ids, paths, parameters, prices, or features;
   catalog.json + RE map are the source; unknowns are marked unknown.
5. Estimate before spend; draft cheap, final once; download outputs
   immediately (≥7-day retention, RE §4).
6. Key hygiene: secure storage only; never chat/files/logs/prompts.
7. Media by correct role within caps; warn on LTX start-frame quirk;
   require declared media for image-only models.
8. Cinema Studio / Soul ID are website-only; use prompt camera grammar
   + reference sheets; never claim API access to them.
9. Higgsfield makes images/video, not 3D meshes; 3D truth lives in
   Forma/Blender/Godot artifacts.
10. Report limits plainly with the free alternative; never call a build
    final before it is verified where the user will run it.

## 9. Security

- Keys in OS secure storage: Windows DPAPI/Credential Manager, Android
  Keystore, macOS/Linux keychain where applicable. Never in chat, repo,
  config files, logs, prompts, localStorage/IndexedDB (RE §5).
- Higgsfield secret never reaches browser/WebView code (RE §3); all
  platform calls from native/server-side layer with
  `Authorization: Key id:secret`.
- No open upload endpoint; signed-upload flow only (RE §4–§5).
- Model-path validation as in RE §4 (allow-list regex, no `..`).
- Playbook/catalog updates are signed data files from the GitHub repo;
  a tampered playbook must not be able to exfiltrate keys — tools that
  touch keys never return key values (`keys_list` is metadata only).

## 10. Windows + Android packaging via GitHub

- Single repo on GitHub: connector core, playbook, catalog, MCP server,
  packaging scripts. Releases publish: Windows installer/portable zip
  (Lite; Pro as larger desktop bundle or first-run Blender download),
  Android APK (Lite), MCP server package, skill/plugin bundles per
  agent family.
- Free alternative to paid hosting: local app + GitHub Releases
  distribution; no server of ours, no hosting bill, works offline except
  the user's own API calls.
- APK is sideload/GitHub-distributed (no store fee); updates checked
  against GitHub releases. Blender (1.3GB) is never in the APK; Forma
  (~1.7MB) + Godot are the Lite payload.

## 11. Free-vs-paid boundary

| Layer | Free (connector) | Paid (user's own, only when used) |
|---|---|---|
| App, MCP server, playbook, catalog | ✔ free, GitHub | — |
| Forma, Godot, Blender | ✔ free/open source | — |
| LLM brain | BYOK incl. free-tier keys | User's paid API if they choose |
| Higgsfield generation | Open Higgsfield studio + connector client | Platform `id:secret` + prepaid balance ($5 min top-up, RE §4) |
| Unity/Unreal | Optional, never required | User's own licence if they add them |
| Hosting/distribution | Local + GitHub | — |

## 12. Conditions checklist — satisfaction map

| # | Condition | (a) How satisfied | (b) Free alternative for paid part | (c) Honest limit |
|---|---|---|---|---|
| 1 | Free connector | App/MCP/playbook/catalog free via GitHub (§10–11) | — | Generation + optional paid LLM keys are user's own cost |
| 2 | Game + anime ONLY | Scope lock in core rules + router refuses/redirects (§4, §8) | — | A determined user can edit local files; rule binds the agent, not physics |
| 3 | BYOK single/many keys, model-list check, route/train by capability | Key registry + model-list check + capability router (§3) | Free-tier LLM keys supported | Higgsfield key has no verified model-list call; probe = estimate/status (RE §5) |
| 4 | Strict playbook training by capability | Chunked playbook loader, tier S/M/L (§4) | — | Parameters/memory cannot be erased via key; system prompt+playbook+tools+isolated memory is the equivalent (RE §7) |
| 5 | Higgsfield video/animation operation | Official API client + Open Higgsfield companion (§5) | Studio/client free; pay only when generating | Needs platform `id:secret` + credits; no bypass; Cinema/Soul ID website-only (RE §6) |
| 6 | 3D character creation | Concept→Forma/Blender→rig/animate→export chain (§6) | Forma in Lite | Higgsfield makes no meshes (RE §7); Forma no sculpt/animation/render; quality depends on tool tier + user assets |
| 7 | Blender connection/export | Headless Blender ops + glTF/FBX export (Pro, §6) | Forma export in Lite | Full Blender is desktop-only, 1.3GB |
| 8 | Forma + latest Godot preinstalled in Lite | Lite bundle (§2, §10) | — (both free) | Forma is not full Blender; Godot version pinned per release, updated via GitHub |
| 9 | Full Blender preinstalled in Pro desktop | Pro bundle / first-run download (§2, §10) | Forma Lite | GPL 1.3GB; not Android |
| 10 | Unity/Unreal optional | Export paths + docs; never bundled/required (§6) | Godot | User installs/licences them; connector cannot verify inside them without user setup |
| 11 | Windows + Android APK via GitHub | GitHub Releases (§10) | Local/GitHub vs paid hosting | Sideload APK (no Play Store listing promised); Blender not in APK |
| 12 | Anti-fake verified completion | Todo ledger + proof artifacts (§8, MCP `todo_*`) | — | Proof shows artifact exists/runs; artistic quality still needs human eyes |
| 13 | Addable to Claude + every AI agent | MCP server + skill/plugin packaging per family (§7) | — | Agents without MCP/tool support get playbook as instructions only |

## 13. Staged roadmap

- **Stage 1 (now):** RE map ✔ → this blueprint + playbook seed → ADK
  agent build on the playbook (per Vihan's order: RE first, conditions/
  free alternatives second, ADK third). **ADK agents are Muse's internal
  build helpers only — not part of the shipped product.** The product is
  the free connector/app (Windows/Android) + MCP/skill for Claude and other
  agents + playbook + Forma/Godot/Blender pipeline.
- **Stage 2:** Connector core: key registry, model-list check, router,
  playbook loader; Higgsfield client (signed upload, estimate, submit,
  poll, cancel, download) against catalog.json; dry-run mode with no key.
- **Stage 3:** MCP server + skill/plugin packages (Claude, Codex,
  Antigravity, Kilo); verify tool list end-to-end with a free-tier key.
- **Stage 4:** Tool layer: Forma ops, Godot scaffold/import/check,
  Blender headless ops (Pro); character pipeline proof artifact.
- **Stage 5:** Packaging: Windows Lite/Pro + Android APK via GitHub
  Releases; first real Higgsfield generation only when user supplies a
  funded platform key.

## 14. Risks

- **Catalog drift:** official catalog 50+ and changing (RE §4, §8);
  mitigated by refreshable catalog data + model-list re-checks.
- **Unverified mappings:** no live generation run yet (no key/balance,
  RE §8); per-model schemas may accept more fields; LTX quirk and
  prompt-only fallbacks unverified. Mitigation: validate against
  catalog, warn/block known quirks, mark unknowns.
- **Pricing volatility:** secondary sources conflict (RE §6); never
  hardcode, estimate via API / link to console.
- **Key leakage:** the catastrophic failure; mitigated by secure
  storage, metadata-only listing, no browser exposure (§9).
- **Scope creep:** game+anime lock is a product rule; every feature
  request outside it is refused by design.
- **Forma expectations:** ~1.7MB tool cannot sculpt/animate/render;
  say so up front, route real character work to Blender (Pro) or
  Godot-side refinement.
- **Retention loss:** outputs ≥7 days only (RE §4); auto-download with
  metadata is mandatory, not optional.
- **Agent variance:** small models will still err; chunking + connector-
  executed tools + anti-fake proof reduce, not eliminate, this.
