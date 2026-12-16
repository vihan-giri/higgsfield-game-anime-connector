"""Capability router — pure logic, no live model, no network, no keys.

Internal builder tool for Muse (see README.md): this mirrors the routing
logic the shipped connector will need (BLUEPRINT.md section 3), so Muse can
prototype and test it while building. It is NOT shipped inside Vihan's app.

Input is a model list as discovered by a BYOK model-list check: one entry per
model a user's key can reach, with observable capabilities. Key *values* are
never accepted here — only provider / label metadata (BLUEPRINT.md section 9).
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Cost tiers, cheapest first. Free-tier BYOK models are preferred
# (BLUEPRINT.md section 3: "among eligible models prefer free-tier / cheapest").
COST_TIERS = {"free": 0, "cheap": 1, "standard": 2, "premium": 3}

# Builder/product roles and what a model must observably support to take them.
# min_context is in tokens; capabilities are plain tags from the model-list
# check / user-overridable profile (BLUEPRINT.md section 3).
ROLE_REQUIREMENTS = {
    "director": {
        "capabilities": {"reasoning"},
        "tools": True,
        "vision": False,
        "min_context": 200_000,
        "why": "plans multi-step game/anime work and delegates via tools",
    },
    "coder": {
        "capabilities": {"code"},
        "tools": True,
        "vision": False,
        "min_context": 64_000,
        "why": "writes connector/engine code and runs tools to verify it",
    },
    "video_prompt": {
        "capabilities": {"prompt_writing", "creative"},
        "tools": False,
        "vision": False,
        "min_context": 32_000,
        "why": "writes Higgsfield shot prompts with camera grammar (playbook 01)",
    },
    "character": {
        "capabilities": {"creative"},
        "tools": False,
        "vision": True,
        "min_context": 32_000,
        "why": "reviews character sheets / frames visually for identity drift",
    },
    "qa": {
        "capabilities": {"reasoning"},
        "tools": True,
        "vision": False,
        "min_context": 32_000,
        "why": "checks requests, docs and proof artifacts before anything is ticked",
    },
}

_FORBIDDEN_FIELDS = {"api_key", "apikey", "key", "secret", "token", "password"}


@dataclass
class ModelProfile:
    """One model reachable by one BYOK key, as found by the model-list check."""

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
        bad = _FORBIDDEN_FIELDS & {str(k).lower() for k in data}
        if bad:
            raise ValueError(
                f"model entry carries secret field(s) {sorted(bad)}; "
                "the router takes provider/label metadata only, never key values"
            )
        cost = str(data.get("cost_tier", "standard")).lower()
        if cost not in COST_TIERS:
            raise ValueError(f"unknown cost_tier {cost!r}; expected one of {sorted(COST_TIERS)}")
        return cls(
            provider=str(data["provider"]),
            model_id=str(data["model_id"]),
            capabilities=frozenset(data.get("capabilities", [])),
            context_tokens=int(data.get("context_tokens", 0)),
            cost_tier=cost,
            tools=bool(data.get("tools", False)),
            vision=bool(data.get("vision", False)),
            key_label=str(data.get("key_label", "")),
        )


def classify_tier(model: ModelProfile) -> str:
    """Playbook tier S/M/L from observable facts (BLUEPRINT.md section 3)."""
    if model.context_tokens < 32_000 or not model.tools:
        return "S"
    if model.context_tokens >= 200_000 and model.tools and model.vision:
        return "L"
    return "M"


def _eligible(model: ModelProfile, req: dict) -> tuple[bool, list[str]]:
    missing = []
    if not req["capabilities"] <= set(model.capabilities):
        missing.append(f"capabilities {sorted(req['capabilities'] - set(model.capabilities))}")
    if req["tools"] and not model.tools:
        missing.append("tool support")
    if req["vision"] and not model.vision:
        missing.append("vision input")
    if model.context_tokens < req["min_context"]:
        missing.append(f"context >= {req['min_context']} (has {model.context_tokens})")
    return (not missing, missing)


def route_models(models, roles=None) -> dict:
    """Assign the cheapest eligible model to each role.

    Args:
        models: list of ModelProfile or dicts (sample / model-list-check shape).
        roles: role names to fill; defaults to every role in ROLE_REQUIREMENTS.

    Returns:
        Dict role -> assignment. An unfillable role is reported plainly as
        ``no_eligible_model`` with what is missing and the downgrade path —
        never silently filled with an incapable model (BLUEPRINT.md section 3).
    """
    profiles = [m if isinstance(m, ModelProfile) else ModelProfile.from_dict(m) for m in models]
    roles = list(roles) if roles else list(ROLE_REQUIREMENTS)
    result = {}
    for role in roles:
        if role not in ROLE_REQUIREMENTS:
            result[role] = {
                "status": "unknown_role",
                "message": f"No such role {role!r}. Known roles: {sorted(ROLE_REQUIREMENTS)}",
            }
            continue
        req = ROLE_REQUIREMENTS[role]
        eligible = [m for m in profiles if _eligible(m, req)[0]]
        if not eligible:
            gaps = {
                m.model_id: _eligible(m, req)[1]
                for m in profiles
                if _eligible(m, req)[1]
            }
            result[role] = {
                "status": "no_eligible_model",
                "role": role,
                "needs": {
                    "capabilities": sorted(req["capabilities"]),
                    "tools": req["tools"],
                    "vision": req["vision"],
                    "min_context": req["min_context"],
                },
                "why": req["why"],
                "missing_by_model": gaps,
                "message": (
                    f"No eligible model for {role}: it {req['why']}. "
                    "Add a BYOK key whose model list includes a model meeting "
                    "the needs above (free-tier counts), or downgrade: smaller "
                    "playbook chunks, one decision per turn, human-in-the-loop."
                ),
            }
            continue
        # Cheapest eligible wins; ties break to larger context, then name,
        # so routing is deterministic and testable.
        chosen = sorted(
            eligible,
            key=lambda m: (COST_TIERS[m.cost_tier], -m.context_tokens, m.model_id),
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


def sample_models() -> list[dict]:
    """Sample multi-API model list, as a BYOK model-list check might return.

    Fictional ids on purpose: real ids come from the user's own keys at
    runtime and must never be hardcoded as promises.
    """
    return [
        {
            "provider": "free-tier-a",
            "model_id": "sample-small-free",
            "capabilities": ["prompt_writing"],
            "context_tokens": 8_192,
            "cost_tier": "free",
            "tools": False,
            "vision": False,
            "key_label": "free key 1",
        },
        {
            "provider": "free-tier-b",
            "model_id": "sample-coder-free",
            "capabilities": ["code", "reasoning"],
            "context_tokens": 65_536,
            "cost_tier": "free",
            "tools": True,
            "vision": False,
            "key_label": "free key 2",
        },
        {
            "provider": "provider-c",
            "model_id": "sample-vision-cheap",
            "capabilities": ["creative", "prompt_writing", "reasoning"],
            "context_tokens": 131_072,
            "cost_tier": "cheap",
            "tools": True,
            "vision": True,
            "key_label": "paid key (user's own)",
        },
        {
            "provider": "provider-d",
            "model_id": "sample-director-standard",
            "capabilities": ["reasoning", "code", "creative", "prompt_writing"],
            "context_tokens": 262_144,
            "cost_tier": "standard",
            "tools": True,
            "vision": True,
            "key_label": "paid key (user's own)",
        },
        {
            "provider": "provider-e",
            "model_id": "sample-everything-premium",
            "capabilities": ["reasoning", "code", "creative", "prompt_writing"],
            "context_tokens": 1_048_576,
            "cost_tier": "premium",
            "tools": True,
            "vision": True,
            "key_label": "paid key (user's own)",
        },
    ]
