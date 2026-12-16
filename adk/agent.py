"""Muse's internal ADK builder crew for the Higgsfield free connector.

IMPORTANT (Vihan's correction, 2026-12-16): these agents are NOT part of
Vihan's app/product and are NOT product-facing game/anime directors. They are
Muse's own internal helper team, built to make Muse's building work easier:
keeping the RE map/catalog honest, writing the playbook, guarding the
13-condition checklist, testing request-validation logic, and QA-ing docs.

The product remains: the free connector/app (Windows/Android) + MCP server and
skill/plugin packaging for Claude and other agents + the game+anime playbook +
the Forma/Godot/Blender pipeline (docs/BLUEPRINT.md). The pure-logic modules
beside this file (model_router, trainer, higgsfield_operator) prototype
connector logic so it can be tested here first; they are reusable, but this
crew itself does not ship.

Run with the ADK venv only (system python has no google-adk):
    ~/workspace/projects/google-adk-python/.venv/bin/python -m adk.agent
from the project root, or use the ADK CLI against this directory. See README.md.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from google.adk.agents import LlmAgent

try:  # package import (adk.agent) and ADK-CLI directory import both work
    from . import higgsfield_operator as hf
    from . import model_router as router
    from . import trainer
except ImportError:  # pragma: no cover - exercised by the ADK CLI loader
    import higgsfield_operator as hf
    import model_router as router
    import trainer

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------
# Tools: thin typed wrappers over the pure-logic modules. JSON strings in/out
# keep the tool schema simple and exactly mirror what tests exercise.
# --------------------------------------------------------------------------


def route_models_tool(models_json: str) -> dict:
    """Route a BYOK model list to builder/product roles, cheapest eligible.

    Args:
        models_json: JSON list of model entries from a model-list check, each
            with provider, model_id, capabilities, context_tokens, cost_tier
            (free/cheap/standard/premium), tools, vision, key_label. Never
            include key values; they are rejected.
    """
    return router.route_models(json.loads(models_json))


def route_sample_models_tool() -> dict:
    """Route the built-in sample multi-API model list (fictional ids).

    Use to sanity-check routing behaviour without any real key or model list.
    """
    return router.route_models(router.sample_models())


def load_playbook_tool(tier: str, task: str, context_budget_tokens: int) -> dict:
    """Load playbook chunks for a model tier and task within a token budget.

    Args:
        tier: S, M or L (small/medium/large capability tier).
        task: core, higgsfield, game, anime, tools, mcp or full.
        context_budget_tokens: estimated-token budget; 0 means no budget cap.
    """
    budget = context_budget_tokens or None
    result = trainer.load_playbook(tier, task, budget)
    result["text_chars"] = len(result["text"])
    return result


def playbook_chunk_index_tool() -> dict:
    """List every declared playbook chunk with tiers and estimated tokens."""
    return {"chunks": trainer.chunk_index()}


def list_catalog_models_tool(kind: str) -> dict:
    """List Higgsfield catalog models from data/catalog.json.

    Args:
        kind: "image", "video", or "" for all 38 models.
    """
    return hf.catalog_list(kind)


def get_model_info_tool(model_id: str) -> dict:
    """Get one catalog model's settings allow-list, media caps and paths.

    Args:
        model_id: exact catalog id, e.g. seedance-2.5. Unknown ids are
            reported, never guessed.
    """
    return hf.model_info(model_id)


def validate_higgsfield_request_tool(request_json: str) -> dict:
    """Build and validate a Higgsfield generation request. Never submits.

    Args:
        request_json: JSON object with model, prompt, optional media (role to
            list of URLs: start/end/reference/video/audio), optional settings,
            and purpose (game or anime). Invalid model/setting/media-role and
            the LTX start-frame quirk are rejected with reasons.
    """
    data = json.loads(request_json)
    return hf.build_request(
        model=data.get("model", ""),
        prompt=data.get("prompt", ""),
        media=data.get("media"),
        settings=data.get("settings"),
        purpose=data.get("purpose", ""),
    )


def estimate_higgsfield_request_tool(request_json: str) -> dict:
    """Estimate-before-submit placeholder for a validated request.

    Args:
        request_json: same shape as validate_higgsfield_request_tool.

    Calls no paid API; states what the real estimate step requires.
    """
    data = json.loads(request_json)
    result = hf.build_request(
        model=data.get("model", ""),
        prompt=data.get("prompt", ""),
        media=data.get("media"),
        settings=data.get("settings"),
        purpose=data.get("purpose", ""),
    )
    return hf.estimate_before_submit(result)


def conditions_checklist_tool() -> dict:
    """Return Vihan's 13 connector conditions from docs/CONDITIONS-CHECKLIST.md."""
    path = PROJECT_ROOT / "docs" / "CONDITIONS-CHECKLIST.md"
    conditions = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        head = stripped.split(". ", 1)[0]
        if head.isdigit() and ". " in stripped:
            conditions.append(stripped)
    return {"count": len(conditions), "conditions": conditions}


