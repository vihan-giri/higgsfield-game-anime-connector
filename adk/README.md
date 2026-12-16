# ADK Builder Crew — Muse's internal helpers (NOT part of Vihan's app)

**Read this first (Vihan's correction, 2026-12-16):** these ADK agents are
**not** part of Vihan's app/product and are **not** product-facing game/anime
directors. They are Muse's own internal helper team, made to make Muse's
building work easier. Nothing in this folder ships to users.

The product being built remains: the free connector/app (Windows + Android)
+ an MCP server and skill/plugin packaging so Claude and every MCP-capable
agent can add it + the strict game+anime playbook + the Forma/Godot/Blender
pipeline. See `../docs/BLUEPRINT.md` and `../docs/CONDITIONS-CHECKLIST.md`
(13 conditions). The pure-logic modules here prototype connector logic
(router, playbook loader, request validation) so Muse can test it before it
is built into the connector core; the logic is reusable, the crew is internal.

## The crew

| Agent | Internal job |
|---|---|
| `build_director` (root) | Muse's coordinator: fresh todo from exact tasks, delegates, routes models by capability, ticks only after verified proof |
| `re_catalog_analyst` | RE map + `data/catalog.json` upkeep (38 models: 8 image, 30 video); flags drift/unknowns, invents nothing |
| `playbook_writer` | Playbook chapters 00–05 and their chunk markers, sized by Tier S/M/L |
| `blueprint_checklist_keeper` | Guards the blueprint + 13 conditions: satisfied how, free alternative, honest limit |
| `request_validator_tester` | Tests Higgsfield request-validation logic; never submits, never spends |
| `docs_qa` | QA over docs/reports: numbers, invented features, fake-done language |

There are deliberately no `game_director` / `anime_director` agents: directing
the user's game or anime is the shipped connector's job, not this crew's.

## Pure-logic modules (testable without a live model)

- `model_router.py` — takes a BYOK model list (as a model-list check would
  return: provider, model id, capabilities, context, cost tier, tools,
  vision, key *label*) and assigns director / coder / video-prompt /
  character / QA roles to the cheapest eligible model. An unfillable role
  returns a plain `no_eligible_model` result with what is missing and the
  downgrade path. Entries carrying secret fields (`api_key`, `secret`, …)
  are rejected: the router never sees key values.
- `trainer.py` — playbook loader. Parses the `<!-- CHUNK: … -->` markers in
  `../playbook/*.md` (19 chunks) and assembles chunks by tier (S/M/L), task
  (core/higgsfield/game/anime/tools/mcp/full) and estimated-token budget.
  Core rules always load; every excluded chunk is reported with its reason.
  Markers are file-level declarations, so `SEGMENT_MAP` maps each chunk to
  the chapter segment(s) it covers. This is guidance, not retraining: an API
  model's parameters/memory cannot be erased via a key — the equivalent is
  system prompt + playbook + tools + isolated memory.
- `higgsfield_operator.py` — builds and validates
  `{model, prompt, media, settings}` requests against `../data/catalog.json`:
  unknown model, invalid setting value/key, out-of-range numbers, wrong
  media role, over-cap media, missing required media (DoP/Kling 2.5
  image-only, Kling O1/O3 first/last-frame, Grok video reference-only,
  Seedance Edit/Extend source video, Kling Motion still+driving video) and
  out-of-scope purpose (not game/anime) are all rejected with reasons. The
  **LTX start-frame quirk is blocked with a warning**, never silently dropped
  (RE map §2). `estimate_before_submit` is a placeholder that calls nothing
  and states what the real estimate step requires. No paid API is ever called
  from this folder.

`agent.py` wraps these as typed ADK function tools and builds the crew with
`build_crew(model=...)`; `root_agent` follows the ADK directory convention.

## Rules baked into every agent's instructions

Game+anime only for the product; BYOK single/many keys + model-list check +
capability routing (Tier S/M/L); strict playbook guidance with the honest
parameters-cannot-be-erased framing; anti-fake (fresh todo, tick only after
verified proof); free alternatives first (Open Higgsfield + user's own key
only when generating, Forma Lite instead of full Blender, Godot instead of
Unity/Unreal, BYOK/free-tier instead of paid APIs, local + GitHub instead of
paid hosting); MCP addable to Claude/every MCP agent, no-MCP = instructions
only; Cinema Studio / Soul ID are website-only; Higgsfield makes images/video,
not 3D meshes; no paywall/credit bypass, ever.

## Running it

ADK (`google-adk` 2.16.0) exists **only** in the project venv — system python
does not have it:

```bash
cd ~/workspace/projects/higgsfield-connector
~/workspace/projects/google-adk-python/.venv/bin/python -m adk.agent   # smoke: crew + sample routing
~/workspace/projects/google-adk-python/.venv/bin/python -m unittest discover -s tests -v
```

For a live crew run, point it at a model your key actually reaches (check the
model list first; never assume) via the environment, e.g.
`HF_BUILDER_MODEL=<model-id>`, and drive `adk.agent.root_agent` with an ADK
runner, or use the venv's `adk` CLI against this directory. Tests inject a
fake model (`BaseLlm` subclass, per the adk-agent-builder testing reference),
so they need no key and no network. The venv has no pytest; the tests use
stdlib `unittest` and are pytest-compatible if pytest is added later.

## Key handling

- No real keys in this folder, in code, files, logs or prompts — ever.
- LLM keys for a live crew run come from Muse's secure storage / environment
  at run time; never paste one into chat or commit a `.env`. (Never set
  `GOOGLE_API_KEY` to a surrogate value.)
- The Higgsfield platform key (`id:secret`) is never used here at all: this
  crew validates requests and describes the estimate step, it does not
  generate. In the shipped connector that key lives in OS secure storage,
  is used server/native-side only, and "key saved ≠ key verified"
  (BLUEPRINT.md §3, §9).

## Test proof (2026-12-16)

Command:

```bash
cd ~/workspace/projects/higgsfield-connector
~/workspace/projects/google-adk-python/.venv/bin/python -m unittest discover -s tests -v
```

Result: `Ran 25 tests in 0.619s — OK`. Coverage: crew + tools load with the
internal framing and no product-facing directors; fake-model run through
`InMemoryRunner`; conditions tool reads exactly 13; router assigns the sample
multi-API list sensibly/cheapest, reports `no_eligible_model` plainly, and
rejects secret fields; trainer chunk index (19), Tier S game load (core +
overview/verify, M/L chunks excluded with reasons incl. the hf-models
catalog-slice note), Tier L full load, budget exclusion keeping core;
operator catalog counts (38/8/30), valid game (Seedance 2.5 reference) and
anime (Kling 3 Std start+end) requests, and rejection of invalid model,
setting, range, media role/cap, missing required media, LTX start frame and
out-of-scope purpose; estimate placeholder calls nothing.

## Honest limits

- Internal tooling only; it proves logic, not the shipped app. Connector
  core, MCP server and packaging are later stages (BLUEPRINT.md §13).
- No live Higgsfield generation has been run (no funded platform key), so
  request mappings are catalog/docs-verified, not account-verified (RE §8).
- Catalog is the local 38; the official catalog is 50+ and newer — refresh
  `data/catalog.json`, don't hardcode around it.
- Sample router models are fictional ids; real routing uses the user's own
  model-list check results.
- Playbook chunk text mapping (`SEGMENT_MAP`) is a loader convention because
  markers are declarations at the top of each chapter, not inline delimiters;
  if chapters are restructured, update the map and the tests will catch drift.
