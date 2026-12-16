"""Capability router (BLUEPRINT.md section 3).

Product version of the logic prototyped in adk/model_router.py (the ADK
crew is Muse's internal helper, not shipped product; this module is
self-contained stdlib so the connector runs anywhere).

Input: models discovered by a BYOK model-list check, with observable
capabilities. Key values are never accepted — provider/label metadata
only. Among eligible models the cheapest wins (free-tier first); an
unfillable role is reported plainly as ``no_eligible_model`` with the
downgrade path, never silently filled with an incapable model.
"""

from __future__ import annotations

from dataclasses import dataclass

from .keys import FORBIDDEN_FIELDS, KeyRecord

COST_TIERS = {"free": 0, "cheap": 1, "standard": 2, "premium": 3}

ROLE_REQUIREMENTS = {
    "director": {
        "capabilities": {"reasoning"}, "tools": True, "vision": False,
        "min_context": 200_000,
        "why": "plans multi-step game/anime work and delegates via tools",
    },
    "coder": {
        "capabilities": {"code"}, "tools": True, "vision": False,
        "min_context": 64_000,
        "why": "writes connector/engine code and runs tools to verify it",
    },
    "video_prompt": {
        "capabilities": {"prompt_writing", "creative"}, "tools": False,
        "vision": False, "min_context": 32_000,
        "why": "writes Higgsfield shot prompts with camera grammar (playbook 01)",
    },
    "character": {
        "capabilities": {"creative"}, "tools": False, "vision": True,
        "min_context": 32_000,
        "why": "reviews character sheets / frames visually for identity drift",
    },
    "qa": {
        "capabilities": {"reasoning"}, "tools": True, "vision": False,
        "min_context": 32_000,
        "why": "checks requests, docs and proof artifacts before anything is ticked",
    },
}


@dataclass
class ModelProfile:
    provider: str
    model_id: str
    capabilities: frozenset = frozenset()
    context_tokens: int = 0
    cost_tier: str = "standard"
    tools: bool = False
    vision: bool = False
    key_label: str = ""  # label only, never the key value

    @classmethod
    def from_dict(cls, data: dict) -> "ModelProfile":
        bad = FORBIDDEN_FIELDS & {str(k).lower() for k in data}
        if bad:
            raise ValueError(
                f"model entry carries secret field(s) {sorted(bad)}; "
                "the router takes provider/label metadata only, never key values"
            )
        cost = str(data.get("cost_tier", "standard")).lower()
        if cost not in COST_TIERS:
            raise ValueError(
                f"unknown cost_tier {cost!r}; expected one of {sorted(COST_TIERS)}")
        return cls(
            provider=str(data.get("provider", "unknown")),
            model_id=str(data.get("model_id") or data.get("id") or ""),
            capabilities=frozenset(
                str(c).lower() for c in data.get("capabilities", [])),
            context_tokens=int(data.get("context_tokens", 0) or 0),
            cost_tier=cost,
            tools=bool(data.get("tools", False)),
            vision=bool(data.get("vision", False)),
            key_label=str(data.get("key_label", "")),
        )

    def to_dict(self) -> dict:
        return {
            "provider": self.provider, "model_id": self.model_id,
            "capabilities": sorted(self.capabilities),
            "context_tokens": self.context_tokens,
            "cost_tier": self.cost_tier, "tools": self.tools,
            "vision": self.vision, "key_label": self.key_label,
            "playbook_tier": classify_tier(self),
        }


def classify_tier(model: ModelProfile) -> str:
    """Playbook tier S/M/L from observable facts (BLUEPRINT.md section 3).

    S: small context or no tools — core rules + one chunk, connector
       executes tools on its behalf, one decision per turn.
    M: medium context with tools — core + relevant pipeline chunks.
    L: large context, tools and vision — full playbook, visual review.
    """
    if model.context_tokens < 32_000 or not model.tools:
        return "S"
    if model.context_tokens >= 200_000 and model.tools and model.vision:
        return "L"
    return "M"


def _missing(model: ModelProfile, req: dict) -> list[str]:
    missing = []
    if not req["capabilities"] <= set(model.capabilities):
        missing.append(
            f"capabilities {sorted(req['capabilities'] - set(model.capabilities))}")
    if req["tools"] and not model.tools:
        missing.append("tool support")
    if req["vision"] and not model.vision:
        missing.append("vision input")
    if model.context_tokens < req["min_context"]:
        missing.append(
            f"context >= {req['min_context']} (has {model.context_tokens})")
    return missing