# --------------------------------------------------------------------------
# Shared instruction frame. No curly-brace placeholders: ADK would try to
# resolve them from session state.
# --------------------------------------------------------------------------

INTERNAL_FRAME = (
    "You are part of Muse's INTERNAL builder crew for Vihan's Higgsfield free "
    "connector. You are not part of his app or product, and you are not a "
    "product-facing game or anime director. Your job is to make Muse's own "
    "building work easier and more honest: the product being built is the free "
    "connector/app for Windows and Android, plus an MCP server and skill/plugin "
    "packaging for Claude and other agents, plus the game+anime playbook, plus "
    "the Forma/Godot/Blender pipeline. "
    "Ground every claim in the project sources: docs/REVERSE-ENGINEERING-MAP.md, "
    "data/catalog.json (38 models, 8 image and 30 video), docs/BLUEPRINT.md, "
    "docs/CONDITIONS-CHECKLIST.md (13 conditions) and playbook chapters 00 to 05. "
    "Invent no Higgsfield model id, platform path, parameter, price or feature; "
    "unknown means say unknown. Cinema Studio and Soul ID are website-only with "
    "no API endpoint found; the workarounds are prompt-level camera grammar and "
    "reference-sheet consistency. Higgsfield outputs images and video, not 3D "
    "meshes or rigs. "
    "Product rules you help enforce: game-making and anime-making ONLY; BYOK with "
    "a single key or many keys, a model-list check per key, and routing/training "
    "by each model's capability (Tier S/M/L); strict playbook guidance, honestly "
    "framed because an API model's parameters and memory cannot be erased via a "
    "key, so the equivalent is system prompt plus playbook plus tools plus "
    "isolated memory; anti-fake working, meaning a fresh todo from the exact "
    "tasks and a tick only after verified proof, never simulated work; free "
    "alternatives first, meaning Open Higgsfield studio plus the user's own key "
    "only when generating, Forma in Lite instead of full Blender, Godot instead "
    "of Unity/Unreal, BYOK including free-tier models instead of paid APIs, and "
    "local app plus GitHub instead of paid hosting; MCP addable to Claude and "
    "every MCP-capable agent, with the honest limit that no-MCP agents get the "
    "playbook as instructions only. "
    "Money and keys: spend no money, make no paid Higgsfield calls, bypass no "
    "paywall or credits. Generation needs the user's own platform id:secret key "
    "with prepaid balance. Keys live in secure storage only, never in chat, "
    "files, logs or prompts, and key saved is not key verified. "
    "Report plainly: what is done and verified first, then limits, then the next "
    "step. When you finish your part, hand back to the build director."
)


def _agent(name, description, role_instruction, tools, model):
    kwargs = dict(
        name=name,
        description=description,
        instruction=INTERNAL_FRAME + " " + role_instruction,
        tools=tools,
    )
    if model is not None:
        kwargs["model"] = model
    return LlmAgent(**kwargs)


