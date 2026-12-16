"""End-to-end MCP stdio tests for connector/mcp_server.py.

Spawns the real server as a subprocess and speaks newline-delimited
JSON-RPC 2.0 (MCP initialize / tools/list / tools/call), exactly as
Claude / Codex / Kilo / Antigravity would. No network, no keys, no
credits: Higgsfield tools must stay dry-run, out-of-scope purposes must
be refused, and secret-shaped arguments must be rejected without echo.

Run:  <venv>/bin/python -m unittest tests.test_mcp_server -v
  or: <venv>/bin/python -m unittest discover -s tests -p 'test_mcp_server.py'
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER = PROJECT_ROOT / "connector" / "mcp_server.py"

BLUEPRINT_TOOLS = {
    # Higgsfield operation (9)
    "hf_catalog_list", "hf_model_info", "hf_estimate", "hf_upload",
    "hf_generate", "hf_status", "hf_poll", "hf_cancel", "hf_download",
    # Trainer / playbook (4)
    "playbook_load", "playbook_rules", "project_memory_get",
    "project_memory_set",
    # Model routing (3)
    "keys_list", "models_check", "route_task",
    # Forma / Godot / Blender pipeline (6)
    "forma_op", "godot_project", "godot_import", "godot_run_check",
    "blender_op", "pipeline_export",
    # Anti-fake (2)
    "todo_set", "todo_verify",
}
HELPER_TOOLS = {
    "scope_check", "playbook_search", "game_plan", "anime_plan",
    "character_brief", "shot_list", "tools_detect", "export_checklist",
    "conditions_checklist", "doctor",
}


class McpClient:
    """Minimal newline-delimited JSON-RPC client for the stdio server."""

    def __init__(self, state_dir: str):
        env = dict(os.environ)
        env["HFC_STATE_DIR"] = state_dir
        env.pop("HIGGSFIELD_API_KEY", None)
        self.proc = subprocess.Popen(
            [sys.executable, str(SERVER)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, env=env,
        )
        self._id = 0

    def send(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        msg = {"jsonrpc": "2.0", "id": self._id, "method": method,
               "params": params or {}}
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise AssertionError(
                f"server closed stdout; stderr: {self.proc.stderr.read()}")
        return json.loads(line)

    def notify(self, method: str) -> None:
        self.proc.stdin.write(json.dumps(
            {"jsonrpc": "2.0", "method": method}) + "\n")
        self.proc.stdin.flush()

    def call(self, name: str, arguments: dict | None = None) -> dict:
        resp = self.send("tools/call",
                         {"name": name, "arguments": arguments or {}})
        self.assert_result = resp
        return resp["result"]

    def structured(self, name: str, arguments: dict | None = None) -> dict:
        result = self.call(name, arguments)
        assert result["isError"] is False, result
        return result["structuredContent"]

    def close(self):
        if self.proc.poll() is None:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)


class TestMcpServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.client = McpClient(cls.tmp.name)
        cls.init = cls.client.send("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "unittest", "version": "0"},
        })
        cls.client.notify("notifications/initialized")

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.tmp.cleanup()

    # -- protocol ---------------------------------------------------------
    def test_initialize(self):
        result = self.init["result"]
        self.assertEqual(result["protocolVersion"], "2024-11-05")
        self.assertEqual(result["serverInfo"]["name"],
                         "higgsfield-game-anime-connector")
        self.assertIn("tools", result["capabilities"])

    def test_ping(self):
        self.assertEqual(self.client.send("ping")["result"], {})

    def test_tools_list_has_all_blueprint_tools(self):
        tools = self.client.send("tools/list")["result"]["tools"]
        names = {t["name"] for t in tools}
        self.assertTrue(BLUEPRINT_TOOLS <= names,
                        f"missing blueprint tools: {BLUEPRINT_TOOLS - names}")
        self.assertTrue(HELPER_TOOLS <= names,
                        f"missing helper tools: {HELPER_TOOLS - names}")
        self.assertEqual(len(names), 34)
        for tool in tools:
            self.assertIn("description", tool)
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_unknown_method_is_jsonrpc_error(self):
        resp = self.client.send("no/such/method")
        self.assertEqual(resp["error"]["code"], -32601)

    def test_unknown_tool_is_tool_error(self):
        result = self.client.call("no_such_tool")
        self.assertTrue(result["isError"])

    # -- valid calls ------------------------------------------------------
    def test_catalog_list(self):
        out = self.client.structured("hf_catalog_list", {})
        self.assertEqual(out["count"], 38)
        images = self.client.structured("hf_catalog_list", {"kind": "image"})
        self.assertEqual(images["count"], 8)

    def test_model_info(self):
        out = self.client.structured("hf_model_info", {"model_id": "soul-2"})
        self.assertTrue(out["found"])
        self.assertEqual(out["model"]["kind"], "image")
        missing = self.client.structured("hf_model_info",
                                         {"model_id": "invented-model-9000"})
        self.assertFalse(missing["found"])

    def test_hf_generate_is_dry_run_only(self):
        out = self.client.structured("hf_generate", {
            "model_id": "soul-2", "purpose": "anime",
            "prompt": "anime heroine reference sheet, front view",
            "settings": {"aspectRatio": "16:9", "resolution": "720p"},
        })
        self.assertTrue(out["ok"])
        self.assertTrue(out["dry_run"])
        self.assertFalse(out["submitted"])

    def test_hf_generate_blocks_ltx_start_frame(self):
        out = self.client.structured("hf_generate", {
            "model_id": "ltx-2.5-fast", "purpose": "game",
            "prompt": "game cutscene dolly shot",
            "media": {"start": ["https://example.invalid/frame.png"]},
        })
        self.assertFalse(out["ok"])
        self.assertFalse(out["submitted"])
        self.assertTrue(any("LTX" in e for e in out["errors"]))

    def test_hf_estimate_calls_nothing(self):
        out = self.client.structured("hf_estimate", {
            "model_id": "kling-3-std", "purpose": "anime",
            "prompt": "anime transformation shot, slow push-in",
        })
        self.assertTrue(out["dry_run"])
        self.assertFalse(out.get("called_paid_api", False))

    def test_playbook_rules_and_load(self):
        rules = self.client.structured("playbook_rules", {})
        self.assertIn("game", rules["text"].lower())
        loaded = self.client.structured(
            "playbook_load", {"tier": "M", "task": "anime"})
        self.assertIn("core", loaded["included_chunks"])
        self.assertTrue(loaded["text"])

    def test_route_task_sample_models(self):
        out = self.client.structured("route_task", {"purpose": "game"})
        self.assertTrue(out["used_sample_models"])
        self.assertIn("coder", out["routes"])

    def test_keys_list_metadata_only(self):
        out = self.client.structured("keys_list", {})
        self.assertIn("keys", out)
        blob = json.dumps(out).lower()
        self.assertNotIn("api_key", blob)

    def test_models_check_dry_run(self):
        out = self.client.structured("models_check", {"provider": "example"})
        self.assertFalse(out["called_network"])
        self.assertFalse(out["checked"])

    def test_plans_and_helpers(self):
        game = self.client.structured("game_plan", {"title": "Test Game"})
        self.assertEqual(game["purpose"], "game")
        self.assertTrue(game["steps"])
        anime = self.client.structured("anime_plan", {"title": "Test Anime"})
        self.assertEqual(anime["purpose"], "anime")
        brief = self.client.structured(
            "character_brief", {"name": "Kael", "purpose": "anime"})
        self.assertIn("identity_block_template", brief)
        shots = self.client.structured(
            "shot_list", {"purpose": "anime", "count": 2})
        self.assertEqual(len(shots["shots"]), 2)
        cond = self.client.structured("conditions_checklist", {})
        self.assertEqual(cond["count"], 13)

    def test_doctor(self):
        out = self.client.structured("doctor", {})
        self.assertEqual(out["catalog"]["models"], 38)
        self.assertEqual(out["tools_registered"], 34)
        self.assertIn("dry-run", out["higgsfield"])

    def test_todo_anti_fake(self):
        self.client.structured("todo_set", {
            "tasks": ["design lock", "character sheet"], "purpose": "game"})
        # No proof -> refused, not ticked.
        refused = self.client.call("todo_verify", {"index": 0})
        self.assertTrue(refused["isError"])
        # Nonexistent proof file -> refused.
        refused2 = self.client.call(
            "todo_verify", {"index": 0, "proof_path": "/no/such/file.png"})
        self.assertTrue(refused2["isError"])
        # Real proof file -> ticked with path + size.
        proof = Path(self.tmp.name) / "proof.txt"
        proof.write_text("verified artifact", encoding="utf-8")
        out = self.client.structured(
            "todo_verify", {"index": 0, "proof_path": str(proof)})
        self.assertTrue(out["ticked"]["done"])
        self.assertIn("bytes", out["ticked"]["proof"])

    def test_project_memory_roundtrip(self):
        self.client.structured("project_memory_set", {
            "project": "test-anime", "key_name": "hero",
            "value": {"hair": "black"}, "purpose": "anime"})
        out = self.client.structured(
            "project_memory_get", {"project": "test-anime"})
        self.assertEqual(out["memory"]["hero"]["hair"], "black")

    # -- scope + secret rejection -----------------------------------------
    def test_out_of_scope_purpose_refused(self):
        result = self.client.call("game_plan", {"purpose": "marketing"})
        self.assertTrue(result["isError"])
        self.assertIn("only does game + anime",
                      result["structuredContent"]["error"])

    def test_scope_check_out_of_scope_text(self):
        out = self.client.structured(
            "scope_check", {"text": "write my tax essay for homework"})
        self.assertFalse(out["in_scope"])
        ok = self.client.structured(
            "scope_check", {"text": "anime episode shot list for my hero"})
        self.assertTrue(ok["in_scope"])

    def test_secret_field_rejected_and_not_echoed(self):
        # Obviously fake fixture value; rejection is by field name.
        fake = "FAKE-TEST-VALUE-NOT-A-REAL-KEY"
        result = self.client.call("keys_list", {"api_key": fake})
        self.assertTrue(result["isError"])
        self.assertNotIn(fake, json.dumps(result))

    def test_secret_field_nested_rejected(self):
        fake = "FAKE-TEST-VALUE-NOT-A-REAL-KEY"
        result = self.client.call("route_task", {
            "purpose": "game",
            "models": [{"provider": "x", "model_id": "y", "secret": fake}],
        })
        self.assertTrue(result["isError"])
        self.assertNotIn(fake, json.dumps(result))


if __name__ == "__main__":
    unittest.main()
