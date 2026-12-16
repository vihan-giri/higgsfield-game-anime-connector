"""Tests for Muse's internal ADK builder crew (Stage 1, step 3).

These agents are Muse's own building helpers, NOT part of Vihan's app.
Run with the ADK venv (system python has no google-adk, and the venv has no
pytest, so this uses stdlib unittest; it is also pytest-compatible):

    cd ~/workspace/projects/higgsfield-connector
    ~/workspace/projects/google-adk-python/.venv/bin/python -m unittest discover -s tests -v

No live model, no network, no keys, no paid calls: the LLM is faked per the
adk-agent-builder testing reference (BaseLlm subclass).
"""

import asyncio
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk import agent as crew_module
from adk import higgsfield_operator as hf
from adk import model_router as router
from adk import trainer


class FakeLlm(BaseLlm):
    """Fake model per the ADK testing reference: one abstract method."""

    def __init__(self, responses):
        super().__init__(model="fake-builder-model")
        self._responses = list(responses)

    async def generate_content_async(self, llm_request, stream=False):
        yield LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part(text=self._responses.pop(0))],
            )
        )


class TestCrewLoads(unittest.TestCase):
    def test_agents_and_tools_load(self):
        crew = crew_module.build_crew(model=FakeLlm(responses=["ok"]))
        self.assertEqual(crew.name, "build_director")
        names = [sub.name for sub in crew.sub_agents]
        self.assertEqual(
            names,
            [
                "re_catalog_analyst",
                "playbook_writer",
                "blueprint_checklist_keeper",
                "request_validator_tester",
                "docs_qa",
            ],
        )
        # No product-facing director roles (Vihan's correction).
        self.assertNotIn("game_director", names)
        self.assertNotIn("anime_director", names)
        for sub in crew.sub_agents:
            self.assertTrue(sub.tools, f"{sub.name} has no tools")
            self.assertIn("INTERNAL builder crew", sub.instruction)
            self.assertIn("not part of his app", sub.instruction)
        self.assertIn("INTERNAL builder crew", crew.instruction)

    def test_root_agent_convention(self):
        self.assertEqual(crew_module.root_agent.name, "build_director")
        self.assertEqual(len(crew_module.root_agent.sub_agents), 5)

    def test_fake_model_run(self):
        async def run():
            crew = crew_module.build_crew(
                model=FakeLlm(responses=["builder crew ready"])
            )
            runner = InMemoryRunner(agent=crew, app_name="builder_crew_test")
            session = await runner.session_service.create_session(
                app_name="builder_crew_test", user_id="u1"
            )
            msg = types.Content(
                role="user",
                parts=[types.Part(text="status of the connector build?")],
            )
            texts = []
            async for event in runner.run_async(
                user_id="u1", session_id=session.id, new_message=msg
            ):
                if event.content and event.content.parts:
                    texts += [p.text for p in event.content.parts if p.text]
            return texts

        self.assertIn("builder crew ready", asyncio.run(run()))

    def test_conditions_tool_reads_13(self):
        result = crew_module.conditions_checklist_tool()
        self.assertEqual(result["count"], 13)


class TestModelRouter(unittest.TestCase):
    def test_sample_routing_is_sensible_and_cheapest(self):
        result = router.route_models(router.sample_models())
        self.assertEqual(result["director"]["model_id"], "sample-director-standard")
        self.assertEqual(result["coder"]["model_id"], "sample-coder-free")
        self.assertEqual(result["coder"]["cost_tier"], "free")
        self.assertEqual(result["video_prompt"]["model_id"], "sample-vision-cheap")
        self.assertEqual(result["character"]["model_id"], "sample-vision-cheap")
        self.assertEqual(result["qa"]["model_id"], "sample-coder-free")
        for assignment in result.values():
            self.assertEqual(assignment["status"], "assigned")
            self.assertIn(assignment["playbook_tier"], {"S", "M", "L"})

    def test_no_eligible_model_is_plain(self):
        tiny = [router.sample_models()[0]]  # small free model only
        result = router.route_models(tiny, roles=["director", "character"])
        for role in ("director", "character"):
            self.assertEqual(result[role]["status"], "no_eligible_model")
            self.assertIn("No eligible model", result[role]["message"])
            self.assertTrue(result[role]["missing_by_model"])

    def test_secret_fields_rejected(self):
        bad = [dict(router.sample_models()[0], api_key="should-never-be-here")]
        with self.assertRaises(ValueError):
            router.route_models(bad)

    def test_tier_classification(self):
        profiles = [router.ModelProfile.from_dict(m) for m in router.sample_models()]
        tiers = {p.model_id: router.classify_tier(p) for p in profiles}
        self.assertEqual(tiers["sample-small-free"], "S")
        self.assertEqual(tiers["sample-coder-free"], "M")
        self.assertEqual(tiers["sample-everything-premium"], "L")