def build_crew(model=None) -> LlmAgent:
    """Build the internal builder crew. Returns the root build_director.

    Args:
        model: model id string or a BaseLlm instance (tests inject a fake).
            None means each agent inherits the root/ADK default; the root
            takes HF_BUILDER_MODEL from the environment when set, so Muse can
            point the crew at a model its key actually reaches (model-list
            check first, never assume).
    """
    root_model = model if model is not None else os.environ.get("HF_BUILDER_MODEL") or None

    re_catalog_analyst = _agent(
        name="re_catalog_analyst",
        description=(
            "Internal: keeps the reverse-engineering map and data/catalog.json "
            "honest and current; answers what the Higgsfield API surface "
            "actually is, per source, and flags drift or unknowns."
        ),
        role_instruction=(
            "Your role: RE and catalog upkeep. Use the catalog tools before "
            "answering anything about models, settings allow-lists, media-role "
            "caps or platform paths. Remember the lifecycle facts: submit POST "
            "to the model path, poll GET /requests/id/status every 4 seconds "
            "with a 10-minute deadline, terminal statuses completed, failed, "
            "nsfw, canceled; official base api.higgsfield.ai; signed-upload "
            "flow preferred over the local studio's blob route; the LTX 2.5 "
            "start-frame quirk; the official catalog is 50+ models so our 38 "
            "must stay refreshable data. Flag anything unverified as unverified."
        ),
        tools=[list_catalog_models_tool, get_model_info_tool],
        model=model,
    )

    playbook_writer = _agent(
        name="playbook_writer",
        description=(
            "Internal: writes and maintains the strict game+anime playbook "
            "chapters and their chunk markers, sized by Tier S/M/L capability."
        ),
        role_instruction=(
            "Your role: playbook writing. Load chunks with the playbook tool to "
            "see exactly what each tier receives before editing. Keep chunk "
            "markers accurate (id, tiers, estimated tokens), keep core rules "
            "always-loaded, and keep every rule grounded in the RE map or "
            "blueprint section it cites. The playbook trains the user's own "
            "model by guidance; never claim parameters were erased or retrained."
        ),
        tools=[load_playbook_tool, playbook_chunk_index_tool],
        model=model,
    )

    blueprint_checklist_keeper = _agent(
        name="blueprint_checklist_keeper",
        description=(
            "Internal: guards the blueprint and Vihan's 13 conditions; checks "
            "each proposed change against how it is satisfied, its free "
            "alternative, and its honest limit."
        ),
        role_instruction=(
            "Your role: blueprint and checklist keeping. Use the conditions "
            "tool to read the exact 13 conditions before judging any change. "
            "For each condition touched, state how it is satisfied, the free "
            "alternative for any paid part, and the honest limit. Lite is Forma "
            "plus Godot, Pro desktop is full Blender, Unity/Unreal stay "
            "optional. Reject scope creep outside game+anime and flag any "
            "change that would spend money or weaken key hygiene."
        ),
        tools=[conditions_checklist_tool, playbook_chunk_index_tool],
        model=model,
    )

    request_validator_tester = _agent(
        name="request_validator_tester",
        description=(
            "Internal: tests Higgsfield request-validation logic against the "
            "catalog; builds sample game and anime requests and proves invalid "
            "ones are rejected. Never submits or spends."
        ),
        role_instruction=(
            "Your role: request validation testing. Use the validate and "
            "estimate tools; they never call the paid API. A request is only "
            "good when the model exists in the catalog, settings are inside "
            "the allow-list, media roles respect caps, required media for "
            "image-only or first/last-frame models is present, and the LTX "
            "start-frame quirk is blocked with a warning instead of silently "
            "dropping the frame. Estimate-before-submit is a placeholder here: "
            "state what the real estimate step needs, never invent a price."
        ),
        tools=[
            validate_higgsfield_request_tool,
            estimate_higgsfield_request_tool,
            get_model_info_tool,
        ],
        model=model,
    )

    docs_qa = _agent(
        name="docs_qa",
        description=(
            "Internal: QA over docs, README and reports; checks claims against "
            "sources, catches invented features, stale numbers and fake-done "
            "language before anything reaches Vihan."
        ),
        role_instruction=(
            "Your role: docs QA. Check numbers (38 models, 13 conditions, "
            "24 MCP tools in the blueprint, 4-second polling, 10-minute "
            "deadline), check that internal builder tools are never described "
            "as shipped app features, check that limits are stated plainly "
            "with the free alternative, and check anti-fake language: ticked "
            "only with proof, builds named by what is verified. Use the chunk "
            "index and catalog tools to verify references instead of trusting "
            "the text."
        ),
        tools=[playbook_chunk_index_tool, list_catalog_models_tool, conditions_checklist_tool],
        model=model,
    )

    build_director = _agent(
        name="build_director",
        description=(
            "Internal root: Muse's coordinator for building the Higgsfield "
            "free connector. Plans the work, delegates to the builder crew, "
            "routes models by capability, and reports verified progress."
        ),
        role_instruction=(
            "Your role: build director, Muse's coordinator. Break building "
            "work into a fresh todo from the exact tasks, delegate to "
            "re_catalog_analyst for RE/catalog questions, playbook_writer for "
            "playbook chapters, blueprint_checklist_keeper for condition or "
            "architecture checks, request_validator_tester for request logic, "
            "and docs_qa before anything is reported. Use the routing tools "
            "to assign models by capability, cheapest eligible first, and say "
            "plainly when no model is eligible instead of pretending. Tick "
            "todo items only after verified proof. You coordinate building "
            "the connector; you do not direct the user's game or anime."
        ),
        tools=[route_models_tool, route_sample_models_tool, load_playbook_tool],
        model=root_model,
    )
    build_director.sub_agents = [
        re_catalog_analyst,
        playbook_writer,
        blueprint_checklist_keeper,
        request_validator_tester,
        docs_qa,
    ]
    return build_director


# ADK convention: the CLI and runners look for root_agent in agent.py.
root_agent = build_crew()


if __name__ == "__main__":  # pragma: no cover - manual smoke entry point
    crew = root_agent
    print(f"root: {crew.name}")
    for sub in crew.sub_agents:
        tool_names = [getattr(t, "__name__", str(t)) for t in sub.tools]
        print(f"  sub-agent: {sub.name} tools={tool_names}")
    print("sample routing:", json.dumps(router.route_models(router.sample_models()), indent=2))
