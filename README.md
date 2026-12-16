# Higgsfield Game + Anime Connector

Free connector for **game-making and anime-making only**.

Bring your own API keys — one or many. The connector checks each key's model
list, routes each model to the job it is best at, and strictly guides it with
a large playbook: how Higgsfield video generation and animation work, what
the target is, and how to build the game/anime step by step, including 3D
characters, Blender/Forma connection and export into Godot (Unity/Unreal
optional).

## Editions (planned)
- **Lite** — Forma (~1.7 MB headless 3D modeling) + latest Godot preinstalled.
- **Pro desktop** — full Blender preinstalled too.

The connector is also designed as an **MCP server + skill**, so it can be
added to Claude and other MCP-capable AI agents, alongside the standalone
Windows/Android app.

## Status
Stage 1 complete (2026-12-16): REA reverse-engineering map of Open Higgsfield
and Higgsfield, 38-model catalog, conditions checklist with free
alternatives, blueprint, 6-chapter playbook. Connector core and MCP server
are Stage 2.

Honest limits: the connector is free, but Higgsfield generation itself needs
a Higgsfield platform key/credits — there is no paywall bypass. An API
model's parameters cannot be erased via its key; the playbook + tools +
isolated memory give the focused-training effect.

See `docs/BLUEPRINT.md`, `docs/REVERSE-ENGINEERING-MAP.md`,
`docs/CONDITIONS-CHECKLIST.md` and `playbook/`.
