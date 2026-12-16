"""Stage 2 connector core tests.

No real keys, no network, no money: every secret-shaped fixture is the
obviously fake string "fake-test-value" (or "fake-id:fake-test-value"
for the Higgsfield id:secret shape), and every HTTP call goes through
FakeTransport.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from connector import cli
from connector.higgsfield import HiggsfieldClient
from connector.keys import (
    KeyRecord,
    KeyRegistry,
    looks_like_secret,
    resolve_secret,
)
from connector.playbook import chunk_index, load_playbook
from connector.providers import (
    FakeTransport,
    TransportResponse,
    check_record_models,
    get_adapter,
    mock_transport,
)
from connector.router import (
    ModelProfile,
    classify_tier,
    models_from_registry,
    route_models,
    route_task,
    sample_models,
)
from connector.scope import OutOfScopeError, assert_in_scope, check_scope

FAKE = "fake-test-value"
FAKE_PLATFORM = "fake-id:fake-test-value"


def record(**kw) -> KeyRecord:
    base = {"provider": "openai", "label": "my key", "env_var": "MY_TEST_KEY"}
    base.update(kw)
    return KeyRecord(**base)


class ScopeGuardTests(unittest.TestCase):
    def test_game_and_anime_purposes_pass(self):
        self.assertTrue(check_scope(purpose="game")["ok"])
        self.assertTrue(check_scope(purpose="Anime")["ok"])
        self.assertEqual(assert_in_scope(purpose="game"), "game")

    def test_out_of_scope_purpose_rejected_clearly(self):
        result = check_scope(purpose="marketing")
        self.assertFalse(result["ok"])
        self.assertIn("only does game + anime", result["message"])
        with self.assertRaises(OutOfScopeError):
            assert_in_scope(purpose="marketing")

    def test_ambiguous_request_refused_not_assumed(self):
        self.assertFalse(check_scope(text="write something for me")["ok"])

    def test_clear_markers(self):
        self.assertTrue(check_scope(text="anime episode shot list")["ok"])
        self.assertFalse(check_scope(text="write my homework essay")["ok"])


class KeyRegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "keys.json"
        self.registry = KeyRegistry(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_list_roundtrip_metadata_only(self):
        self.registry.add(record(capabilities=["code"], cost_tier="free"))
        loaded = self.registry.list()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].provider, "openai")
        raw = self.path.read_text(encoding="utf-8")
        self.assertIn("MY_TEST_KEY", raw)          # env var NAME is stored
        self.assertNotIn(FAKE, raw)                # no value anywhere
        public = loaded[0].public_dict(environ={"MY_TEST_KEY": FAKE})
        self.assertTrue(public["secret_present"])  # boolean only
        self.assertNotIn(FAKE, json.dumps(public))

    def test_secret_fields_rejected_everywhere(self):
        for bad in ({"api_key": FAKE}, {"secret": FAKE}, {"token": FAKE},
                    {"nested": {"password": FAKE}}):
            with self.assertRaises(ValueError):
                KeyRecord.from_dict({"provider": "openai", "label": "x",
                                     "env_var": "MY_TEST_KEY", **bad})
        with self.assertRaises(ValueError):
            self.registry.add({"provider": "openai", "label": "x",
                               "env_var": "MY_TEST_KEY", "key": FAKE})

    def test_pasted_secret_value_as_label_rejected(self):
        # Credential-prefix shape, assembled so this test file itself
        # carries no real-key pattern.
        pasted = "".join(("s", "k", "-")) + "fakefakefakefake"
        self.assertTrue(looks_like_secret(pasted))
        with self.assertRaises(ValueError):
            record(label=pasted).validate()
        self.assertFalse(looks_like_secret("my free key 1"))
        self.assertFalse(looks_like_secret(FAKE))

    def test_env_var_must_be_a_name_not_a_value(self):
        with self.assertRaises(ValueError):
            record(env_var="not a name!").validate()
        with self.assertRaises(ValueError):
            record(env_var="", secure_ref="").validate()
        ok = record(env_var="", secure_ref="keyring:connector/my-key").validate()
        self.assertEqual(ok.secure_ref, "keyring:connector/my-key")
        with self.assertRaises(ValueError):
            record(env_var="", secure_ref="somewhere:whatever").validate()

    def test_duplicate_label_and_remove(self):
        self.registry.add(record())
        with self.assertRaises(ValueError):
            self.registry.add(record())
        self.assertTrue(self.registry.remove("openai", "my key"))
        self.assertFalse(self.registry.remove("openai", "my key"))
        self.assertEqual(self.registry.list(), [])

    def test_many_keys_one_registry(self):
        self.registry.add(record())
        self.registry.add(record(provider="gemini", label="gem",
                                 env_var="MY_GEMINI_KEY", cost_tier="free"))
        self.registry.add(record(provider="higgsfield", label="hf",
                                 env_var="HIGGSFIELD_API_KEY",
                                 purpose="higgsfield"))
        self.assertEqual(len(self.registry.list()), 3)

    def test_update_check_stores_snapshot(self):
        self.registry.add(record())
        check = {"status": "ok", "checked_at": "2026-12-16T00:00:00+00:00",
                 "http_status": 200, "model_count": 1, "message": "1 model",
                 "mock": True, "models": [{"id": "mock-1"}]}
        updated = self.registry.update_check("openai", "my key", check)
        self.assertEqual(updated.models_cache, [{"id": "mock-1"}])
        self.assertEqual(updated.last_check["status"], "ok")
        with self.assertRaises(ValueError):
            self.registry.update_check(
                "openai", "my key", {"models": [{"api_key": FAKE}]})

    def test_resolve_secret_from_env_only(self):
        rec = record()
        self.assertEqual(resolve_secret(rec, environ={"MY_TEST_KEY": FAKE}), FAKE)
        with self.assertRaises(ValueError):
            resolve_secret(rec, environ={})
        secure = record(env_var="", secure_ref="keyring:connector/my-key")
        with self.assertRaises(ValueError):  # no OS resolver in stdlib core
            resolve_secret(secure, environ={})
        self.assertEqual(
            resolve_secret(secure, secure_resolver=lambda ref: FAKE), FAKE)

    def test_base_url_must_be_https_without_credentials(self):
        with self.assertRaises(ValueError):
            record(base_url="http://example.invalid/v1").validate()
        with self.assertRaises(ValueError):
            record(base_url="https://" + "user" + ":" + "pass@"
                   "example.invalid/v1").validate()
        record(base_url="https://example.invalid/v1").validate()


class ProviderCheckTests(unittest.TestCase):
    def test_openai_compatible_check_with_fake_transport(self):
        transport = FakeTransport({"data": [
            {"id": "model-a", "context_length": 65536, "owned_by": "x"},
            {"id": "model-b"},
            {"no_id": True},
        ]})
        result = check_record_models(record(), secret=FAKE, transport=transport)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["model_count"], 2)
        self.assertEqual(result["models"][0]["context_tokens"], 65536)
        request = transport.requests[0]
        self.assertEqual(request["method"], "GET")
        self.assertEqual(request["url"], "https://api.openai.com/v1/models")
        self.assertTrue(request["headers"]["Authorization"].endswith(FAKE))
        self.assertNotIn(FAKE, json.dumps(result))  # never in the result

    def test_nvidia_is_openai_compatible_with_own_base(self):
        transport = FakeTransport({"data": [{"id": "mock-nv"}]})
        rec = record(provider="nvidia", label="nv", env_var="MY_NV_KEY")
        result = check_record_models(rec, secret=FAKE, transport=transport)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(transport.requests[0]["url"],
                         "https://integrate.api.nvidia.com/v1/models")

    def test_gemini_check_header_auth_not_url(self):
        transport = FakeTransport({"models": [
            {"name": "models/mock-flash", "displayName": "Mock Flash",
             "inputTokenLimit": 1048576,
             "supportedGenerationMethods": ["generateContent"]},
        ]})
        rec = record(provider="gemini", label="gem", env_var="MY_GEMINI_KEY")
        result = check_record_models(rec, secret=FAKE, transport=transport)
        self.assertEqual(result["models"][0]["id"], "mock-flash")
        self.assertEqual(result["models"][0]["context_tokens"], 1048576)
        request = transport.requests[0]
        self.assertEqual(request["headers"]["x-goog-api-key"], FAKE)
        self.assertNotIn(FAKE, request["url"])  # key never in URL/logs

    def test_generic_provider_needs_base_url(self):
        rec = record(provider="generic", label="g", env_var="MY_G_KEY")
        result = check_record_models(rec, secret=FAKE,
                                     transport=FakeTransport({"data": []}))
        self.assertEqual(result["status"], "error")
        self.assertIn("base_url", result["message"])
        rec.base_url = "https://example.invalid/v1"
        result = check_record_models(
            rec, secret=FAKE,
            transport=FakeTransport({"data": [{"id": "m1"}]}))
        self.assertEqual(result["status"], "ok")

    def test_unknown_provider_slug_with_base_url(self):
        adapter = get_adapter("some-provider", "https://example.invalid/v1")
        result = adapter.check_models(
            secret=FAKE, transport=FakeTransport({"data": [{"id": "m"}]}))
        self.assertEqual(result["status"], "ok")
        with self.assertRaises(ValueError):
            get_adapter("some-provider")

    def test_http_error_plain_and_redacted(self):
        transport = FakeTransport(TransportResponse(
            401, None, f"bad key {FAKE} rejected"))
        result = check_record_models(record(), secret=FAKE, transport=transport)
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["http_status"], 401)
        self.assertIn("401", result["message"])
        self.assertNotIn(FAKE, result["message"])

    def test_transport_exception_reported_not_raised(self):
        def boom(*a, **k):
            raise OSError("network down")
        result = check_record_models(record(), secret=FAKE, transport=boom)
        self.assertEqual(result["status"], "error")
        self.assertIn("network down", result["message"])

    def test_missing_secret_no_request(self):
        transport = FakeTransport({"data": []})
        result = check_record_models(record(), secret="", transport=transport)
        self.assertEqual(result["status"], "error")
        self.assertEqual(transport.requests, [])

    def test_higgsfield_check_is_format_only_unverified(self):
        rec = record(provider="higgsfield", label="hf",
                     env_var="HIGGSFIELD_API_KEY", purpose="higgsfield")
        transport = FakeTransport({"data": []})
        result = check_record_models(rec, secret=FAKE_PLATFORM,
                                     transport=transport)
        self.assertEqual(result["status"], "unverified")
        self.assertIn("saved != key verified", result["message"])
        self.assertEqual(transport.requests, [])  # no probe, no spend
        bad = check_record_models(rec, secret=FAKE,  # no id:secret shape
                                  transport=transport)
        self.assertEqual(bad["status"], "error")

    def test_mock_transport_labelled(self):
        result = check_record_models(record(), secret=FAKE,
                                     transport=mock_transport("openai"))
        self.assertTrue(result["mock"])
        self.assertGreater(result["model_count"], 0)


class RouterTests(unittest.TestCase):
    def test_sample_routing_cheapest_eligible(self):
        routes = route_models(sample_models())
        self.assertEqual(routes["coder"]["model_id"], "sample-coder-free")
        self.assertEqual(routes["coder"]["cost_tier"], "free")
        self.assertEqual(routes["director"]["model_id"],
                         "sample-director-standard")  # not premium
        self.assertEqual(routes["character"]["model_id"], "sample-vision-cheap")
        for assignment in routes.values():
            self.assertEqual(assignment["status"], "assigned")

    def test_no_eligible_model_is_plain(self):
        routes = route_models(sample_models()[:1])  # tiny free model only
        self.assertEqual(routes["director"]["status"], "no_eligible_model")
        self.assertIn("No eligible model", routes["director"]["message"])
        self.assertIn("downgrade", routes["director"]["message"])
        self.assertTrue(routes["director"]["missing_by_model"])

    def test_unknown_role_and_secret_fields(self):
        self.assertEqual(route_task(sample_models(), "chef")["status"],
                         "unknown_role")
        with self.assertRaises(ValueError):
            ModelProfile.from_dict({"provider": "x", "model_id": "y",
                                    "api_key": FAKE})

    def test_tier_classification(self):
        small = ModelProfile("p", "m", context_tokens=8192, tools=True)
        no_tools = ModelProfile("p", "m", context_tokens=500000, tools=False)
        medium = ModelProfile("p", "m", context_tokens=65536, tools=True)
        large = ModelProfile("p", "m", context_tokens=262144, tools=True,
                             vision=True)
        self.assertEqual(classify_tier(small), "S")
        self.assertEqual(classify_tier(no_tools), "S")
        self.assertEqual(classify_tier(medium), "M")
        self.assertEqual(classify_tier(large), "L")

    def test_models_from_registry_skips_non_llm(self):
        llm = record(capabilities=["code", "reasoning"], cost_tier="free")
        llm.models_cache = [{"id": "cached-1", "context_tokens": 65536,
                             "tools": True}]
        hf = record(provider="higgsfield", label="hf", purpose="higgsfield")
        hf.models_cache = [{"id": "not-a-brain"}]
        models = models_from_registry([llm, hf])
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0]["capabilities"], ["code", "reasoning"])
        route = route_task(models, "coder")
        self.assertEqual(route["status"], "assigned")
        self.assertEqual(route["model_id"], "cached-1")


class PlaybookTests(unittest.TestCase):
    def test_chunk_index_covers_all_chapters(self):
        chunks = chunk_index()
        self.assertEqual({c["chapter"] for c in chunks},
                         {"00", "01", "02", "03", "04", "05"})
        self.assertIn("core", [c["id"] for c in chunks])

    def test_tier_s_game_gets_core_and_overviews_only(self):
        result = load_playbook(tier="S", task="game")
        self.assertIn("core", result["included_chunks"])
        self.assertIn("game-overview", result["included_chunks"])
        self.assertNotIn("game-assets", result["included_chunks"])
        excluded = {c["id"]: c["reason"] for c in result["excluded_chunks"]}
        self.assertIn("tier S", excluded["game-assets"])
        self.assertIn("game + anime", result["text"])

    def test_tier_l_full_loads_everything(self):
        result = load_playbook(tier="L", task="full")
        self.assertEqual(result["excluded_chunks"], [])
        self.assertEqual(len(result["included_chunks"]), len(chunk_index()))

    def test_budget_excludes_with_reason_but_keeps_core(self):
        result = load_playbook(tier="L", task="game",
                               context_budget_tokens=500)
        self.assertIn("core", result["included_chunks"])
        self.assertTrue(result["over_budget"])  # core (~900) kept over a 500 budget
        reasons = " ".join(c["reason"] for c in result["excluded_chunks"])
        self.assertIn("budget", reasons)

    def test_invalid_tier_and_task_rejected(self):
        with self.assertRaises(ValueError):
            load_playbook(tier="XL", task="game")
        with self.assertRaises(ValueError):
            load_playbook(tier="S", task="marketing")

    def test_no_parameter_erasure_claim(self):
        result = load_playbook(tier="M", task="anime")
        self.assertIn("cannot be erased", result["note"])


class HiggsfieldDryRunTests(unittest.TestCase):
    def setUp(self):
        self.transport = FakeTransport(TransportResponse(
            200, {"request_id": "req-fake-1"}, ""))
        self.client = HiggsfieldClient(transport=self.transport, environ={})

    def test_catalog_counts(self):
        result = self.client.catalog_list()
        self.assertEqual(result["count"], 38)
        self.assertEqual(self.client.catalog_list(kind="image")["count"], 8)
        self.assertEqual(self.client.catalog_list(kind="video")["count"], 30)

    def test_valid_game_and_anime_dry_runs_send_nothing(self):
        game = self.client.dry_run(
            model="seedance-2.5", prompt="game trailer shot, neon harbour",
            purpose="game")
        self.assertTrue(game["ok"], game["errors"])
        self.assertFalse(game["submitted"])
        self.assertFalse(game["called_paid_api"])
        self.assertEqual(game["estimate"]["status"], "placeholder_not_called")
        anime = self.client.dry_run(
            model="soul-2", prompt="anime hero concept sheet", purpose="anime",
            settings={"aspectRatio": "16:9", "batchSize": "4"})
        self.assertTrue(anime["ok"], anime["errors"])
        self.assertEqual(self.transport.requests, [])  # dry-run: no calls

    def test_purpose_required_and_scope_locked(self):
        missing = self.client.dry_run(model="soul-2", prompt="hero")
        self.assertFalse(missing["ok"])
        self.assertTrue(any("purpose is required" in e
                            for e in missing["errors"]))
        out = self.client.dry_run(model="soul-2", prompt="product ad",
                                  purpose="marketing")
        self.assertFalse(out["ok"])
        self.assertTrue(any("game + anime only" in e for e in out["errors"]))

    def test_invalid_model_setting_and_media_rejected(self):
        bad_model = self.client.dry_run(model="nope-9000", prompt="x",
                                        purpose="game")
        self.assertFalse(bad_model["ok"])
        bad_setting = self.client.dry_run(
            model="soul-2", prompt="x", purpose="anime",
            settings={"aspectRatio": "7:3"})
        self.assertFalse(bad_setting["ok"])
        unknown_setting = self.client.dry_run(
            model="soul-2", prompt="x", purpose="anime",
            settings={"turboMode": True})
        self.assertFalse(unknown_setting["ok"])
        over_cap = self.client.dry_run(
            model="flux-2", prompt="x", purpose="game",
            media={"reference": [f"https://example.invalid/{i}.png"
                                 for i in range(9)]})
        self.assertFalse(over_cap["ok"])

    def test_required_media_enforced(self):
        dop = self.client.dry_run(model="dop", prompt="move", purpose="anime")
        self.assertFalse(dop["ok"])
        self.assertTrue(any("requires at least 1 'start'" in e
                            for e in dop["errors"]))

    def test_ltx_start_frame_blocked_not_dropped(self):
        for model in ("ltx-2.5-fast", "ltx-2.5-pro"):
            result = self.client.dry_run(
                model=model, prompt="anime shot", purpose="anime",
                media={"start": ["https://example.invalid/start.png"]})
            self.assertFalse(result["ok"])
            self.assertTrue(any("LTX quirk blocked" in e
                                for e in result["errors"]))
            self.assertTrue(any("NOT silently dropped" in w
                                for w in result["warnings"]))
        text_only = self.client.dry_run(model="ltx-2.5-fast",
                                        prompt="anime shot, locked-off",
                                        purpose="anime")
        self.assertTrue(text_only["ok"], text_only["errors"])

    def test_submit_blocked_without_allow_flag(self):
        built = self.client.build_request(model="soul-2", prompt="hero",
                                          purpose="anime")
        client = HiggsfieldClient(
            transport=self.transport,
            environ={"HIGGSFIELD_API_KEY": FAKE_PLATFORM})
        result = client.submit(built)  # allow_paid defaults False
        self.assertEqual(result["status"], "blocked")
        self.assertFalse(result["called_paid_api"])
        self.assertEqual(self.transport.requests, [])

    def test_submit_blocked_without_platform_key(self):
        built = self.client.build_request(model="soul-2", prompt="hero",
                                          purpose="anime")
        result = self.client.submit(built, allow_paid=True)  # environ={}
        self.assertEqual(result["status"], "blocked")
        self.assertIn("no paywall", result["message"].lower()
                      .replace("credit/paywall", "paywall"))
        self.assertEqual(self.transport.requests, [])

    def test_submit_blocked_with_malformed_key(self):
        built = self.client.build_request(model="soul-2", prompt="hero",
                                          purpose="anime")
        client = HiggsfieldClient(transport=self.transport,
                                  environ={"HIGGSFIELD_API_KEY": "no-colon"})
        result = client.submit(built, allow_paid=True)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(self.transport.requests, [])

    def test_submit_with_both_gates_uses_fake_transport(self):
        built = self.client.build_request(model="soul-2", prompt="hero",
                                          purpose="anime")
        client = HiggsfieldClient(
            transport=self.transport,
            environ={"HIGGSFIELD_API_KEY": FAKE_PLATFORM})
        result = client.submit(built, allow_paid=True)
        self.assertEqual(result["status"], "submitted")
        self.assertEqual(result["request_id"], "req-fake-1")
        self.assertEqual(len(self.transport.requests), 1)
        request = self.transport.requests[0]
        self.assertEqual(request["method"], "POST")
        self.assertTrue(request["url"].endswith(
            "higgsfield-ai/soul/v2/standard"))
        self.assertNotIn(FAKE_PLATFORM, json.dumps(result))

    def test_submit_invalid_request_blocked(self):
        built = self.client.build_request(model="nope", prompt="x",
                                          purpose="game")
        client = HiggsfieldClient(
            transport=self.transport,
            environ={"HIGGSFIELD_API_KEY": FAKE_PLATFORM})
        result = client.submit(built, allow_paid=True)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(self.transport.requests, [])


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_help_lists_subcommands(self):
        out = io.StringIO()
        with redirect_stdout(out):
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        for name in ("doctor", "keys", "models", "route", "playbook",
                     "higgsfield", "mcp"):
            self.assertIn(name, out.getvalue())

    def test_doctor_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = self.run_cli(
                ["doctor", "--registry", str(Path(tmp) / "keys.json")])
        self.assertEqual(code, 0)
        self.assertIn("38 models", out)
        self.assertIn("game + anime only", out)

    def test_keys_models_route_flow_with_mock(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = str(Path(tmp) / "keys.json")
            code, out, _ = self.run_cli([
                "keys", "add-metadata", "--registry", registry,
                "--provider", "openai", "--label", "free one",
                "--env-var", "MY_TEST_KEY", "--cost-tier", "free",
                "--capability", "code", "--capability", "reasoning"])
            self.assertEqual(code, 0, out)
            code, out, _ = self.run_cli(
                ["keys", "list", "--registry", registry, "--json"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["count"], 1)
            code, out, _ = self.run_cli([
                "models", "check", "--registry", registry, "--mock",
                "--json"])
            self.assertEqual(code, 0, out)
            self.assertTrue(json.loads(out)["checks"][0]["mock"])
            code, out, _ = self.run_cli(
                ["route", "--registry", registry, "--role", "coder"])
            self.assertEqual(code, 0)
            self.assertIn("coder:", out)

    def test_models_check_mock_without_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = self.run_cli([
                "models", "check", "--registry", str(Path(tmp) / "k.json"),
                "--mock", "--provider", "gemini"])
        self.assertEqual(code, 0)
        self.assertIn("[mock]", out)

    def test_route_mock_and_playbook_load(self):
        code, out, _ = self.run_cli(["route", "--mock"])
        self.assertEqual(code, 0)
        self.assertIn("sample-coder-free", out)
        code, out, _ = self.run_cli(
            ["playbook", "load", "--tier", "S", "--task", "anime",
             "--budget", "3000"])
        self.assertEqual(code, 0)
        self.assertIn("core", out)
        code, out, _ = self.run_cli(
            ["playbook", "load", "--tier", "M", "--task", "game", "--text"])
        self.assertEqual(code, 0)
        self.assertIn("playbook chunk: core", out)

    def test_higgsfield_dry_run_cli_and_ltx_rejection(self):
        code, out, _ = self.run_cli([
            "higgsfield", "dry-run", "--model", "soul-2",
            "--prompt", "anime hero", "--purpose", "anime",
            "--setting", "aspectRatio=16:9"])
        self.assertEqual(code, 0, out)
        self.assertIn("Dry-run OK", out)
        code, out, _ = self.run_cli([
            "higgsfield", "dry-run", "--model", "ltx-2.5-fast",
            "--prompt", "anime shot", "--purpose", "anime",
            "--media", "start=https://example.invalid/s.png"])
        self.assertEqual(code, 2)
        self.assertIn("LTX quirk blocked", out)

    def test_scope_check_cli(self):
        code, out, _ = self.run_cli(
            ["scope", "check", "--purpose", "marketing"])
        self.assertEqual(code, 2)
        self.assertIn("only does game + anime", out)
        code, _, _ = self.run_cli(["scope", "check", "--purpose", "game"])
        self.assertEqual(code, 0)

    def test_mcp_serve_hook_not_installed_message(self):
        # Simulate worker B's module being absent, whatever is on disk.
        with mock.patch.object(cli.importlib, "import_module",
                               side_effect=ImportError("nope")):
            code, out, _ = self.run_cli(["mcp", "serve"])
        self.assertEqual(code, 2)
        self.assertIn("not installed yet", out)

    def test_mcp_serve_hook_delegates_when_present(self):
        fake_module = mock.Mock()
        fake_module.main = mock.Mock(return_value=0)
        with mock.patch.object(cli.importlib, "import_module",
                               return_value=fake_module):
            code, _, _ = self.run_cli(["mcp", "serve"])
        self.assertEqual(code, 0)
        fake_module.main.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
