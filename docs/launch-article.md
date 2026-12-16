---
title: "I reverse-engineered Higgsfield and built a free MCP connector that turns any API model into a game + anime specialist"
published: false
description: "BYOK, strict playbook training, 38-model catalog, 34 MCP tools for Claude and other agents, Forma/Godot/Blender pipeline. Honest limits included."
tags: ai, gamedev, anime, mcp, opensource
canonical_url: https://github.com/vihan-giri/higgsfield-game-anime-connector
---

<!-- Draft ready to publish on dev.to / Hashnode. Before publishing:
     set canonical_url to the GitHub Pages site once it is live,
     add a screenshot/GIF of the dry-run UI, and keep every honest limit. -->

# I reverse-engineered Higgsfield and built a free MCP connector for game + anime making

Most AI models don't know how Higgsfield works. Hand a model an API key and
ask for a game cutscene or an anime scene, and it guesses: wrong model,
wrong settings, broken character consistency, and no idea how a generated
clip becomes a playable game.

So I built a connector that teaches it — strictly.

**Repo:** https://github.com/vihan-giri/higgsfield-game-anime-connector

## What it does

- **Bring your own keys.** One API key or many. The connector checks each
  key's model list and routes every job to the model best suited for it.
  Key secrets never enter the repo or the registry — metadata only, values
  stay in env vars / OS secure storage.
- **Strict playbook training.** Whatever model your key gives you, the
  connector loads a 6-chapter rulebook first: game + anime only, Higgsfield
  operation, shot planning, 3D pipeline, verification before claiming done.
  Chunks load by model capability.
- **MCP server, 34 tools.** Add it to Claude, Codex, Kilo, Antigravity or
  any MCP agent. Stdlib-only Python over stdio — nothing to install.
- **3D pipeline.** Lite: Forma/Sculta (~1.7 MB headless modeling) + Godot.
  Pro desktop: full Blender. Verified: Sculta GLB export, Godot 4.8
  headless import, Blender 5.3.1 headless export imported into Godot.
- **Anti-fake rule.** A task ticks only with proof. Dry-run is labelled
  dry-run. Nothing simulated.

## What the reverse engineering found

Using REA on Open Higgsfield plus Higgsfield's public surface:

- 38 models catalogued with real settings/media roles (8 image, 30 video)
  into a machine-readable `catalog.json`.
- The full generation lifecycle: submit, batched polling, terminal states,
  uploads, the `id:secret` platform-key flow.
- A real bug fenced off: one model silently drops its start frame in the
  mapper — the connector blocks it with a warning instead of breaking shots.
- Higgsfield's official API has 50+ models, so the local catalog is already
  stale — refresh is on the roadmap, stated plainly.

## Honest limits (read before starring)

- The **connector is free**. Higgsfield **generation** still needs your own
  funded platform key/credits. No paywall bypass exists here.
- An API model's parameters **cannot be erased** via its key. Playbook +
  tools + isolated memory give the focused-specialist effect instead.
- Android Lite APK is built and signature-verified but debug-signed and not
  yet phone-tested/released. Windows EXE is not built yet.
- 121 tests pass, all dry-run/mock — no generation was faked for this post.

## Try it

```bash
git clone https://github.com/vihan-giri/higgsfield-game-anime-connector
cd higgsfield-game-anime-connector
python3 -m connector doctor
python3 -m connector higgsfield dry-run --model soul-2 --purpose anime
```

Add the MCP server to your agent with the snippets in
`docs/INSTALL-AGENTS.md`, then ask it to plan a game cutscene or an anime
scene — and watch it follow the playbook instead of guessing.

Issues and workflow findings welcome. Scope stays strict: **games and
anime only.**
