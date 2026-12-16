# Install — Add the Connector to Claude and Every AI Agent

Condition 13: alongside the standalone Windows/Android app, the connector
is addable to Claude and every MCP-capable agent. One MCP server
(`connector/mcp_server.py`, stdio, Python 3 standard library only — no
packages to install) + one skill folder (`skill/`) serve every host.

Replace `/path/to/higgsfield-connector` below with the real clone path
(Windows: use forward slashes or escaped backslashes in JSON, and `py`
instead of `python3` if that is your launcher). The server holds **no
keys in its config**: BYOK keys live in OS secure storage / environment
references, are never passed as tool arguments, and are never returned
by any tool (`keys_list` is metadata only). Higgsfield tools in this
build are **dry-run validation only** — nothing is submitted and no
credits are spent; real generation needs the user's own funded platform
key in a later stage. Game + anime scope lock applies in every host.

Smoke test after connecting (a config file written is not a connection
proven): the host lists 34 tools, `playbook_rules` loads, and one
harmless call succeeds — `hf_catalog_list` (38 models) or `doctor`.

You can also run the server by hand:

```bash
python3 /path/to/higgsfield-connector/connector/mcp_server.py --doctor
python3 /path/to/higgsfield-connector/connector/mcp_server.py --list-tools
python3 /path/to/higgsfield-connector/connector/mcp_server.py   # MCP stdio
```

Optional environment: `HFC_PROJECT_ROOT` (repo path override),
`HFC_STATE_DIR` (todo/project-memory state, default
`~/.higgsfield-connector`), `FORMA_PATH` / `GODOT_PATH` / `BLENDER_PATH`
(explicit tool binaries for `tools_detect`; detection only, the server
installs nothing).

## Claude Desktop

Edit `claude_desktop_config.json`
(macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`,
Windows: `%APPDATA%\Claude\claude_desktop_config.json`), merge into
`mcpServers`, then restart Claude Desktop:

```json
{
  "mcpServers": {
    "higgsfield-game-anime-connector": {
      "command": "python3",
      "args": ["/path/to/higgsfield-connector/connector/mcp_server.py"]
    }
  }
}
```

Skill: copy or symlink the `skill/` folder as
`higgsfield-game-anime-connector/` into your Claude skills directory
(Claude Code: `~/.claude/skills/higgsfield-game-anime-connector/`, so
`SKILL.md` sits at
`~/.claude/skills/higgsfield-game-anime-connector/SKILL.md`), or upload
the folder where your Claude plan accepts skills. Claude Code can also
take the same MCP entry via its MCP settings / `.mcp.json`:

```json
{
  "mcpServers": {
    "higgsfield-game-anime-connector": {
      "command": "python3",
      "args": ["/path/to/higgsfield-connector/connector/mcp_server.py"]
    }
  }
}
```

## Codex

Add to `~/.codex/config.toml` (project-local `.codex/config.toml` also
works where supported), then restart Codex:

```toml
[mcp_servers.higgsfield-game-anime-connector]
command = "python3"
args = ["/path/to/higgsfield-connector/connector/mcp_server.py"]
```

Skill/instructions: copy `skill/` to
`~/.codex/skills/higgsfield-game-anime-connector/` (`SKILL.md` inside),
or point your `AGENTS.md` at `skill/SKILL.md` + `playbook/00-core-rules.md`.

## Kilo Code (VS Code)

Kilo Code → MCP Servers → Edit MCP Settings (or edit
`mcp_settings.json` in Kilo's global storage,
`.../Code/User/globalStorage/kilocode.kilo-code/settings/mcp_settings.json`;
a workspace `.kilocode/mcp.json` with the same shape also works in
recent versions). Merge into `mcpServers`, then reload VS Code:

```json
{
  "mcpServers": {
    "higgsfield-game-anime-connector": {
      "command": "python3",
      "args": ["/path/to/higgsfield-connector/connector/mcp_server.py"],
      "disabled": false,
      "alwaysAllow": ["playbook_rules", "hf_catalog_list", "doctor"]
    }
  }
}
```

Rules: copy `skill/SKILL.md` content into your Kilo rules
(`.kilocode/rules/higgsfield-game-anime.md`) or reference the playbook
from your existing rules file.

## Antigravity

Edit `~/.gemini/config/mcp_config.json`, merge into `mcpServers`, then
restart Antigravity:

```json
{
  "mcpServers": {
    "higgsfield-game-anime-connector": {
      "command": "python3",
      "args": ["/path/to/higgsfield-connector/connector/mcp_server.py"]
    }
  }
}
```

Skill: copy `skill/` into your Antigravity skills folder as
`higgsfield-game-anime-connector/` (`SKILL.md` inside), alongside your
other `.agents/skills` entries.

## Any other MCP agent (generic stdio)

Any host that speaks MCP over stdio (newline-delimited JSON-RPC 2.0:
`initialize`, `tools/list`, `tools/call`) can run:

```bash
python3 /path/to/higgsfield-connector/connector/mcp_server.py
```

Tool surface (34): the 24 blueprint tools — `hf_catalog_list`,
`hf_model_info`, `hf_estimate`, `hf_upload`, `hf_generate`, `hf_status`,
`hf_poll`, `hf_cancel`, `hf_download`, `playbook_load`, `playbook_rules`,
`project_memory_get`, `project_memory_set`, `keys_list`, `models_check`,
`route_task`, `forma_op`, `godot_project`, `godot_import`,
`godot_run_check`, `blender_op`, `pipeline_export`, `todo_set`,
`todo_verify` — plus helpers `scope_check`, `playbook_search`,
`game_plan`, `anime_plan`, `character_brief`, `shot_list`,
`tools_detect`, `export_checklist`, `conditions_checklist`, `doctor`.
Every tool enforces the game+anime scope lock, rejects secret-shaped
arguments without echoing them, and is dry-run honest.

## Agents without MCP/tool support (honest limit)

They get the playbook as plain instructions only: give the agent
`skill/SKILL.md` + `playbook/00`–`05` as its instructions. It can plan,
write prompts/shot lists, and follow the method, but it cannot call
Higgsfield or the Forma/Godot/Blender tools through the connector — the
user runs those steps in the standalone app. State this mode clearly;
never pretend a no-MCP agent generated or verified anything.

## Verify

```bash
cd /path/to/higgsfield-connector
python3 -m unittest discover -s tests -p 'test_mcp_server.py' -v
```

The tests spawn the real server subprocess and check initialize,
tools/list (all 24 blueprint tools + 10 helpers), valid calls, dry-run
honesty, out-of-scope refusal, and secret rejection.
