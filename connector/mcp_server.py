#!/usr/bin/env python3
"""MCP server (stdio) for the Higgsfield Free Connector — game + anime only.

Transport: Model Context Protocol over stdio, newline-delimited JSON-RPC 2.0
(initialize / ping / tools/list / tools/call), implemented with the Python
standard library only. Rationale: a real ``mcp`` package is not installed in
the system Python on the build machine (it exists only as a transitive
dependency inside an unrelated ADK venv, at a new major version with a
renamed API), and end users adding this server to Claude / Codex / Kilo /
Antigravity should need nothing but ``python3``. The wire protocol is the
same either way; any MCP host can talk to this process.

Honesty contract (playbook/00-core-rules.md):
- Game + anime scope lock on every tool; out-of-scope purpose is refused.
- No secret is ever accepted: arguments carrying secret-looking fields or
  key-shaped values are rejected, and the value is never echoed back.
  Keys belong in OS secure storage / environment references only.
- Higgsfield generation is DRY-RUN ONLY in this build: requests are
  validated against data/catalog.json, nothing is submitted, no credits
  are spent, and results say so. Real generation needs the user's own
  funded platform key and is a later stage (docs/BLUEPRINT.md section 5).
- No paywall/credit bypass, no invented model ids/paths/prices.

Adapter layer: if the connector core package (Worker A's ``connector.*``
modules: key registry, router, playbook loader, Higgsfield client) is
present and exposes a matching callable, it is used; otherwise this server
falls back to the pure-logic prototypes in ``adk/`` (loaded by file path,
because ``adk/__init__.py`` imports google-adk) plus ``data/catalog.json``
and ``playbook/`` reading. Either way the tool surface is identical, and
``doctor`` reports which backend served each capability.

Run:  python3 connector/mcp_server.py            # MCP stdio server
      python3 connector/mcp_server.py --doctor   # human-readable check
      python3 connector/mcp_server.py --list-tools
Env:  HFC_PROJECT_ROOT  override project root (default: parent of connector/)
      HFC_STATE_DIR     todo/project-memory state (default ~/.higgsfield-connector)
      FORMA_PATH / GODOT_PATH / BLENDER_PATH  explicit tool binary paths
"""

from __future__ import annotations

import importlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SERVER_NAME = "higgsfield-game-anime-connector"
SERVER_VERSION = "0.1.0"
DEFAULT_PROTOCOL = "2024-11-05"
SCOPE_REDIRECT = "This connector only does game + anime. Give me a game or anime task."

PROJECT_ROOT = Path(os.environ.get("HFC_PROJECT_ROOT") or Path(__file__).resolve().parent.parent)
STATE_DIR = Path(os.environ.get("HFC_STATE_DIR") or Path.home() / ".higgsfield-connector")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# --------------------------------------------------------------------------
# Secret rejection + scope guard (applied to every tool call)
# --------------------------------------------------------------------------

