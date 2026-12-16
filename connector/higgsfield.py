"""Higgsfield client: catalog-validated build + dry-run, gated submit.

Product version of the validation prototyped in adk/higgsfield_operator.py
(the ADK crew is Muse's internal helper, not shipped product), grounded
in docs/REVERSE-ENGINEERING-MAP.md and data/catalog.json (38 models:
8 image, 30 video; official catalog is 50+, so the catalog is
refreshable data, never frozen truth).

Honest limits, enforced in code:
- No paywall/credit bypass. Real generation needs the user's own
  platform id:secret key with prepaid balance; Vihan has none today,
  so the working path is dry-run: build + validate + estimate
  placeholder, with nothing sent and no credits spent. Dry-run never
  fakes a generation result.
- ``submit()`` fires only when BOTH gates pass: an explicit
  ``allow_paid=True`` from the caller AND a platform key present in the
  configured environment variable. Otherwise it returns a plain
  blocked result and makes no request.
- LTX start-frame block preserved: LTX 2.5 Fast/Pro declare start<=1
  but their paths end /fast and /pro, so a start frame would be
  silently dropped by the known mapper; the request is rejected
  instead (RE map section 2).
- Scope lock: purpose must be "game" or "anime".
- Pricing is never hardcoded (sources conflict); estimate is a
  placeholder describing the real estimate step.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .keys import redact
from .providers import urllib_transport
from .scope import check_scope

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG_PATH = Path(
    os.environ.get("HIGGSFIELD_CONNECTOR_CATALOG")
    or PROJECT_ROOT / "data" / "catalog.json"
)
PLATFORM_KEY_ENV_VAR = "HIGGSFIELD_API_KEY"  # name only; value stays in env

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

    scope = check_scope(purpose=purpose or None, text=prompt if isinstance(prompt, str) else "")
    if not purpose:
        errors.append(
            "purpose is required and must be 'game' or 'anime': this "
            "connector is game + anime only (BLUEPRINT.md section 8, rule 1)"
        )
    elif not scope["ok"]:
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
            "purpose": purpose.lower(),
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

    The live client will call the platform estimate endpoint (when
    available) with the user's own key and show the cost before spending
    (RE map sections 3-4). Pricing is never hardcoded: sources conflict and
    change (RE map sections 6 and 8). This placeholder only checks the
    request is valid and states what the real step requires.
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


_PATH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")


def _valid_platform_path(path: str) -> bool:
    """Allow-list check for catalog platform paths (BLUEPRINT.md section 9)."""
    return bool(path) and ".." not in path and bool(_PATH_RE.match(path))


class HiggsfieldClient:
    """Dry-run-first Higgsfield client.

    ``transport`` is injectable (same shape as providers transport);
    tests pass a fake and assert no paid call happens without both
    gates. ``environ`` is injectable so tests never touch real env.
    """

    def __init__(self, catalog_path=None, transport=None, environ=None,
                 key_env_var: str = PLATFORM_KEY_ENV_VAR,
                 api_base: str = API_BASE):
        self.catalog_path = catalog_path
        self.transport = transport
        self.environ = os.environ if environ is None else environ
        self.key_env_var = key_env_var
        self.api_base = api_base.rstrip("/")

    # -- catalog / validation (no network, no key) -------------------
    def catalog_list(self, kind: str = "") -> dict:
        return catalog_list(kind=kind, catalog_path=self.catalog_path)

    def model_info(self, model_id: str) -> dict:
        return model_info(model_id, catalog_path=self.catalog_path)

    def build_request(self, model: str, prompt: str, media=None,
                      settings=None, purpose: str = "") -> dict:
        return build_request(model=model, prompt=prompt, media=media,
                             settings=settings, purpose=purpose,
                             catalog_path=self.catalog_path)

    def estimate(self, request_result: dict) -> dict:
        return estimate_before_submit(request_result)

    def dry_run(self, model: str, prompt: str, media=None, settings=None,
                purpose: str = "") -> dict:
        """Build + validate + estimate placeholder. Sends nothing."""
        built = self.build_request(model, prompt, media=media,
                                   settings=settings, purpose=purpose)
        return {
            "mode": "dry-run",
            "ok": built["ok"],
            "errors": built["errors"],
            "warnings": built["warnings"],
            "request": built["request"],
            "estimate": self.estimate(built),
            "submitted": False,
            "called_paid_api": False,
            "note": "Dry-run only: nothing was sent, no credits spent, "
                    "and no generation result is being faked. Real "
                    "generation needs the user's funded platform "
                    "id:secret key; there is no bypass.",
        }

    # -- gated live calls ---------------------------------------------
    def _platform_key(self) -> str:
        return str(self.environ.get(self.key_env_var, "") or "")

    def _gate(self, allow_paid: bool) -> tuple[str, dict | None]:
        """Return (key, blocked_result). Both gates must pass."""
        if not allow_paid:
            return "", {
                "status": "blocked", "submitted": False,
                "called_paid_api": False,
                "message": "submit blocked: explicit allow_paid=True is "
                           "required (estimate first, draft cheap, final "
                           "once). Dry-run is the default.",
            }
        key = self._platform_key()
        if not key:
            return "", {
                "status": "blocked", "submitted": False,
                "called_paid_api": False,
                "message": f"submit blocked: no platform key in env var "
                           f"{self.key_env_var}. Generation needs the "
                           "user's own funded id:secret key; there is no "
                           "credit/paywall bypass.",
            }
        parts = key.split(":")
        if len(parts) != 2 or not all(p.strip() for p in parts):
            return "", {
                "status": "blocked", "submitted": False,
                "called_paid_api": False,
                "message": f"submit blocked: env var {self.key_env_var} "
                           "does not hold an id:secret shaped key "
                           "(value not shown).",
            }
        return key, None

    def submit(self, request_result: dict, allow_paid: bool = False) -> dict:
        """Submit a validated request — only behind both gates.

        With either gate closed this makes NO request and returns a
        plain blocked result. The key value is used in the auth header
        for this one call and redacted from every returned message.
        """
        if not request_result.get("ok") or not request_result.get("request"):
            return {"status": "blocked", "submitted": False,
                    "called_paid_api": False,
                    "message": "submit blocked: request is invalid; fix "
                               "validation errors first",
                    "errors": request_result.get("errors", [])}
        key, blocked = self._gate(allow_paid)
        if blocked:
            return blocked
        req = request_result["request"]
        path = req.get("platform_path") or ""
        if not _valid_platform_path(path):
            return {"status": "blocked", "submitted": False,
                    "called_paid_api": False,
                    "message": f"submit blocked: platform path {path!r} "
                               "failed the allow-list check"}
        body = json.dumps({
            "prompt": req["prompt"],
            "settings": req["settings"],
            "media": req["media"],
        }).encode("utf-8")
        headers = {
            "Authorization": f"Key {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        send = self.transport or urllib_transport
        try:
            response = send("POST", f"{self.api_base}/{path}", headers, body, 30)
        except Exception as exc:
            return {"status": "error", "submitted": False,
                    "called_paid_api": True,
                    "message": redact(f"submit request failed: {exc}", key)}
        payload = response.payload if isinstance(response.payload, dict) else {}
        return {
            "status": "submitted" if response.status < 300 else "error",
            "submitted": response.status < 300,
            "called_paid_api": True,
            "http_status": response.status,
            "request_id": payload.get("request_id") or payload.get("id"),
            "model": req["model"],
            "message": redact(
                "submitted; poll status, then download immediately "
                "(outputs guaranteed >=7 days only)"
                if response.status < 300 else
                f"platform returned HTTP {response.status}: "
                f"{(response.text or '')[:300]}",
                key),
        }

    def status(self, request_id: str, allow_paid: bool = False) -> dict:
        """Poll one request status — same double gate as submit."""
        key, blocked = self._gate(allow_paid)
        if blocked:
            return blocked
        if not re.match(r"^[A-Za-z0-9._-]{1,128}$", str(request_id)):
            return {"status": "blocked", "submitted": False,
                    "called_paid_api": False,
                    "message": "invalid request_id shape"}
        send = self.transport or urllib_transport
        try:
            response = send(
                "GET", f"{self.api_base}/requests/{request_id}/status",
                {"Authorization": f"Key {key}", "Accept": "application/json"},
                None, 30)
        except Exception as exc:
            return {"status": "error", "called_paid_api": True,
                    "message": redact(f"status request failed: {exc}", key)}
        payload = response.payload if isinstance(response.payload, dict) else {}
        return {"status": payload.get("status", "unknown"),
                "http_status": response.status, "called_paid_api": True,
                "request_id": request_id,
                "terminal": payload.get("status") in TERMINAL_STATUSES}
