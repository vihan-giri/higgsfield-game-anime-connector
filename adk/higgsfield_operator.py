"""Higgsfield request builder/validator — pure logic, NO paid API calls.

Internal builder tool for Muse (see README.md): it prototypes the validation
the shipped connector's Higgsfield client will enforce (BLUEPRINT.md
section 5), grounded in docs/REVERSE-ENGINEERING-MAP.md and data/catalog.json
(38 models: 8 image, 30 video). It never submits anything, never touches a
key, and never spends credits. Estimate-before-submit is a placeholder that
describes the real estimate step without calling it.
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG_PATH = PROJECT_ROOT / "data" / "catalog.json"

API_BASE = "https://api.higgsfield.ai"  # RE map section 4
POLL_INTERVAL_SECONDS = 4               # RE map section 3
POLL_DEADLINE_SECONDS = 600             # 10-minute deadline, RE map section 3
TERMINAL_STATUSES = ("completed", "failed", "nsfw", "canceled")

# Models with no text path: the declared media is required, never rely on the
# unverified prompt-only fallback (RE map sections 2 and 8, BLUEPRINT 5).
REQUIRED_MEDIA = {
    "dop": {"start": 1},                    # image-to-video only
    "kling-2.5": {"start": 1},              # image-to-video only
    "kling-o1": {"start": 1, "end": 1},     # first/last-frame only
    "kling-o3": {"start": 1, "end": 1},     # first/last-frame only
    "grok-imagine-video-1.5": {"reference": 1},  # reference-to-video only
    "seedance-2.5-edit": {"video": 1},      # edits a source video
    "seedance-2.5-extend": {"video": 1},    # extends a source video
    "kling-3-motion-std": {"start": 1, "video": 1},  # still + driving video
    "kling-3-motion-pro": {"start": 1, "video": 1},
}

# LTX quirk (RE map section 2): paths end /fast and /pro, so no image path is
# derived and a start frame would be silently dropped by the known mapper.
LTX_MODELS = {"ltx-2.5-fast", "ltx-2.5-pro"}


def load_catalog(catalog_path=None) -> dict:
    path = Path(catalog_path) if catalog_path else DEFAULT_CATALOG_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def catalog_list(kind: str = "", catalog_path=None) -> dict:
    """List catalog models, optionally filtered to kind='image'|'video'."""
    catalog = load_catalog(catalog_path)
    models = [
        {
            "id": m["id"],
            "name": m["name"],
            "kind": m["kind"],
            "media_roles": m["media_roles"],
            "platform_paths": m["platform_paths"],
        }
        for m in catalog["models"]
        if not kind or m["kind"] == kind
    ]
    return {
        "count": len(models),
        "catalog_total": len(catalog["models"]),
        "kind_filter": kind or None,
        "models": models,
        "note": "Local catalog is 38 models; the official catalog is 50+ and "
                "newer, so treat this as refreshable data (RE map section 4).",
    }


def model_info(model_id: str, catalog_path=None) -> dict:
    catalog = load_catalog(catalog_path)
    for m in catalog["models"]:
        if m["id"] == model_id:
            return {"found": True, "model": m}
    return {
        "found": False,
        "model_id": model_id,
        "message": f"Unknown model id {model_id!r}. Never invent one; "
                   "pick from catalog_list (data/catalog.json).",
    }


def _validate_settings(model: dict, settings: dict, errors: list) -> dict:
    """Allow-list validation; fills defaults. Stricter than the server, which
    drops unknown keys — for builder QA an unknown key is a bug to surface."""
    resolved = {}
    for key, spec in model["settings"].items():
        if key not in settings:
            if "default" in spec:
                resolved[key] = spec["default"]
            continue
        value = settings[key]
        stype = spec.get("type")
        if stype == "enum":
            values = [str(v) for v in spec["values"]]
            if str(value) not in values:
                errors.append(
                    f"setting {key}={value!r} not in allow-list {values} "
                    f"for model {model['id']}"
                )
            else:
                resolved[key] = str(value)
        elif stype == "boolean":
            if not isinstance(value, bool):
                errors.append(f"setting {key} must be a boolean, got {value!r}")
            else:
                resolved[key] = value
        elif stype == "range":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.append(f"setting {key} must be a number, got {value!r}")
            elif not (spec["min"] <= value <= spec["max"]):
                errors.append(
                    f"setting {key}={value} outside range "
                    f"{spec['min']}..{spec['max']} for model {model['id']}"
                )
            else:
                resolved[key] = value
        else:
            resolved[key] = value
    for key in settings:
        if key not in model["settings"]:
            errors.append(
                f"unknown setting {key!r} for model {model['id']}; "
                f"allowed: {sorted(model['settings'])}"
            )
    return resolved


def _validate_media(model: dict, media: dict, errors: list, warnings: list) -> dict:
    normalized = {}
    caps = model["media_roles"]
    for role, items in (media or {}).items():
        if role not in caps:
            errors.append(
                f"media role {role!r} not accepted by model {model['id']}; "
                f"accepted roles: {sorted(caps) or 'none (prompt-only)'}"
            )
            continue
        if isinstance(items, str):
            items = [items]
        if not isinstance(items, list) or not all(
            isinstance(u, str) and u.strip() for u in items
        ):
            errors.append(f"media role {role!r} must be a list of non-empty URL strings")
            continue
        if len(items) > caps[role]:
            errors.append(
                f"media role {role!r} has {len(items)} items, cap is {caps[role]} "
                f"for model {model['id']}"
            )
        if items:
            normalized[role] = items
    for role, minimum in REQUIRED_MEDIA.get(model["id"], {}).items():
        if len(normalized.get(role, [])) < minimum:
            errors.append(
                f"model {model['id']} requires at least {minimum} {role!r} "
                "media item(s); it has no text-only path (RE map section 2)"
            )
    if "end" in normalized and "start" not in normalized:
        errors.append("an 'end' frame without a 'start' frame has no path variant")
    if model["id"] in LTX_MODELS and "start" in normalized:
        errors.append(
            f"LTX quirk blocked: {model['id']} declares start<=1 but its path "
            "ends in /fast or /pro, so no image path is derived and the start "
            "frame would be silently dropped (RE map section 2). Use a text "
            "prompt, or pick a start-frame model (Kling/Wan/Seedance)."
        )
        warnings.append("start frame was NOT silently dropped; request rejected instead")
    return normalized


def _select_path(model: dict, media: dict) -> tuple[str | None, str | None]:
    """Platform path variant by attached media (RE map section 4 priority)."""
    paths = model["platform_paths"]
    if ("start" in media or "end" in media) and "firstLast" in paths:
        return "firstLast", paths["firstLast"]
    if "start" in media and "image" in paths:
        return "image", paths["image"]
    if any(r in media for r in ("reference", "video", "audio")) and "reference" in paths:
        return "reference", paths["reference"]
    if "text" in paths:
        return "text", paths["text"]
    if len(paths) == 1:
        variant = next(iter(paths))
        return variant, paths[variant]
    return None, None


def build_request(model: str, prompt: str, media: dict | None = None,
                  settings: dict | None = None, purpose: str = "",
                  catalog_path=None) -> dict:
    """Build + validate one Higgsfield generation request. Never submits.

    Returns ok/errors/warnings plus, when valid, the normalized request with
    defaults filled and the platform path that WOULD be POSTed to
    ``{API_BASE}/{path}`` with the user's own ``id:secret`` key.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if purpose and purpose.lower() not in {"game", "anime"}:
        errors.append(
            f"purpose {purpose!r} is out of scope: this connector is "
            "game + anime only (BLUEPRINT.md section 8, rule 1)"
        )
    if not isinstance(prompt, str) or not prompt.strip():
        errors.append("prompt must be a non-empty string")

    info = model_info(model, catalog_path)
    if not info["found"]:
        errors.append(info["message"])
        return {"ok": False, "errors": errors, "warnings": warnings, "request": None}
    entry = info["model"]

    resolved_settings = _validate_settings(entry, settings or {}, errors)
    normalized_media = _validate_media(entry, media or {}, errors, warnings)
    variant, path = _select_path(entry, normalized_media)
    if path is None:
        errors.append(f"no platform path variant fits the attached media for {model}")

    if entry["kind"] == "video" and resolved_settings.get("duration", 0) and \
            resolved_settings["duration"] > 10:
        warnings.append("long duration: draft short/720p first, final once "
                        "(estimate before submit, playbook 01)")

    ok = not errors
    return {
        "ok": ok,
        "errors": errors,
        "warnings": warnings,
        "request": {
            "model": entry["id"],
            "name": entry["name"],
            "kind": entry["kind"],
            "purpose": purpose.lower() or None,
            "prompt": prompt.strip() if isinstance(prompt, str) else prompt,
            "media": normalized_media,
            "settings": resolved_settings,
            "path_variant": variant,
            "platform_path": path,
            "submit": f"POST {API_BASE}/{path}" if path else None,
            "auth": "Authorization: Key id:secret (user's own platform key, "
                    "secure storage only; never in chat/files/logs/prompts)",
            "poll": f"GET {API_BASE}/requests/{{request_id}}/status every "
                    f"{POLL_INTERVAL_SECONDS}s, {POLL_DEADLINE_SECONDS}s deadline, "
                    f"terminal: {' | '.join(TERMINAL_STATUSES)}",
            "upload": "signed-upload preferred: POST /files/generate-upload-url "
                      "then PUT with returned headers, no auth header (RE section 4)",
        } if ok else None,
        "submitted": False,
        "note": "Validation only. Nothing was sent and no credits were spent.",
    }