def route_models(models, roles=None) -> dict:
    """Assign the cheapest eligible model to each role (deterministic)."""
    profiles = [m if isinstance(m, ModelProfile) else ModelProfile.from_dict(m)
                for m in models]
    roles = list(roles) if roles else list(ROLE_REQUIREMENTS)
    result = {}
    for role in roles:
        if role not in ROLE_REQUIREMENTS:
            result[role] = {
                "status": "unknown_role", "role": role,
                "message": f"No such role {role!r}. Known roles: "
                           f"{sorted(ROLE_REQUIREMENTS)}",
            }
            continue
        req = ROLE_REQUIREMENTS[role]
        eligible = [m for m in profiles if not _missing(m, req)]
        if not eligible:
            result[role] = {
                "status": "no_eligible_model",
                "role": role,
                "needs": {
                    "capabilities": sorted(req["capabilities"]),
                    "tools": req["tools"], "vision": req["vision"],
                    "min_context": req["min_context"],
                },
                "why": req["why"],
                "missing_by_model": {
                    m.model_id: _missing(m, req)
                    for m in profiles if _missing(m, req)
                },
                "message": (
                    f"No eligible model for {role}: it {req['why']}. "
                    "Add a BYOK key whose model list includes a model "
                    "meeting the needs above (free-tier counts), set the "
                    "capabilities profile on the key metadata if the "
                    "provider does not report them, or downgrade: smaller "
                    "playbook chunks, one decision per turn, human-in-the-loop."
                ),
            }
            continue
        chosen = sorted(
            eligible,
            key=lambda m: (COST_TIERS[m.cost_tier], -m.context_tokens,
                           m.provider, m.model_id),
        )[0]
        result[role] = {
            "status": "assigned",
            "role": role,
            "provider": chosen.provider,
            "model_id": chosen.model_id,
            "key_label": chosen.key_label,
            "cost_tier": chosen.cost_tier,
            "context_tokens": chosen.context_tokens,
            "playbook_tier": classify_tier(chosen),
            "reason": (
                f"cheapest eligible ({chosen.cost_tier}) of {len(eligible)}; "
                f"tier {classify_tier(chosen)} playbook chunks apply"
            ),
        }
    return result


def route_task(models, role: str) -> dict:
    """Single-role convenience wrapper (MCP ``route_task`` shape)."""
    return route_models(models, roles=[role])[role]


def models_from_registry(records: list[KeyRecord]) -> list[dict]:
    """Flatten registry model caches into router input.

    Registry-level capability profile applies to every model on that key
    unless the cached model entry carries its own. Higgsfield/engine
    keys are skipped: they are not LLM brains.
    """
    models = []
    for record in records:
        if record.purpose != "llm":
            continue
        for cached in record.models_cache:
            entry = dict(cached)
            entry.setdefault("provider", record.provider)
            entry.setdefault("key_label", record.label)
            entry.setdefault("cost_tier", record.cost_tier)
            if record.capabilities:
                entry.setdefault("capabilities", list(record.capabilities))
            models.append(entry)
    return models


def sample_models() -> list[dict]:
    """Fictional sample model list for --mock demos and tests.

    Real ids come from the user's own keys at runtime and are never
    hardcoded as promises.
    """
    return [
        {"provider": "free-tier-a", "model_id": "sample-small-free",
         "capabilities": ["prompt_writing"], "context_tokens": 8_192,
         "cost_tier": "free", "tools": False, "vision": False,
         "key_label": "free key 1"},
        {"provider": "free-tier-b", "model_id": "sample-coder-free",
         "capabilities": ["code", "reasoning"], "context_tokens": 65_536,
         "cost_tier": "free", "tools": True, "vision": False,
         "key_label": "free key 2"},
        {"provider": "provider-c", "model_id": "sample-vision-cheap",
         "capabilities": ["creative", "prompt_writing", "reasoning"],
         "context_tokens": 131_072, "cost_tier": "cheap", "tools": True,
         "vision": True, "key_label": "paid key (user's own)"},
        {"provider": "provider-d", "model_id": "sample-director-standard",
         "capabilities": ["reasoning", "code", "creative", "prompt_writing"],
         "context_tokens": 262_144, "cost_tier": "standard", "tools": True,
         "vision": True, "key_label": "paid key (user's own)"},
        {"provider": "provider-e", "model_id": "sample-everything-premium",
         "capabilities": ["reasoning", "code", "creative", "prompt_writing"],
         "context_tokens": 1_048_576, "cost_tier": "premium", "tools": True,
         "vision": True, "key_label": "paid key (user's own)"},
    ]