class TestTrainer(unittest.TestCase):
    def test_chunk_index_covers_all_chapters(self):
        index = trainer.chunk_index()
        ids = {c["id"] for c in index}
        self.assertIn("core", ids)
        self.assertIn("hf-models", ids)
        self.assertIn("mcp-packaging", ids)
        self.assertEqual(len(index), 19)

    def test_tier_s_gets_core_and_overview_only_for_game(self):
        result = trainer.load_playbook("S", "game")
        self.assertIn("core", result["included_chunks"])
        self.assertIn("game-overview", result["included_chunks"])
        self.assertIn("game-verify", result["included_chunks"])
        self.assertNotIn("game-assets", result["included_chunks"])
        self.assertNotIn("hf-models", result["included_chunks"])
        excluded = {e["id"]: e["reason"] for e in result["excluded_chunks"]}
        self.assertIn("catalog slice", excluded["hf-models"])
        self.assertIn("game + anime", result["text"].lower().replace("**", ""))

    def test_tier_l_full_loads_everything(self):
        result = trainer.load_playbook("L", "full")
        self.assertEqual(len(result["included_chunks"]), 19)
        self.assertEqual(result["excluded_chunks"], [])

    def test_context_budget_excludes_with_reason_but_keeps_core(self):
        result = trainer.load_playbook("M", "anime", context_budget_tokens=1500)
        self.assertIn("core", result["included_chunks"])
        self.assertLessEqual(result["est_tokens_total"], 1500)
        self.assertTrue(
            any("budget" in e["reason"] for e in result["excluded_chunks"])
        )

    def test_invalid_tier_and_task_rejected(self):
        with self.assertRaises(ValueError):
            trainer.load_playbook("XL", "game")
        with self.assertRaises(ValueError):
            trainer.load_playbook("M", "marketing")