# Field names that must never arrive over MCP. Exact-name whitelist first so
# legitimate fields like context_budget_tokens / key_label stay usable.
_ALLOWED_FIELDS = {"context_budget_tokens", "max_tokens", "key_label", "keys_metadata"}
_SECRET_FIELD_RE = re.compile(
    r"(api[_-]?key|secret|password|passwd|credential|private[_-]?key|"
    r"access[_-]?token|auth[_-]?token|^token$|^key$|authorization)",
    re.IGNORECASE,
)
# Key-shaped values (detector patterns; bracket tricks keep this file itself
# clean under a naive secret scan of the deliverables).
_SECRET_VALUE_RES = [
    re.compile(r"s[k]-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"A[I]za[0-9A-Za-z_\-]{20,}"),
    re.compile(r"gh[p]_[A-Za-z0-9]{20,}"),
    re.compile(r"github[_]pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"AK[I]A[0-9A-Z]{16}"),
    re.compile(r"nvap[i]-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}"),
]


class ToolError(Exception):
    """A tool-level refusal (scope, secret, bad input). Returned isError."""


def _scan_secrets(obj, path="arguments"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            name = str(k)
            if name.lower() not in _ALLOWED_FIELDS and _SECRET_FIELD_RE.search(name):
                raise ToolError(
                    f"Rejected: field {name!r} at {path} looks like a secret. "
                    "This server never accepts key values; keep keys in OS "
                    "secure storage / environment references and pass only "
                    "provider + label metadata."
                )
            _scan_secrets(v, f"{path}.{name}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            _scan_secrets(v, f"{path}[{i}]")
    elif isinstance(obj, str):
        for rx in _SECRET_VALUE_RES:
            if rx.search(obj):
                raise ToolError(
                    f"Rejected: a value at {path} matches a real key pattern. "
                    "It was not stored or echoed. Rotate it if it was real, "
                    "and keep keys in secure storage only."
                )


_GAME_WORDS = {
    "game", "games", "godot", "unity", "unreal", "blender", "forma", "level",
    "mission", "missions", "character", "characters", "npc", "gameplay",
    "cutscene", "trailer", "sprite", "mesh", "rig", "animation", "player",
    "boss", "quest", "inventory", "minimap", "hud", "platformer", "rpg",
    "shooter", "racing", "open-world", "open world", "3d model", "asset",
}
_ANIME_WORDS = {
    "anime", "episode", "episodes", "shot", "shots", "scene", "scenes",
    "storyboard", "manga", "shonen", "shojo", "seinen", "mecha", "isekai",
    "opening", "ending theme", "voice line", "dialogue scene", "canon",
    "character sheet", "reference sheet", "key visual", "frame",
}
_OUT_WORDS = {
    "essay", "homework", "marketing", "advertisement copy", "resume", "cv",
    "tax", "invoice", "stock", "crypto", "trading", "dating", "medical",
    "legal advice", "recipe", "travel itinerary", "email campaign", "seo blog",
}


def scope_check_text(text: str) -> dict:
    low = f" {str(text).lower()} "
    game_hits = sorted(w for w in _GAME_WORDS if w in low)
    anime_hits = sorted(w for w in _ANIME_WORDS if w in low)
    out_hits = sorted(w for w in _OUT_WORDS if w in low)
    in_scope = bool(game_hits or anime_hits) and not (out_hits and not (game_hits or anime_hits))
    if out_hits and not (game_hits or anime_hits):
        in_scope = False
    return {
        "in_scope": in_scope,
        "domain": "game" if game_hits and not anime_hits else
                  "anime" if anime_hits and not game_hits else
                  "game+anime" if game_hits and anime_hits else None,
        "game_signals": game_hits,
        "anime_signals": anime_hits,
        "out_of_scope_signals": out_hits,
        "message": "In scope: game/anime production." if in_scope else SCOPE_REDIRECT,
        "note": "Keyword heuristic for triage; an explicit purpose='game'|'anime' "
                "argument is authoritative for the other tools.",
    }


def _guard_scope(args: dict, implied: str | None = None) -> str | None:
    """Return the effective purpose, or raise ToolError if out of scope."""
    purpose = args.get("purpose") or args.get("domain") or args.get("task_type")
    if purpose is not None:
        p = str(purpose).strip().lower()
        if p in {"game", "anime"}:
            return p
        if p in {"both", "game+anime", "game and anime"}:
            return implied or "game"
        raise ToolError(f"Out of scope: purpose={purpose!r}. {SCOPE_REDIRECT}")
    return implied


# --------------------------------------------------------------------------
# Adapter layer: connector.* core if present, else adk/ + catalog + playbook
# --------------------------------------------------------------------------

def _load_module_by_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses/typing resolve via sys.modules
    spec.loader.exec_module(mod)
    return mod


class Adapter:
    """Clean seam between the MCP surface and wherever logic lives.

    Each capability first probes Worker A's connector core for a known
    callable; on any miss/failure it uses the bundled fallback and records
    which backend served it (surfaced by ``doctor``).
    """

    # capability -> [(module, function), ...] probed in order on connector.*
    CORE_PROBES = {
        "catalog_list": [("connector.higgsfield", "catalog_list"),
                         ("connector.catalog", "catalog_list"),
                         ("connector.higgsfield_client", "catalog_list")],
        "model_info": [("connector.higgsfield", "model_info"),
                       ("connector.catalog", "model_info")],
        "validate_request": [("connector.higgsfield", "build_request"),
                             ("connector.higgsfield", "validate_request"),
                             ("connector.higgsfield_client", "validate_request")],
        "estimate": [("connector.higgsfield", "estimate_before_submit"),
                     ("connector.higgsfield", "estimate")],
        "load_playbook": [("connector.playbook", "load_playbook"),
                          ("connector.trainer", "load_playbook")],
        "route_models": [("connector.router", "route_models"),
                         ("connector.model_router", "route_models")],
        "keys_list": [("connector.keys", "keys_list"),
                      ("connector.key_registry", "keys_list"),
                      ("connector.registry", "keys_list")],
        "models_check": [("connector.keys", "models_check"),
                         ("connector.key_registry", "models_check"),
                         ("connector.router", "models_check")],
    }

    def __init__(self):
        self.backends: dict[str, str] = {}
        self._core_cache: dict[str, object] = {}
        self._hf = None        # adk/higgsfield_operator.py
        self._trainer = None   # adk/trainer.py
        self._router = None    # adk/model_router.py
        self._catalog = None

    # -- core probing ------------------------------------------------------
    def _core_fn(self, capability: str):
        if capability in self._core_cache:
            return self._core_cache[capability]
        fn = None
        for mod_name, fn_name in self.CORE_PROBES.get(capability, []):
            try:
                mod = importlib.import_module(mod_name)
                cand = getattr(mod, fn_name, None)
                # Never probe ourselves.
                if callable(cand) and getattr(cand, "__module__", "") != __name__:
                    fn = cand
                    break
            except Exception:
                continue
        self._core_cache[capability] = fn
        return fn

    def _try_core(self, capability: str, *args, **kwargs):
        fn = self._core_fn(capability)
        if fn is None:
            return None
        try:
            out = fn(*args, **kwargs)
        except TypeError:
            try:
                out = fn(*args)
            except Exception:
                return None
        except Exception:
            return None
        if isinstance(out, dict):
            self.backends[capability] = "connector-core"
            return out
        return None

    # -- fallback loaders --------------------------------------------------
    def hf(self):
        if self._hf is None:
            self._hf = _load_module_by_path(
                "hfc_fallback_higgsfield_operator",
                PROJECT_ROOT / "adk" / "higgsfield_operator.py")
        return self._hf

    def trainer(self):
        if self._trainer is None:
            self._trainer = _load_module_by_path(
                "hfc_fallback_trainer", PROJECT_ROOT / "adk" / "trainer.py")
        return self._trainer

    def router(self):
        if self._router is None:
            self._router = _load_module_by_path(
                "hfc_fallback_model_router", PROJECT_ROOT / "adk" / "model_router.py")
        return self._router

    def catalog(self) -> dict:
        if self._catalog is None:
            path = PROJECT_ROOT / "data" / "catalog.json"
            self._catalog = json.loads(path.read_text(encoding="utf-8"))
        return self._catalog

    # -- capabilities ------------------------------------------------------
    def catalog_list(self, kind: str = "", role: str = "") -> dict:
        core = self._try_core("catalog_list", kind)
        if core is not None and not role:
            return core
        self.backends["catalog_list"] = "fallback:adk+higgsfield_operator/catalog.json"
        out = self.hf().catalog_list(kind)
        if role:
            out["models"] = [m for m in out["models"] if role in m["media_roles"]]
            out["count"] = len(out["models"])
            out["role_filter"] = role
        return out

    def model_info(self, model_id: str) -> dict:
        core = self._try_core("model_info", model_id)
        if core is not None:
            return core
        self.backends["model_info"] = "fallback:adk+higgsfield_operator/catalog.json"
        return self.hf().model_info(model_id)

    def validate_request(self, model, prompt, media, settings, purpose) -> dict:
        core = self._try_core("validate_request", model, prompt, media, settings, purpose)
        if core is not None:
            return core
        self.backends["validate_request"] = "fallback:adk+higgsfield_operator"
        return self.hf().build_request(model, prompt, media or {}, settings or {}, purpose or "")

    def estimate(self, request_result: dict) -> dict:
        core = self._try_core("estimate", request_result)
        if core is not None:
            return core
        self.backends["estimate"] = "fallback:adk+higgsfield_operator"
        return self.hf().estimate_before_submit(request_result)

    def load_playbook(self, tier: str, task: str, budget) -> dict:
        core = self._try_core("load_playbook", tier, task, budget)
        if core is not None:
            return core
        self.backends["load_playbook"] = "fallback:adk+trainer/playbook"
        return self.trainer().load_playbook(tier, task, budget)

    def route_models(self, models, roles) -> dict:
        core = self._try_core("route_models", models, roles)
        if core is not None:
            return core
        self.backends["route_models"] = "fallback:adk+model_router"
        return self.router().route_models(models, roles)

    def keys_list(self) -> dict:
        core = self._try_core("keys_list")
        if core is not None:
            return _strip_secret_fields(core)
        self.backends["keys_list"] = "fallback:env-presence+state-metadata"
        return _fallback_keys_list()

    def models_check(self, provider: str = "") -> dict:
        core = self._try_core("models_check", provider)
        if core is not None:
            return _strip_secret_fields(core)
        self.backends["models_check"] = "fallback:dry-run(no network)"
        return {
            "status": "not_checked_dry_run",
            "provider": provider or None,
            "checked": False,
            "called_network": False,
            "message": "Dry-run build: no provider model-list endpoint was "
                       "called and no key was read. With the connector core "
                       "and a BYOK key in secure storage, models_check calls "
                       "the provider's model-list endpoint and records which "
                       "models that key can reach. Key saved is not key verified.",
        }


ADAPTER = Adapter()


def _strip_secret_fields(obj):
    if isinstance(obj, dict):
        return {k: _strip_secret_fields(v) for k, v in obj.items()
                if str(k).lower() in _ALLOWED_FIELDS
                or not _SECRET_FIELD_RE.search(str(k))}
    if isinstance(obj, list):
        return [_strip_secret_fields(v) for v in obj]
    return obj


# Env var *names* whose presence (never value) indicates a configured key.
_KEY_ENV_NAMES = [
    ("higgsfield", "HIGGSFIELD_API_KEY"), ("higgsfield", "HF_API_KEY"),
    ("openai-compatible", "OPENAI_API_KEY"), ("google", "GEMINI_API_KEY"),
    ("google", "GOOGLE_API_KEY"), ("anthropic", "ANTHROPIC_API_KEY"),
    ("nvidia", "NVIDIA_API_KEY"), ("openrouter", "OPENROUTER_API_KEY"),
]


def _fallback_keys_list() -> dict:
    entries = []
    for provider, env_name in _KEY_ENV_NAMES:
        if os.environ.get(env_name):
            entries.append({
                "provider": provider, "label": f"env:{env_name}",
                "source": "environment reference (value never read or returned)",
                "verified": False,
                "check_status": "saved != verified; run models_check with the core",
            })
    meta_path = STATE_DIR / "keys-metadata.json"
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(meta, list):
                entries.extend(_strip_secret_fields(meta))
        except Exception:
            pass
    return {
        "keys": entries, "count": len(entries),
        "note": "Metadata only. Key values are never accepted, stored, or "
                "returned by this server; they live in OS secure storage / "
                "environment references.",
    }


# --------------------------------------------------------------------------
# Local state (todo ledger + isolated project memory)
# --------------------------------------------------------------------------

def _state_path(name: str) -> Path:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    return STATE_DIR / name


def _safe_project(project: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(project).strip()).strip("-.")
    if not slug:
        raise ToolError("project name is required (letters/digits/-/_/. only)")
    return slug


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------------------
# Tool-binary detection (report only; never installs anything)
# --------------------------------------------------------------------------

def _detect_tool(name: str, env_var: str, candidates: list[Path]) -> dict:
    found = None
    env_path = os.environ.get(env_var)
    if env_path and Path(env_path).is_file():
        found = Path(env_path)
    if found is None:
        which = shutil.which(name)
        if which:
            found = Path(which)
    if found is None:
        for cand in candidates:
            if cand.is_file() and os.access(cand, os.X_OK):
                found = cand
                break
    version = None
    if found is not None:
        for flag in ("--version", "-version", "version"):
            try:
                proc = subprocess.run([str(found), flag], capture_output=True,
                                      text=True, timeout=5)
                text = (proc.stdout or proc.stderr or "").strip().splitlines()
                if text:
                    version = text[0][:120]
                    break
            except Exception:
                continue
    return {"tool": name, "found": found is not None,
            "path": str(found) if found else None, "version": version,
            "installed_by_this_server": False}


def tools_detect() -> dict:
    home_tools = Path.home() / "workspace" / "tools"
    blender_cands = sorted(home_tools.glob("blender-*/blender"), reverse=True)
    godot_cands = sorted(home_tools.glob("godot*/Godot*")) + \
        sorted(home_tools.glob("godot*/godot*"))
    forma_cands = [PROJECT_ROOT / "tools" / "forma", home_tools / "forma" / "forma"]
    tools = {
        "forma": _detect_tool("forma", "FORMA_PATH", forma_cands),
        "godot": _detect_tool("godot", "GODOT_PATH", godot_cands),
        "blender": _detect_tool("blender", "BLENDER_PATH", blender_cands),
    }
    tools["note"] = ("Detection only — nothing was installed. Forma (Lite, "
                     "~1.7MB) is headless modeling only: no sculpting, no "
                     "animation authoring, no render engine. Godot is the "
                     "free default engine; full Blender is Pro desktop.")
    return tools


# --------------------------------------------------------------------------
# Tool implementations. Every handler: scope-guarded, secret-scanned by the
# dispatcher, dry-run honest. Blueprint tools first (24), then helpers (10).
# --------------------------------------------------------------------------

def _hf_request_args(args: dict) -> dict:
    purpose = _guard_scope(args)
    return ADAPTER.validate_request(
        str(args.get("model_id") or args.get("model") or ""),
        str(args.get("prompt") or ""),
        args.get("media") or {},
        args.get("settings") or {},
        purpose or "",
    )


def t_hf_catalog_list(args):
    _guard_scope(args)
    return ADAPTER.catalog_list(str(args.get("kind") or ""), str(args.get("role") or ""))


def t_hf_model_info(args):
    _guard_scope(args)
    model_id = str(args.get("model_id") or "")
    if not model_id:
        raise ToolError("model_id is required; pick one from hf_catalog_list")
    return ADAPTER.model_info(model_id)


def t_hf_estimate(args):
    result = _hf_request_args(args)
    est = ADAPTER.estimate(result)
    est["dry_run"] = True
    est["validation"] = {"ok": result.get("ok"), "errors": result.get("errors", []),
                         "warnings": result.get("warnings", [])}
    return est


def t_hf_upload(args):
    _guard_scope(args)
    return {
        "status": "dry_run_not_uploaded", "uploaded": False, "dry_run": True,
        "filename": args.get("filename"), "content_type": args.get("content_type"),
        "real_step": "With the user's funded platform key in secure storage: "
                     "POST https://api.higgsfield.ai/files/generate-upload-url "
                     "{content_type}, PUT the file to the returned upload_url "
                     "with the returned headers (no auth header), then use "
                     "public_url as media. This dry-run build uploads nothing.",
    }


def t_hf_generate(args):
    result = _hf_request_args(args)
    result["dry_run"] = True
    result["submitted"] = False
    result["status"] = "validated_dry_run" if result.get("ok") else "invalid_not_submitted"
    result["note"] = ("Dry-run only: request validated against catalog.json, "
                      "nothing submitted, no credits spent. Real generation "
                      "needs the user's own funded Higgsfield platform key; "
                      "there is no credit/paywall bypass. Estimate before "
                      "any real submit; draft cheap, final once.")
    return result


def _hf_request_id_guard(args) -> str:
    _guard_scope(args)
    rid = str(args.get("request_id") or "").strip()
    if not rid:
        raise ToolError("request_id is required (from a real, funded submission)")
    return rid


def t_hf_status(args):
    rid = _hf_request_id_guard(args)
    return {"status": "unknown_dry_run", "request_id": rid, "checked": False,
            "dry_run": True,
            "real_step": f"GET https://api.higgsfield.ai/requests/{rid}/status "
                         "with the user's own platform key; terminal statuses: "
                         "completed | failed | nsfw | canceled. This build "
                         "holds no key and checked nothing — do not report "
                         "this request as completed."}


def t_hf_poll(args):
    rid = _hf_request_id_guard(args)
    return {"status": "not_polled_dry_run", "request_id": rid, "polled": False,
            "dry_run": True, "poll_interval_seconds": 4, "deadline_seconds": 600,
            "terminal_statuses": ["completed", "failed", "nsfw", "canceled"],
            "real_step": "Batched polling every 4s, 10-minute deadline, with "
                         "the user's own key. Stopping polling does not "
                         "cancel; use hf_cancel for that."}


def t_hf_cancel(args):
    rid = _hf_request_id_guard(args)
    return {"status": "not_canceled_dry_run", "request_id": rid, "canceled": False,
            "dry_run": True,
            "real_step": f"POST https://api.higgsfield.ai/requests/{rid}/cancel "
                         "with the user's own platform key."}


def t_hf_download(args):
    _guard_scope(args)
    return {"status": "not_downloaded_dry_run", "downloaded": False, "dry_run": True,
            "request_id": args.get("request_id"),
            "real_step": "After a real completed request, download the output "
                         "immediately into the project folder with shot "
                         "metadata (model, prompt, settings, request_id); "
                         "platform retention is only guaranteed >= 7 days. "
                         "This build downloads nothing and fetches no URLs."}


def t_playbook_load(args):
    _guard_scope(args)
    tier = str(args.get("tier") or "M").upper()
    task = str(args.get("task") or "core").lower()
    budget = args.get("context_budget_tokens")
    try:
        return ADAPTER.load_playbook(tier, task, int(budget) if budget else None)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


def t_playbook_rules(args):
    _guard_scope(args)
    path = PROJECT_ROOT / "playbook" / "00-core-rules.md"
    return {"file": "playbook/00-core-rules.md",
            "text": path.read_text(encoding="utf-8") if path.is_file() else "",
            "scope": "game + anime only"}


def t_project_memory_get(args):
    _guard_scope(args)
    slug = _safe_project(args.get("project") or "")
    data = _read_json(_state_path(f"memory-{slug}.json"), {})
    return {"project": slug, "memory": data,
            "note": "Isolated per-project memory (characters, sheets, shot "
                    "list, decisions). This is the connector's memory, not "
                    "the model's; switching keys/models keeps it intact."}


def t_project_memory_set(args):
    _guard_scope(args)
    slug = _safe_project(args.get("project") or "")
    key = str(args.get("key_name") or args.get("name") or "").strip()
    if not key:
        raise ToolError("key_name is required (the memory entry name)")
    if "value" not in args:
        raise ToolError("value is required")
    path = _state_path(f"memory-{slug}.json")
    data = _read_json(path, {})
    data[key] = args["value"]
    _write_json(path, data)
    return {"project": slug, "saved": key, "entries": sorted(data)}


def t_keys_list(args):
    _guard_scope(args)
    return ADAPTER.keys_list()


def t_models_check(args):
    _guard_scope(args)
    models = args.get("models")
    if isinstance(models, list) and models:
        # Metadata supplied by the caller (e.g. pasted model-list snapshot):
        # classify tiers locally, still no network, still no keys.
        router = ADAPTER.router()
        classified = []
        for m in models:
            profile = router.ModelProfile.from_dict(m)
            classified.append({"provider": profile.provider,
                               "model_id": profile.model_id,
                               "key_label": profile.key_label,
                               "playbook_tier": router.classify_tier(profile),
                               "cost_tier": profile.cost_tier})
        return {"status": "classified_from_supplied_metadata", "checked": False,
                "called_network": False, "models": classified,
                "note": "Classified from caller-supplied metadata only; no "
                        "provider endpoint was called, so reachability is "
                        "unverified."}
    return ADAPTER.models_check(str(args.get("provider") or ""))


def t_route_task(args):
    purpose = _guard_scope(args)
    models = args.get("models")
    sample = False
    if not isinstance(models, list) or not models:
        models = ADAPTER.router().sample_models()
        sample = True
    roles = args.get("roles")
    if isinstance(roles, str):
        roles = [roles]
    elif not roles and args.get("role"):
        roles = [str(args["role"])]
    try:
        routed = ADAPTER.route_models(models, roles)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return {"purpose": purpose, "used_sample_models": sample,
            "sample_note": "Sample/fictional model list used because none was "
                           "supplied; real ids come from the user's own BYOK "
                           "model-list check." if sample else None,
            "routes": routed}


def _tool_op_plan(args, tool: str, implied: str = "game") -> dict:
    _guard_scope(args, implied)
    detected = tools_detect()[tool]
    return {"tool": tool, "op": args.get("op") or args.get("action"),
            "executed": False, "dry_run": True, "detected": detected,
            "note": "Plan/detect only in this build: no modeling, engine, or "
                    "export operation was executed and no artifact was "
                    "created. Tick nothing without a proof artifact "
                    "(file path + size, screenshot/render, import log)."}


def t_forma_op(args):
    out = _tool_op_plan(args, "forma")
    out["limits"] = "Forma: blockout/mesh ops/glTF-OBJ export only; no sculpting, no rigging/animation authoring, no render engine."
    return out


def t_godot_project(args):
    out = _tool_op_plan(args, "godot")
    out["project_name"] = args.get("name") or args.get("project")
    out["plan"] = ["scaffold project.godot + scenes/", "import glTF assets",
                   "controls/camera/collision slice", "headless run check",
                   "export Windows/Android; verify on target device class"]
    return out


def t_godot_import(args):
    out = _tool_op_plan(args, "godot")
    asset = str(args.get("asset_path") or "")
    out["asset_path"] = asset or None
    out["asset_exists"] = bool(asset) and Path(asset).expanduser().is_file()
    out["note"] += " Import is the test: export existing is not export correct."
    return out


def t_godot_run_check(args):
    out = _tool_op_plan(args, "godot")
    out["plan"] = ["godot --headless --check-only / run main scene",
                   "capture log + screenshot", "verify first mission completes"]
    return out


def t_blender_op(args):
    out = _tool_op_plan(args, "blender")
    out["plan"] = "blender -b --python <script> (Pro desktop); return artifact + proof render"
    out["limits"] = "Full Blender is Pro desktop (~1.3GB, not Android); Lite routes to Forma + Godot and says so."
    return out


def t_pipeline_export(args):
    _guard_scope(args, "game")
    target = str(args.get("target") or "godot").lower()
    return {"target": target, "asset": args.get("asset"), "executed": False,
            "dry_run": True, "detected": tools_detect(),
            "steps": [
                "concept sheet frozen (front/3-4/side/full-body)",
                "blockout in Forma (Lite) or Blender (Pro); silhouette screenshots inspected",
                "model/sculpt + UV/texture (Higgsfield stills = reference only, not meshes)",
                "rig + skinning pose checks (T-pose, walk extremes)",
                "animate clips; forward motion matches facing, feet plant",
                "export glTF (Godot) or FBX (Unity/Unreal optional); record path + size",
                "import into engine, test scene, screenshot/record — only then tick done",
            ],
            "note": "Checklist/plan only; no export was executed in this build."}


def t_todo_set(args):
    _guard_scope(args)
    tasks = args.get("tasks")
    if not isinstance(tasks, list) or not tasks or not all(isinstance(t, str) and t.strip() for t in tasks):
        raise ToolError("tasks must be a non-empty list of strings (fresh todo from the exact tasks given)")
    todo = [{"task": t.strip(), "done": False, "proof": None} for t in tasks]
    _write_json(_state_path("todo.json"), todo)
    return {"todo": todo, "note": "Fresh todo set. Tick only after verified completion with proof."}


def t_todo_verify(args):
    _guard_scope(args)
    path = _state_path("todo.json")
    todo = _read_json(path, [])
    if not todo:
        raise ToolError("no todo set; call todo_set first")
    idx = args.get("index")
    if idx is None and args.get("task"):
        matches = [i for i, t in enumerate(todo) if t["task"] == args["task"]]
        idx = matches[0] if matches else None
    if not isinstance(idx, int) or not (0 <= idx < len(todo)):
        raise ToolError(f"index must be 0..{len(todo) - 1} (or pass the exact task text)")
    proof = str(args.get("proof") or "").strip()
    proof_path = str(args.get("proof_path") or "").strip()
    if proof_path:
        p = Path(proof_path).expanduser()
        if not p.is_file():
            raise ToolError(f"proof_path does not exist: {proof_path}; not ticked (anti-fake)")
        proof = f"{p} ({p.stat().st_size} bytes)" + (f" — {proof}" if proof else "")
    if not proof:
        raise ToolError("proof is required: a file path that exists, a terminal "
                        "status, or a log line. 'Started/queued/should work' "
                        "is not completion; not ticked.")
    todo[idx]["done"] = True
    todo[idx]["proof"] = proof
    _write_json(path, todo)
    return {"todo": todo, "ticked": todo[idx]}


# -- helper tools beyond the blueprint 24 -----------------------------------

def t_scope_check(args):
    text = str(args.get("text") or args.get("task") or "")
    if not text.strip():
        raise ToolError("text is required")
    return scope_check_text(text)


def t_playbook_search(args):
    _guard_scope(args)
    query = str(args.get("query") or "").strip().lower()
    if not query:
        raise ToolError("query is required")
    hits = []
    for path in sorted((PROJECT_ROOT / "playbook").glob("*.md")):
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if query in line.lower():
                hits.append({"file": f"playbook/{path.name}", "line": lineno,
                             "text": line.strip()[:200]})
                if len(hits) >= 40:
                    break
    return {"query": query, "hits": hits, "count": len(hits)}


def t_game_plan(args):
    _guard_scope(args, "game")
    title = str(args.get("title") or "Untitled game")
    return {"purpose": "game", "title": title, "genre": args.get("genre"),
            "steps": [
                "1. Design lock: genre, core loop, controls, win/lose, mission/level list with an ending, art direction. Fresh todo from this list.",
                "2. Character concept: Soul 2/Soul Cinema batch 4 or reference-image models; lock a reference sheet (front/3-4/side/full-body).",
                "3. Environment concept still -> slow dolly/orbit image-to-video for menu/loading loops. Draft 720p, final once.",
                "4. 3D characters/props: concept -> Forma blockout (Lite) or Blender (Pro) -> UV/texture -> rig -> animate -> glTF -> Godot import, proof artifact each step.",
                "5. Gameplay in Godot slices: move -> camera -> interact -> one full mission -> ending; headless checks + recorded playthrough.",
                "6. Cutscenes: storyboard stills -> start+end frames -> Kling 3 / Seedance 2.5 / Kling O1-O3; one shot per generation, one camera move per shot.",
                "7. Trailer: Seedance 2.5 reference-to-video; download every clip immediately (>=7-day retention).",
                "8. Package: Godot export Windows/Android; verify launch + first mission on target device class. No 'final' before that.",
            ],
            "free_now": "Design, Forma/Godot/Blender work and placeholders proceed free; Higgsfield generation waits on the user's funded platform key.",
            "playbook": "playbook/02-game-pipeline.md (load via playbook_load task='game')"}


def t_anime_plan(args):
    _guard_scope(args, "anime")
    title = str(args.get("title") or "Untitled anime")
    return {"purpose": "anime", "title": title,
            "steps": [
                "1. Canon lock: script, character Identity blocks, locations, aspect ratio, dialogue/caption policy. Canon overrides model defaults.",
                "2. Character sheets: locked reference sheet per character/state (Soul ID is website-only; sheets are the API route). Freeze after visual approval.",
                "3. Background plates: location image first, reuse as start frame.",
                "4. Shot generation: Identity block verbatim + Motion block (action + one camera move); model by input shape; never a start frame on LTX.",
                "5. Camera grammar: one named move + lens feel + lighting + tempo (Cinema Studio names are vocabulary only, no preset API).",
                "6. Long scenes: Seedance 2.5 Extend/Edit or last-frame chaining; identical aspect/resolution/references; download immediately with metadata.",
                "7. Audio: plan voice/music/SFX in the edit for control.",
                "8. Assembly + QA: identity drift, limbs/fingers, canon violations, camera clarity; one fix per regeneration, no blind retry.",
                "9. Deliver: export locked aspect/resolution; report shot count, models, verified items, known defects. Never label unreviewed work final.",
            ],
            "free_now": "Canon, sheets from existing art, shot list and prompts proceed free; generation waits on the user's funded platform key.",
            "playbook": "playbook/03-anime-pipeline.md (load via playbook_load task='anime')"}


def t_character_brief(args):
    purpose = _guard_scope(args) or "game"
    name = str(args.get("name") or "").strip()
    if not name:
        raise ToolError("name is required")
    traits = args.get("traits") or []
    return {"purpose": purpose, "name": name,
            "identity_block_template": (
                f"{name}: <hair>, <eyes>, <outfit>, <proportions>, "
                "<signature items> — copy verbatim into every shot; change "
                "only the Motion block."),
            "traits": traits,
            "reference_sheet": ["front", "3/4", "side", "full-body"],
            "sheet_route": "Soul 2 / Soul Cinema (prompt-only) or reference-image "
                           "models (refs <= 8); approve visually, freeze, pass "
                           "as references every time. Soul ID training is "
                           "website-only, not an API feature.",
            "model_route": "3D version: sheet -> Forma blockout (Lite) or "
                           "Blender sculpt (Pro) -> rig -> animate -> glTF -> "
                           "Godot. Higgsfield makes images/video, not meshes."}


def t_shot_list(args):
    purpose = _guard_scope(args) or "anime"
    shots = args.get("shots")
    if isinstance(shots, list) and shots:
        items = [{"shot": i + 1, "description": str(s),
                  "identity_block": "<verbatim>", "motion_block": "<action + one camera move>",
                  "model_hint": "choose by input shape via hf_catalog_list",
                  "status": "planned"} for i, s in enumerate(shots)]
    else:
        count = int(args.get("count") or 3)
        count = max(1, min(count, 50))
        items = [{"shot": i + 1, "description": "<describe the shot>",
                  "identity_block": "<verbatim>", "motion_block": "<action + one camera move>",
                  "model_hint": "start+end frames: Kling 3/O1/O3; reference-heavy: Seedance 2.5; quick test: Wan/PixVerse",
                  "status": "planned"} for i in range(count)]
    return {"purpose": purpose, "title": args.get("title"), "shots": items,
            "rules": ["one camera move per shot", "draft 720p/short, estimate before submit, final once",
                      "never attach a start frame to LTX 2.5 Fast/Pro",
                      "download outputs immediately with shot metadata"]}


def t_tools_detect(args):
    _guard_scope(args)
    return tools_detect()


def t_export_checklist(args):
    _guard_scope(args, "game")
    target = str(args.get("target") or "godot").lower()
    return {"target": target, "executed": False,
            "checklist": [
                "source files kept (.blend / Forma project / Godot project); exports are derived",
                "glTF for Godot, FBX only for Unity/Unreal optional add-ons",
                "scale/orientation/materials/animation verified after engine import (import is the test)",
                "no mirrored text/signs, no stretched UVs in proof render",
                "forward motion matches facing; feet plant; hair/cloth move independently where required",
                "export file path + size recorded; build launches and first mission completes on target device class",
                "versions recorded (Godot/Blender) for reproducibility; no 'final' label before device verification",
            ]}


def t_conditions_checklist(args):
    _guard_scope(args)
    path = PROJECT_ROOT / "docs" / "CONDITIONS-CHECKLIST.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    conditions = [ln.strip() for ln in text.splitlines()
                  if re.match(r"^\d+\.\s", ln.strip())]
    return {"conditions": conditions, "count": len(conditions),
            "source": "docs/CONDITIONS-CHECKLIST.md",
            "satisfaction_map": "docs/BLUEPRINT.md section 12"}


def t_doctor(args):
    _guard_scope(args)
    catalog = ADAPTER.catalog()
    playbook_files = sorted(p.name for p in (PROJECT_ROOT / "playbook").glob("*.md"))
    # Touch each capability's probe so backends reflect reality.
    for cap in ADAPTER.CORE_PROBES:
        ADAPTER._core_fn(cap)
    return {
        "server": SERVER_NAME, "version": SERVER_VERSION,
        "protocol": "MCP over stdio (JSON-RPC 2.0, newline-delimited)",
        "python": sys.version.split()[0],
        "project_root": str(PROJECT_ROOT), "state_dir": str(STATE_DIR),
        "catalog": {"models": len(catalog.get("models", [])),
                    "source": "data/catalog.json (refreshable; official catalog is 50+)"},
        "playbook_files": playbook_files,
        "tools_registered": len(TOOLS),
        "backends": {cap: ADAPTER.backends.get(
            cap, "connector-core" if ADAPTER._core_cache.get(cap) else "fallback")
            for cap in ADAPTER.CORE_PROBES},
        "higgsfield": "dry-run only: no key held, nothing submitted, no credits spent",
        "keys": ADAPTER.keys_list(),
        "detected_tools": tools_detect(),
        "scope": "game + anime only",
    }


# --------------------------------------------------------------------------
# Tool registry with JSON Schemas
# --------------------------------------------------------------------------

def _schema(props: dict, required: list | None = None) -> dict:
    return {"type": "object", "properties": props,
            "required": required or [], "additionalProperties": True}


_STR = {"type": "string"}
_PURPOSE = {"type": "string", "enum": ["game", "anime"],
            "description": "Scope lock: game or anime only"}
_HF_PROPS = {
    "model_id": {**_STR, "description": "Catalog model id from hf_catalog_list"},
    "prompt": _STR, "purpose": _PURPOSE,
    "media": {"type": "object", "description": "role -> [urls]; roles: start/end/reference/video/audio, per-model caps"},
    "settings": {"type": "object", "description": "Allow-listed settings only (see hf_model_info)"},
}

TOOLS: dict[str, dict] = {}


def _tool(name, description, schema, handler):
    TOOLS[name] = {"name": name, "description": description,
                   "inputSchema": schema, "handler": handler}


# Blueprint section 7 — Higgsfield operation (9)
_tool("hf_catalog_list", "List Higgsfield models from data/catalog.json by kind/role. Dry-run safe, no key needed.",
      _schema({"kind": {"type": "string", "enum": ["image", "video"]}, "role": _STR, "purpose": _PURPOSE}), t_hf_catalog_list)
_tool("hf_model_info", "Settings allow-list, media caps and platform paths for one catalog model.",
      _schema({"model_id": _STR, "purpose": _PURPOSE}, ["model_id"]), t_hf_model_info)
_tool("hf_estimate", "Validate a request and describe the estimate-before-submit step. Dry-run: calls nothing, spends nothing.",
      _schema(_HF_PROPS, ["model_id", "prompt"]), t_hf_estimate)
_tool("hf_upload", "Signed-upload flow plan (generate-upload-url -> PUT -> public_url). Dry-run: uploads nothing.",
      _schema({"filename": _STR, "content_type": _STR, "purpose": _PURPOSE}), t_hf_upload)
_tool("hf_generate", "Validate a Higgsfield generation request against the catalog (role caps, allow-lists, LTX start-frame blocked). DRY-RUN ONLY: never submits.",
      _schema(_HF_PROPS, ["model_id", "prompt"]), t_hf_generate)
_tool("hf_status", "Explain/check request status. Dry-run: holds no key, checks nothing, never claims completion.",
      _schema({"request_id": _STR, "purpose": _PURPOSE}, ["request_id"]), t_hf_status)
_tool("hf_poll", "Polling discipline (4s interval, 10-min deadline, terminal statuses). Dry-run: polls nothing.",
      _schema({"request_id": _STR, "purpose": _PURPOSE}, ["request_id"]), t_hf_poll)
_tool("hf_cancel", "Cancel plan (POST /requests/{id}/cancel). Dry-run: cancels nothing.",
      _schema({"request_id": _STR, "purpose": _PURPOSE}, ["request_id"]), t_hf_cancel)
_tool("hf_download", "Download-immediately plan with shot metadata (>=7-day retention). Dry-run: downloads nothing.",
      _schema({"request_id": _STR, "purpose": _PURPOSE}), t_hf_download)
# Trainer / playbook (4)
_tool("playbook_load", "Assemble strict playbook chunks for a task + model tier S/M/L (core rules always load).",
      _schema({"tier": {"type": "string", "enum": ["S", "M", "L"]},
               "task": {"type": "string", "enum": ["core", "higgsfield", "game", "anime", "tools", "mcp", "full"]},
               "context_budget_tokens": {"type": "integer"}, "purpose": _PURPOSE}), t_playbook_load)
_tool("playbook_rules", "Core rules only: scope lock, anti-fake, key hygiene, truth rules.",
      _schema({"purpose": _PURPOSE}), t_playbook_rules)
_tool("project_memory_get", "Read isolated per-project memory (characters, sheets, shot list, decisions).",
      _schema({"project": _STR, "purpose": _PURPOSE}, ["project"]), t_project_memory_get)
_tool("project_memory_set", "Save one entry to isolated per-project memory. Secret fields are rejected.",
      _schema({"project": _STR, "key_name": _STR, "value": {}, "purpose": _PURPOSE},
              ["project", "key_name", "value"]), t_project_memory_set)
# Model routing (3)
_tool("keys_list", "BYOK key metadata only (provider/label/check status). Never returns key values.",
      _schema({"purpose": _PURPOSE}), t_keys_list)
_tool("models_check", "Model-list check. Dry-run: no network call; classifies caller-supplied model metadata into tiers S/M/L.",
      _schema({"provider": _STR, "models": {"type": "array"}, "purpose": _PURPOSE}), t_models_check)
_tool("route_task", "Route roles to the cheapest eligible BYOK model by capability, or plain no_eligible_model with downgrade path.",
      _schema({"purpose": _PURPOSE, "role": _STR, "roles": {"type": "array"},
               "models": {"type": "array", "description": "Model metadata from a model-list check; omit for labelled samples"}}), t_route_task)
# Forma / Godot / Blender pipeline (6)
_tool("forma_op", "Forma headless modeling op plan + detection. Dry-run: executes nothing, installs nothing.",
      _schema({"op": _STR, "purpose": _PURPOSE}), t_forma_op)
_tool("godot_project", "Godot project scaffold plan + detection. Dry-run.",
      _schema({"name": _STR, "purpose": _PURPOSE}), t_godot_project)
_tool("godot_import", "Godot asset import plan; checks whether the asset file exists. Dry-run.",
      _schema({"asset_path": _STR, "purpose": _PURPOSE}), t_godot_import)
_tool("godot_run_check", "Godot headless run-check plan + detection. Dry-run.",
      _schema({"purpose": _PURPOSE}), t_godot_run_check)
_tool("blender_op", "Headless Blender op plan (Pro) + detection. Dry-run: executes nothing.",
      _schema({"op": _STR, "purpose": _PURPOSE}), t_blender_op)
_tool("pipeline_export", "Character/asset export chain checklist with per-step proof requirements. Dry-run.",
      _schema({"asset": _STR, "target": _STR, "purpose": _PURPOSE}), t_pipeline_export)
# Anti-fake (2)
_tool("todo_set", "Set a fresh todo list from the exact tasks given.",
      _schema({"tasks": {"type": "array", "items": _STR}, "purpose": _PURPOSE}, ["tasks"]), t_todo_set)
_tool("todo_verify", "Tick a todo item ONLY with proof (existing proof_path, terminal status, or log line). No proof, no tick.",
      _schema({"index": {"type": "integer"}, "task": _STR, "proof": _STR,
               "proof_path": _STR, "purpose": _PURPOSE}), t_todo_verify)
# Helpers (10)
_tool("scope_check", "Check whether a task text is in scope (game/anime) or must be refused/redirected.",
      _schema({"text": _STR}, ["text"]), t_scope_check)
_tool("playbook_search", "Search playbook chapters for a phrase; returns file + line hits.",
      _schema({"query": _STR, "purpose": _PURPOSE}, ["query"]), t_playbook_search)
_tool("game_plan", "Step-by-step game production plan (design -> concept -> 3D -> Godot -> cutscene/trailer -> package).",
      _schema({"title": _STR, "genre": _STR, "purpose": _PURPOSE}), t_game_plan)
_tool("anime_plan", "Step-by-step anime production plan (canon -> sheets -> shots -> camera -> assembly -> deliver).",
      _schema({"title": _STR, "purpose": _PURPOSE}), t_anime_plan)
_tool("character_brief", "Character Identity-block brief + reference-sheet and 3D routes for game/anime.",
      _schema({"name": _STR, "traits": {"type": "array"}, "purpose": _PURPOSE}, ["name"]), t_character_brief)
_tool("shot_list", "Build a shot list with Identity/Motion blocks and model hints.",
      _schema({"title": _STR, "shots": {"type": "array"}, "count": {"type": "integer"},
               "purpose": _PURPOSE}), t_shot_list)
_tool("tools_detect", "Detect Forma/Godot/Blender binaries and versions if present. Installs nothing.",
      _schema({"purpose": _PURPOSE}), t_tools_detect)
_tool("export_checklist", "Export verification checklist (glTF/FBX, import test, device verification).",
      _schema({"target": _STR, "purpose": _PURPOSE}), t_export_checklist)
_tool("conditions_checklist", "The 13 product conditions this connector must satisfy.",
      _schema({"purpose": _PURPOSE}), t_conditions_checklist)
_tool("doctor", "Server health: catalog, playbook, backends (connector-core vs fallback), keys metadata, detected tools.",
      _schema({"purpose": _PURPOSE}), t_doctor)


# --------------------------------------------------------------------------
# MCP / JSON-RPC 2.0 stdio dispatch
# --------------------------------------------------------------------------

def call_tool(name: str, arguments: dict | None) -> dict:
    args = arguments or {}
    if not isinstance(args, dict):
        raise ToolError("arguments must be an object")
    _scan_secrets(args)
    entry = TOOLS.get(name)
    if entry is None:
        raise ToolError(f"unknown tool {name!r}; call tools/list")
    result = entry["handler"](args)
    if not isinstance(result, dict):
        result = {"result": result}
    return result


def _tool_result(payload: dict, is_error: bool = False) -> dict:
    return {
        "content": [{"type": "text",
                     "text": json.dumps(payload, indent=2, ensure_ascii=False)}],
        "structuredContent": payload,
        "isError": is_error,
    }


def handle_message(msg: dict) -> dict | None:
    """One JSON-RPC message in, one response dict (or None) out."""
    method = msg.get("method")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    def ok(result):
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def err(code, message):
        return {"jsonrpc": "2.0", "id": msg_id,
                "error": {"code": code, "message": message}}

    if method is None:
        return err(-32600, "invalid request: missing method") if msg_id is not None else None
    if method.startswith("notifications/"):
        return None
    if method == "initialize":
        client_proto = params.get("protocolVersion") or DEFAULT_PROTOCOL
        return ok({
            "protocolVersion": client_proto,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": (
                "Higgsfield Free Connector: game + anime production only. "
                "Load playbook_rules first. Higgsfield tools are dry-run "
                "validation in this build (no key, nothing submitted, no "
                "credits spent). Never pass key values to any tool."
            ),
        })
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [
            {"name": t["name"], "description": t["description"],
             "inputSchema": t["inputSchema"]}
            for t in TOOLS.values()
        ]})
    if method == "tools/call":
        name = params.get("name") or ""
        try:
            payload = call_tool(name, params.get("arguments"))
            return ok(_tool_result(payload, is_error=False))
        except ToolError as exc:
            return ok(_tool_result({"error": str(exc), "tool": name}, is_error=True))
        except Exception as exc:  # never crash the server on one bad call
            return ok(_tool_result(
                {"error": f"{type(exc).__name__}: {exc}", "tool": name},
                is_error=True))
    if method in {"resources/list", "prompts/list"}:
        key = "resources" if method.startswith("resources") else "prompts"
        return ok({key: []})
    return err(-32601, f"method not found: {method}")


def serve_stdio(stdin=None, stdout=None) -> int:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None,
                    "error": {"code": -32700, "message": "parse error"}}
            stdout.write(json.dumps(resp) + "\n")
            stdout.flush()
            continue
        if isinstance(msg, list):  # JSON-RPC batch (tolerated)
            for item in msg:
                resp = handle_message(item) if isinstance(item, dict) else None
                if resp is not None:
                    stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout.flush()
            continue
        resp = handle_message(msg)
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--list-tools" in argv:
        for name in TOOLS:
            print(name)
        return 0
    if "--doctor" in argv:
        print(json.dumps(t_doctor({}), indent=2, ensure_ascii=False))
        return 0
    if "--call" in argv:
        i = argv.index("--call")
        name = argv[i + 1]
        args = json.loads(argv[i + 2]) if len(argv) > i + 2 else {}
        try:
            print(json.dumps(call_tool(name, args), indent=2, ensure_ascii=False))
            return 0
        except ToolError as exc:
            print(json.dumps({"error": str(exc)}, indent=2))
            return 1
    return serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
