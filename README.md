<div align="center">

# 🎬 Higgsfield Game + Anime Connector

### Turn any API model into a game-making and anime-making specialist.

**Free connector · Bring your own API keys · Strict playbook training ·
Forma + Godot + Blender pipeline · MCP for Claude and every AI agent**

[![Higgsfield Game and Anime Connector status: Stages 1-4 built, dry-run verified](https://img.shields.io/badge/status-Stages%201--4%20built-brightgreen)](#-status)
[![38 Higgsfield AI video and image models mapped in the connector catalog](https://img.shields.io/badge/Higgsfield%20models%20mapped-38-blue)](#-what-the-reverse-engineering-found)
[![Strict game-making and anime-making playbook: 6 chapters](https://img.shields.io/badge/playbook-6%20chapters-purple)](#-the-playbook)
[![Tests: 121 passing](https://img.shields.io/badge/tests-121%20passing-success)](#-repository-structure)
[![Free BYOK connector cost: the connector is free, Higgsfield generation needs your own platform key](https://img.shields.io/badge/connector%20cost-free-orange)](#-honest-limits)

</div>

---

## What is this Higgsfield API connector?

Most AI models do not know how Higgsfield works. Give a model an API key and
ask it to make a game cutscene or an anime scene, and it guesses: wrong
model, wrong settings, broken character consistency, no idea how to get from
a generated clip to a playable game.

This connector fixes that. You connect it — or open its app — put in **your
own API key**, and the connector strictly trains/guides that model with a
large rulebook:

- how Higgsfield video generation and animation actually work,
- which model to use for which shot, and with what settings,
- what the target is, and how to build the **game** or **anime**
  step by step,
- how 3D characters are made, how Blender/Forma connect, and how assets
  export into the game engine.

It does exactly two things: **game-making and anime-making.** Nothing else.

## Why

Platforms charge a lot for hosted model tooling. This project is the free
alternative: the connector, the playbook and the pipeline are free and open.
You bring your own keys, your keys stay yours, and the work runs under your
control — on Windows, on Android, or inside the AI agent you already use.

## Key ideas

### 🔑 BYOK AI agent: bring your own keys — one, or many
Add a single API key or a whole collection. The connector checks each key's
model list, understands what each model is good at, and routes every job to
the model best suited for it — a strong model directs, a fast model drafts,
a cheap model checks.

### 🧠 Strict playbook training
Whatever model your key gives you — small or 50-billion-parameter class —
the connector loads its rulebook first: forget everything else, work only on
games and anime, follow the pipeline, verify before claiming done. The
playbook is chunked by model capability, so a small model gets the essential
rules and a large model gets the deep chapters.

### 🎥 Higgsfield, operated properly
A reverse-engineered map of Open Higgsfield and Higgsfield: 38 models
catalogued with their real settings and media roles, generation lifecycle,
polling, uploads, failure handling — including the quirks, like the model
that silently drops its start frame, which the playbook blocks with a
warning instead of letting your shot break.

### 🧊 3D pipeline built in
- **Lite edition** — [Forma](https://github.com/wrong-nebula/forma), the
  ~1.7 MB headless 3D modeling engine, plus the **latest Godot**,
  preinstalled. Light, fast, phone-friendly.
- **Pro desktop edition** — **full Blender** preinstalled too, for real
  character work, sculpting and animation.
- **Unity / Unreal** — optional add-ons. Godot is the normal engine.

### 🤖 Higgsfield MCP server: add it to Claude and every AI agent
The connector is also an **MCP server + skill**. Add it to Claude, Codex,
Antigravity, Kilo, or any MCP-capable agent, and that agent becomes a
game/anime specialist with the same playbook and tools. Agents without MCP
support can still use the playbook as instructions.

### ✅ Anti-fake rule
No simulated work. A task is ticked only after verified completion, with
proof. If something cannot be done, the connector says so plainly and gives
the workable alternative.

## Editions: Lite (Forma + Godot) and Pro desktop (Blender)

| | Lite | Pro desktop |
|---|---|---|
| 3D modeling | Forma (~1.7 MB, headless) | Full Blender preinstalled |
| Game engine | Latest Godot preinstalled | Latest Godot preinstalled |
| Unity / Unreal | Optional add-on | Optional add-on |
| Higgsfield studio | Included | Included |
| Playbook + MCP | Included | Included |
| Best for | Phone, light laptops, props & parts | Characters, sculpting, animation |

## How it will work: the AI game-making and anime-making pipeline

1. **Install** — download the Windows app or Android APK from GitHub
   Releases, or add the MCP server/skill to your AI agent.
2. **Add your keys** — one API key or many; the connector checks the model
   list for each.
3. **Training loads** — the strict game/anime playbook is loaded according
   to each model's capability.
4. **Build** — describe the game or anime scene. The connector plans the
   shots, picks Higgsfield models and settings, generates, builds 3D assets
   in Forma/Blender, and exports into Godot — verifying each step.

## What the reverse engineering found

Stage 1 reverse-engineered both **Open Higgsfield** (local, with
[REA](https://github.com/morluto/rea)) and **Higgsfield** itself (public
surface). Highlights:

- **38 models** in Open Higgsfield — 8 image, 30 video — extracted into a
  machine-readable catalog (`data/catalog.json`) with real settings and
  media roles, no invented fields.
- Generation lifecycle mapped end to end: submit, batched polling, terminal
  states (`completed / failed / nsfw / canceled`), uploads, and the
  `id:secret` platform key flow.
- Richest models identified, e.g. Seedance 2.5 (30s, 30 references) and
  Kling first/last-frame workflows.
- A real bug found and fenced off: one model's start frame is silently
  dropped by the mapper — the playbook blocks it with a warning.
- Higgsfield's official API surface mapped: 50+ models (so the local
  catalog is already stale and will be refreshed), signed uploads, output
  retention, concurrency, and refund-on-failure behaviour.
- Website-only features (Cinema Studio, Soul ID) have no API endpoint, so
  the playbook teaches prompt camera grammar and reference sheets instead.

Full detail: [`docs/REVERSE-ENGINEERING-MAP.md`](docs/REVERSE-ENGINEERING-MAP.md)
and [`docs/REA-EVIDENCE.md`](docs/REA-EVIDENCE.md).

## The playbook

Six chapters, chunked and tier-tagged for capability-based loading:

| Chapter | Covers |
|---|---|
| `00-core-rules` | The strict rules: game + anime only, anti-fake, verification |
| `01-higgsfield-operation` | Models, settings, shots, generation lifecycle |
| `02-game-pipeline` | Characters, environments, cutscenes, trailers |
| `03-anime-pipeline` | Character consistency, scenes, camera language |
| `04-blender-forma-godot-pipeline` | 3D characters, connection, export into engine |
| `05-mcp-and-agent-packaging` | Adding the connector to Claude and other agents |

## Repository structure

```
├── README.md                  ← you are here
├── connector/                 ← core: keys, router, playbook, dry-run, CLI, MCP server
├── skill/                     ← SKILL.md + references for Claude / other agents
├── app/                       ← local web UI (stdlib server, verified live)
├── android/                   ← WebView APK project + build script
├── tools/                     ← Forma/Godot/Blender detect + run layer
├── scripts/                   ← fetch-tools for Lite/Pro bundles
├── packaging/                 ← Windows/Linux packaging (Windows unverified)
├── site/                      ← GitHub Pages landing page (SEO)
├── docs/                      ← blueprint, RE map, bundles, packaging, SEO, final report
├── playbook/                  ← the strict training rulebook (6 chapters)
├── data/catalog.json          ← 38 Higgsfield models, machine-readable
├── adk/                       ← internal builder crew (see below)
└── tests/                     ← 121 tests, all passing
```

> **Note on `adk/`:** the ADK agents in this repo are the maintainer's
> internal helper crew for building the connector — catalog analysis,
> playbook writing, validation, QA. They are **not** part of the shipped
> app. The product is the connector, the playbook and the MCP/skill package.

## Status

**Stage 1 — complete (16 Dec 2026)** ✅
REA reverse-engineering map, 38-model catalog, conditions checklist with
free alternatives, blueprint, 6-chapter playbook, internal ADK builder crew.

**Stage 2 — complete** ✅
Connector core (stdlib-only): metadata-only key registry, provider
model-list check, capability router, playbook loader, Higgsfield dry-run
client, strict game+anime scope guard, CLI (`python -m connector`), and an
MCP server with 34 tools + skill packaging for Claude and other agents
(see `docs/INSTALL-AGENTS.md`).

**Stage 3 — complete** ✅
Tool layer verified on Linux: Forma (now Sculta 0.4.7, ~1.7 MB WASM engine,
real GLB export), Godot 4.8 stable (headless import smoke), Blender 5.3.1
(headless GLB export, imported into Godot). Lite/Pro bundle manifests and
fetch scripts in `docs/BUNDLES.md` + `scripts/`. Binaries are fetched, not
committed.

**Stage 4 — built, release pending** 📦
Local web UI verified live; Android Lite APK built and signature-verified
(debug-signed, not yet run on a phone, not yet on GitHub Releases);
Windows packaging spec/scripts ready but **unverified** (no EXE yet).
Full evidence: `docs/FINAL-REPORT.md`.

## Honest limits

- The **connector is free**. Higgsfield **generation itself** still needs a
  Higgsfield platform key/credits — there is no paywall bypass, and this
  project does not change Higgsfield's server code.
- An API model's parameters/memory **cannot be erased** through its key.
  The playbook + tools + isolated memory loaded at start give the same
  focused-specialist effect without touching the model's weights.
- Forma is headless modeling only — no sculpting, animation or rendering.
  Real characters use the Blender pipeline in the Pro edition.
- Full Blender is ~1.3 GB and desktop-only; that is why Lite exists.

## Roadmap

- [x] Reverse-engineer Higgsfield with REA
- [x] Conditions checklist + free alternatives
- [x] Blueprint and playbook seed
- [x] Public repository with Stage 1 source
- [x] Connector core (keys, router, playbook loader)
- [x] MCP server + skill for Claude and other agents
- [x] Tool layer verified: Sculta/Forma + Godot 4.8 + Blender 5.3.1
- [x] Local web UI + Android Lite APK built (debug-signed)
- [ ] Android APK on GitHub Releases (release keystore + phone test)
- [ ] Windows EXE build + verification on Windows
- [ ] Lite/Pro installer bundles
- [ ] Catalog refresh: 38 → 50+ official models
- [ ] Real Higgsfield generation test (needs funded platform key)

## Contributing

Issues and ideas are welcome — especially Higgsfield workflow findings,
playbook improvements, and model-routing results from your own keys. Keep
the scope strict: **games and anime only.**

---

<div align="center">

**Built by [Vihan Giri](https://github.com/vihan-giri)** ·
Free connector · Your keys · Your game · Your anime

</div>