class TestHiggsfieldOperator(unittest.TestCase):
    def test_catalog_counts(self):
        self.assertEqual(hf.catalog_list()["count"], 38)
        self.assertEqual(hf.catalog_list("image")["count"], 8)
        self.assertEqual(hf.catalog_list("video")["count"], 30)

    def test_valid_game_request(self):
        result = hf.build_request(
            model="seedance-2.5",
            prompt="Neon harbor menu loop, slow orbit over the pier at dusk",
            media={"reference": ["https://example.invalid/hero-sheet.png"]},
            settings={"aspectRatio": "16:9", "duration": 8, "resolution": "720p"},
            purpose="game",
        )
        self.assertTrue(result["ok"], result["errors"])
        req = result["request"]
        self.assertEqual(req["path_variant"], "reference")
        self.assertEqual(
            req["platform_path"], "bytedance/seedance-2.5/reference-to-video"
        )
        self.assertEqual(req["settings"]["generateAudio"], True)  # default filled
        self.assertFalse(result["submitted"])

    def test_valid_anime_request(self):
        result = hf.build_request(
            model="kling-3-std",
            prompt="Identity block unchanged; slow push-in as she raises her hand",
            media={
                "start": ["https://example.invalid/shot-start.png"],
                "end": ["https://example.invalid/shot-end.png"],
            },
            settings={"duration": 5, "sound": True, "cfgScale": 0.5},
            purpose="anime",
        )
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["request"]["path_variant"], "image")
        self.assertEqual(
            result["request"]["platform_path"], "kling-video/v3.0/std/image-to-video"
        )

    def test_valid_prompt_only_image_with_batch(self):
        result = hf.build_request(
            model="soul-2",
            prompt="Character concept sheet, front and three-quarter view",
            settings={"batchSize": 4, "aspectRatio": "3:4"},
            purpose="game",
        )
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["request"]["settings"]["batchSize"], "4")

    def test_invalid_model_rejected(self):
        result = hf.build_request(model="soul-99-ultra", prompt="anything")
        self.assertFalse(result["ok"])
        self.assertTrue(any("Unknown model" in e for e in result["errors"]))

    def test_invalid_setting_value_and_key_rejected(self):
        result = hf.build_request(
            model="wan-3",
            prompt="menu background loop",
            settings={"resolution": "8k", "turboMode": True},
            purpose="game",
        )
        self.assertFalse(result["ok"])
        joined = " ".join(result["errors"])
        self.assertIn("allow-list", joined)
        self.assertIn("unknown setting", joined)

    def test_out_of_range_duration_rejected(self):
        result = hf.build_request(
            model="wan-3", prompt="loop", settings={"duration": 60}, purpose="game"
        )
        self.assertFalse(result["ok"])
        self.assertTrue(any("outside range" in e for e in result["errors"]))

    def test_media_role_and_cap_rejected(self):
        wrong_role = hf.build_request(
            model="soul-2",
            prompt="concept",
            media={"start": ["https://example.invalid/a.png"]},
            purpose="anime",
        )
        self.assertFalse(wrong_role["ok"])
        self.assertTrue(any("not accepted" in e for e in wrong_role["errors"]))

        over_cap = hf.build_request(
            model="flux-2",
            prompt="style variant",
            media={"reference": [f"https://example.invalid/{i}.png" for i in range(9)]},
            purpose="game",
        )
        self.assertFalse(over_cap["ok"])
        self.assertTrue(any("cap is 8" in e for e in over_cap["errors"]))

    def test_required_media_enforced(self):
        dop = hf.build_request(model="dop", prompt="camera move", purpose="anime")
        self.assertFalse(dop["ok"])
        self.assertTrue(any("requires at least 1 'start'" in e for e in dop["errors"]))

        o3 = hf.build_request(
            model="kling-o3",
            prompt="pose to pose",
            media={"start": ["https://example.invalid/a.png"]},
            purpose="anime",
        )
        self.assertFalse(o3["ok"])
        self.assertTrue(any("'end'" in e for e in o3["errors"]))

    def test_ltx_start_frame_blocked_not_dropped(self):
        result = hf.build_request(
            model="ltx-2.5-fast",
            prompt="anime shot",
            media={"start": ["https://example.invalid/start.png"]},
            purpose="anime",
        )
        self.assertFalse(result["ok"])
        self.assertTrue(any("LTX quirk blocked" in e for e in result["errors"]))
        self.assertTrue(any("NOT silently dropped" in w for w in result["warnings"]))

        text_only = hf.build_request(
            model="ltx-2.5-fast", prompt="anime shot, locked-off", purpose="anime"
        )
        self.assertTrue(text_only["ok"], text_only["errors"])

    def test_out_of_scope_purpose_rejected(self):
        result = hf.build_request(
            model="soul-2", prompt="product ad", purpose="marketing"
        )
        self.assertFalse(result["ok"])
        self.assertTrue(any("game + anime only" in e for e in result["errors"]))

    def test_estimate_placeholder_calls_nothing(self):
        valid = hf.build_request(
            model="seedance-2.5", prompt="trailer shot", purpose="game"
        )
        estimate = hf.estimate_before_submit(valid)
        self.assertEqual(estimate["status"], "placeholder_not_called")
        self.assertFalse(estimate["called_paid_api"])
        self.assertIn("no credit/paywall bypass", estimate["real_step"])

        invalid = hf.build_request(model="nope", prompt="x")
        self.assertEqual(
            hf.estimate_before_submit(invalid)["status"], "not_estimated"
        )


if __name__ == "__main__":
    unittest.main()