def estimate_before_submit(request_result: dict) -> dict:
    """Estimate-before-submit placeholder. Deliberately calls NOTHING.

    The real connector will call the platform estimate endpoint (when
    available) with the user's own key and show the cost before spending
    (RE map sections 3-4). Pricing is never hardcoded: sources conflict and
    change (RE map sections 6 and 8). This builder placeholder only checks
    the request is valid and states what the real step requires.
    """
    if not request_result.get("ok"):
        return {
            "status": "not_estimated",
            "reason": "request is invalid; fix validation errors first",
            "errors": request_result.get("errors", []),
            "called_paid_api": False,
        }
    req = request_result["request"]
    return {
        "status": "placeholder_not_called",
        "called_paid_api": False,
        "model": req["model"],
        "kind": req["kind"],
        "settings": req["settings"],
        "real_step": (
            "With the user's funded platform id:secret key, call the estimate "
            "endpoint for this exact model/settings, show the cost, draft "
            "cheap (720p/short), and submit only after the user accepts. "
            "Generation needs prepaid balance (minimum top-up $5 per official "
            "help, RE map section 4); the connector itself is free and there "
            "is no credit/paywall bypass."
        ),
        "free_alternative": (
            "Until a funded key exists: planning, prompts, reference sheets "
            "from existing assets, and Forma/Godot/Blender work proceed free; "
            "generation waits and is reported as waiting."
        ),
    }
