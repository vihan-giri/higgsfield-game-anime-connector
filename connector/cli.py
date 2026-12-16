"""Command line: ``python -m connector <subcommand>``.

Subcommands: doctor, keys (list/add-metadata/remove), models check,
route, playbook (load/index), higgsfield (dry-run/catalog/model-info),
scope check, and ``mcp serve`` — a clean hook that delegates to
``connector.mcp_server`` when that module is present (worker B) and
prints a plain not-installed message otherwise.

Everything here is stdlib-only, spends no money, and never prints a
secret value: keys are metadata (env var name / secure reference),
model checks need ``--mock`` or a user-set env var, and Higgsfield is
dry-run only from the CLI.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from pathlib import Path

from . import __version__
from .higgsfield import PLATFORM_KEY_ENV_VAR, HiggsfieldClient
from .keys import KeyRecord, KeyRegistry, resolve_secret
from .playbook import chunk_index, load_playbook
from .providers import check_record_models, get_adapter, mock_transport
from .router import models_from_registry, route_models, sample_models
from .scope import check_scope

PROJECT_ROOT = Path(__file__).resolve().parent.parent
_MOCK_VALUE = "fake-test-value"  # obviously fake; --mock only


def _emit(data, as_json: bool, human: str = "") -> None:
    if as_json or not human:
        print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    else:
        print(human)


def _registry(args) -> KeyRegistry:
    return KeyRegistry(getattr(args, "registry", None) or None)


# ---------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------

def cmd_doctor(args) -> int:
    registry = _registry(args)
    catalog_path = Path(args.catalog) if args.catalog else (
        PROJECT_ROOT / "data" / "catalog.json")
    playbook_dir = Path(args.playbook_dir) if args.playbook_dir else (
        PROJECT_ROOT / "playbook")
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    add("python", sys.version_info >= (3, 10),
        f"{sys.version.split()[0]} (stdlib-only core, no install needed)")
    catalog_count = 0
    if catalog_path.exists():
        try:
            catalog_count = len(json.loads(
                catalog_path.read_text(encoding="utf-8"))["models"])
        except (ValueError, KeyError, OSError) as exc:
            add("catalog", False, f"{catalog_path}: unreadable ({exc})")
    if catalog_count:
        add("catalog", True,
            f"{catalog_count} models in {catalog_path} "
            "(official catalog is 50+; refreshable data)")
    elif not any(c["check"] == "catalog" for c in checks):
        add("catalog", False, f"missing: {catalog_path}")

    chunks = []
    if playbook_dir.is_dir():
        try:
            chunks = chunk_index(playbook_dir)
        except OSError as exc:
            add("playbook", False, f"{playbook_dir}: {exc}")
    add("playbook", bool(chunks),
        f"{len(chunks)} chunks in {playbook_dir}" if chunks
        else f"no playbook chunks found in {playbook_dir}")

    try:
        records = registry.list()
        add("key registry", True,
            f"{len(records)} key(s) registered (metadata only) at "
            f"{registry.path}")
    except (ValueError, OSError) as exc:
        records = []
        add("key registry", False, f"{registry.path}: {exc}")

    try:
        importlib.import_module("connector.mcp_server")
        add("mcp server", True, "connector.mcp_server present")
    except ImportError:
        add("mcp server", False,
            "connector.mcp_server not installed yet (MCP packaging stage)")

    add("higgsfield platform key",
        bool(os.environ.get(PLATFORM_KEY_ENV_VAR)),
        f"env var {PLATFORM_KEY_ENV_VAR} "
        + ("is set (value never shown); generation still needs explicit "
           "allow + prepaid balance" if os.environ.get(PLATFORM_KEY_ENV_VAR)
           else "not set: Higgsfield runs in dry-run only, which is the "
                "expected free state. No paywall bypass exists."))

    data = {
        "connector_version": __version__,
        "scope": "game + anime only",
        "checks": checks,
        "limits": [
            "Free connector; Higgsfield generation needs the user's own "
            "funded id:secret key + credits (no bypass).",
            "Playbook guidance is not retraining: API model parameters/"
            "memory cannot be erased via a key.",
            "Lite = Forma + Godot; Pro desktop = full Blender. "
            "Higgsfield makes images/video, not 3D meshes.",
            "Keys are metadata only here; secret values live in env vars "
            "/ OS secure storage and are never printed.",
        ],
    }
    human = "\n".join(
        [f"Higgsfield Free Connector {__version__} — game + anime only", ""]
        + [f"[{'ok' if c['ok'] else '!!'}] {c['check']}: {c['detail']}"
           for c in checks]
        + ["", "Honest limits:"] + [f"- {line}" for line in data["limits"]]
    )
    _emit(data, args.json, human)
    # Doctor reports; missing optional pieces (MCP, platform key) are
    # expected states, not failures. Only broken core data fails.
    core_ok = all(c["ok"] for c in checks
                  if c["check"] in ("python", "catalog", "playbook",
                                    "key registry"))
    return 0 if core_ok else 1


# ---------------------------------------------------------------------
# keys
# ---------------------------------------------------------------------

def cmd_keys_list(args) -> int:
    records = _registry(args).list()
    data = {"count": len(records),
            "keys": [r.public_dict() for r in records],
            "note": "Metadata only. Secret values are never stored or shown."}
    human = "\n".join(
        [f"{len(records)} registered key(s) (metadata only):"]
        + [f"- {r.provider} / {r.label} [{r.purpose}, {r.cost_tier}] "
           f"source={r.public_dict()['secret_source']} "
           f"present={r.public_dict()['secret_present']} "
           f"models_cached={len(r.models_cache)}" for r in records]
    ) if records else ("No keys registered. Add metadata with: "
                       "python -m connector keys add-metadata --help")
    _emit(data, args.json, human)
    return 0


def cmd_keys_add(args) -> int:
    record = KeyRecord(
        provider=args.provider, label=args.label, env_var=args.env_var or "",
        secure_ref=args.secure_ref or "", purpose=args.purpose,
        base_url=args.base_url or "", cost_tier=args.cost_tier,
        capabilities=args.capability or [],
    )
    saved = _registry(args).add(record)
    data = {"added": saved.public_dict(),
            "note": "Metadata saved. Key saved != key verified: run "
                    "'models check' to see which models this key reaches. "
                    "Set the secret in the named env var outside the "
                    "connector; never paste it into files or chat."}
    _emit(data, args.json,
          f"Added {saved.provider} / {saved.label} "
          f"(source={saved.public_dict()['secret_source']}). "
          "Key saved != key verified; run models check.")
    return 0


def cmd_keys_remove(args) -> int:
    removed = _registry(args).remove(args.provider, args.label)
    _emit({"removed": removed, "provider": args.provider, "label": args.label},
          args.json,
          f"{'Removed' if removed else 'No such key'}: "
          f"{args.provider} / {args.label} (metadata only; the env var / "
          "secure-storage secret itself is untouched)")
    return 0 if removed else 1


# ---------------------------------------------------------------------
# models check
# ---------------------------------------------------------------------

def cmd_models_check(args) -> int:
    registry = _registry(args)
    records = registry.list()
    if args.provider or args.label:
        records = [r for r in records
                   if (not args.provider or r.provider == args.provider.lower())
                   and (not args.label or r.label == args.label)]
    if not records:
        if args.mock and args.provider:
            # Demo check with no registry entry: fictional models only.
            adapter = get_adapter(args.provider, args.base_url or "")
            result = adapter.check_models(
                secret=_MOCK_VALUE, transport=mock_transport(args.provider),
                base_url=args.base_url or "")
            result["mock"] = True
            result["note"] = "Mock check: fictional models, no network, no key."
            _emit(result, args.json,
                  f"[mock] {args.provider}: {result['message']} "
                  f"({[m['id'] for m in result['models']]})")
            return 0 if result["status"] == "ok" else 1
        _emit({"status": "error", "message":
               "no matching registered key. Add metadata first "
               "(keys add-metadata), or demo with: models check "
               "--mock --provider openai"},
              args.json)
        return 1

    results = []
    for record in records:
        if args.mock:
            result = check_record_models(
                record, secret=_MOCK_VALUE,
                transport=mock_transport(record.provider))
            result["mock"] = True
        else:
            try:
                secret = resolve_secret(record)
            except ValueError as exc:
                result = {"provider": record.provider,
                          "key_label": record.label, "status": "error",
                          "models": [], "model_count": 0,
                          "message": str(exc), "mock": False}
            else:
                result = check_record_models(record, secret=secret)
        results.append(result)
        if not args.no_save:
            registry.update_check(record.provider, record.label, result)
    data = {"checks": results,
            "note": "Model lists are re-checked, not assumed; a model "
                    "that disappears drops out of routing."}
    human = "\n".join(
        f"{'[mock] ' if r.get('mock') else ''}{r['provider']} / "
        f"{r.get('key_label', '')}: {r['status']} — {r['message']}"
        for r in results)
    _emit(data, args.json, human)
    return 0 if all(r["status"] in ("ok", "unverified") for r in results) else 1


# ---------------------------------------------------------------------
# route
# ---------------------------------------------------------------------

def cmd_route(args) -> int:
    if args.mock:
        models = sample_models()
        source = "mock sample models (fictional)"
    elif args.models_json:
        models = json.loads(Path(args.models_json).read_text(encoding="utf-8"))
        if isinstance(models, dict):
            models = models.get("models", [])
        source = args.models_json
    else:
        models = models_from_registry(_registry(args).list())
        source = "registry model caches (run models check first)"
    roles = [args.role] if args.role else None
    result = route_models(models, roles=roles)
    data = {"source": source, "model_count": len(models), "routes": result}
    lines = [f"Routing from {source} ({len(models)} model(s)):"]
    for role, assignment in result.items():
        if assignment["status"] == "assigned":
            lines.append(
                f"- {role}: {assignment['provider']}/{assignment['model_id']} "
                f"({assignment['cost_tier']}, tier "
                f"{assignment['playbook_tier']}) — {assignment['reason']}")
        else:
            lines.append(f"- {role}: {assignment['message']}")
    _emit(data, args.json, "\n".join(lines))
    return 0


# ---------------------------------------------------------------------
# playbook
# ---------------------------------------------------------------------

def cmd_playbook_load(args) -> int:
    result = load_playbook(tier=args.tier, task=args.task,
                           context_budget_tokens=args.budget,
                           playbook_dir=args.playbook_dir or None)
    if args.text and not args.json:
        print(result["text"])
        return 0
    data = {k: v for k, v in result.items() if k != "text"}
    if args.text:
        data["text"] = result["text"]
    human = "\n".join(
        [f"Tier {result['tier']} / task {result['task']}: "
         f"~{result['est_tokens_total']} tokens"
         + (f" (budget {result['context_budget_tokens']}"
            f"{', OVER BUDGET: core rules kept anyway' if result['over_budget'] else ''})"
            if result["context_budget_tokens"] is not None else ""),
         f"Included: {', '.join(result['included_chunks'])}"]
        + [f"Excluded: {c['id']} — {c['reason']}"
           for c in result["excluded_chunks"]]
        + [result["note"],
           "Use --text to print the assembled playbook, --json for data."]
    )
    _emit(data, args.json, human)
    return 0


def cmd_playbook_index(args) -> int:
    chunks = chunk_index(args.playbook_dir or None)
    human = "\n".join(
        f"- {c['id']} ({c['file']}, tiers {','.join(c['tiers'])}, "
        f"~{c['est_tokens']} tokens)" for c in chunks)
    _emit({"count": len(chunks), "chunks": chunks}, args.json, human)
    return 0


# ---------------------------------------------------------------------
# higgsfield
# ---------------------------------------------------------------------

def _parse_media(items) -> dict:
    media: dict[str, list[str]] = {}
    for item in items or []:
        role, sep, url = item.partition("=")
        if not sep or not role.strip() or not url.strip():
            raise ValueError(f"--media must be role=url, got {item!r}")
        media.setdefault(role.strip(), []).append(url.strip())
    return media


def _parse_settings(items) -> dict:
    settings = {}
    for item in items or []:
        key, sep, raw = item.partition("=")
        if not sep or not key.strip():
            raise ValueError(f"--setting must be key=value, got {item!r}")
        value: object = raw.strip()
        if value.lower() in ("true", "false"):
            value = value.lower() == "true"
        else:
            try:
                value = int(value)  # type: ignore[arg-type]
            except ValueError:
                try:
                    value = float(value)  # type: ignore[arg-type]
                except ValueError:
                    pass
        settings[key.strip()] = value
    return settings


def cmd_higgsfield_dry_run(args) -> int:
    client = HiggsfieldClient(catalog_path=args.catalog or None)
    result = client.dry_run(
        model=args.model, prompt=args.prompt,
        media=_parse_media(args.media), settings=_parse_settings(args.setting),
        purpose=args.purpose)
    if result["ok"]:
        req = result["request"]
        human = "\n".join([
            f"Dry-run OK: {req['name']} ({req['model']}, {req['kind']}, "
            f"purpose {req['purpose']})",
            f"Would submit: {req['submit']}",
            f"Settings: {req['settings']}",
            f"Media: {req['media'] or 'none'}",
            *[f"Warning: {w}" for w in result["warnings"]],
            f"Estimate: {result['estimate']['status']} — "
            f"{result['estimate'].get('real_step', '')}",
            result["note"],
        ])
    else:
        human = "\n".join(
            ["Dry-run rejected (nothing sent):"]
            + [f"- {e}" for e in result["errors"]]
            + [f"Warning: {w}" for w in result["warnings"]])
    _emit(result, args.json, human)
    return 0 if result["ok"] else 2


def cmd_higgsfield_catalog(args) -> int:
    client = HiggsfieldClient(catalog_path=args.catalog or None)
    result = client.catalog_list(kind=args.kind or "")
    human = "\n".join(
        [f"{result['count']} of {result['catalog_total']} catalog models"
         + (f" (kind={args.kind})" if args.kind else "") + ":"]
        + [f"- {m['id']} ({m['kind']}) media={m['media_roles'] or 'prompt-only'}"
           for m in result["models"]]
        + [result["note"]])
    _emit(result, args.json, human)
    return 0


def cmd_higgsfield_model_info(args) -> int:
    client = HiggsfieldClient(catalog_path=args.catalog or None)
    result = client.model_info(args.model)
    _emit(result, args.json,
          json.dumps(result, indent=2) if result["found"]
          else result["message"])
    return 0 if result["found"] else 2


# ---------------------------------------------------------------------
# scope / mcp hook
# ---------------------------------------------------------------------

def cmd_scope_check(args) -> int:
    result = check_scope(purpose=args.purpose, text=args.text or "")
    _emit(result, args.json,
          f"{'In scope' if result['ok'] else 'Out of scope'}: "
          f"{result['message'] or result['reason']}")
    return 0 if result["ok"] else 2


def cmd_mcp_serve(args) -> int:
    """Hook for worker B's connector.mcp_server; clean stub until then."""
    try:
        module = importlib.import_module("connector.mcp_server")
    except ImportError:
        print("MCP server not installed yet: connector.mcp_server is "
              "missing. The connector core (keys/models/route/playbook/"
              "higgsfield dry-run) works without it; MCP packaging for "
              "Claude and other agents is the next stage.")
        return 2
    for name in ("main", "serve", "run"):
        entry = getattr(module, name, None)
        if callable(entry):
            result = entry()
            return int(result) if isinstance(result, int) else 0
    print("connector.mcp_server is present but exposes no main()/serve()/run() "
          "entry point.")
    return 2


# ---------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="connector",
        description="Higgsfield Free Connector core — game + anime only. "
                    "BYOK keys (metadata only), model-list check, "
                    "capability routing, strict playbook, Higgsfield "
                    "dry-run. Free; generation needs the user's own "
                    "funded platform key (no bypass).")
    parser.add_argument("--version", action="version",
                        version=f"connector {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true",
                        help="print machine-readable JSON")
    common.add_argument("--registry", default="",
                        help="key registry JSON path (default: env "
                             "HIGGSFIELD_CONNECTOR_REGISTRY or "
                             "~/.config/higgsfield-connector/keys.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("doctor", parents=[common],
                       help="check catalog, playbook, registry, MCP, limits")
    p.add_argument("--catalog", default="")
    p.add_argument("--playbook-dir", default="")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("keys", help="BYOK key metadata registry")
    keys_sub = p.add_subparsers(dest="keys_command", required=True)
    pk = keys_sub.add_parser("list", parents=[common],
                             help="list registered key metadata (never secrets)")
    pk.set_defaults(func=cmd_keys_list)
    pk = keys_sub.add_parser(
        "add-metadata", parents=[common],
        help="register key METADATA only (env var name / secure ref)")
    pk.add_argument("--provider", required=True,
                    help="openai | gemini | nvidia | generic | higgsfield | <slug>")
    pk.add_argument("--label", required=True, help="human label for this key")
    pk.add_argument("--env-var", default="",
                    help="NAME of the env var holding the secret "
                         "(e.g. MY_PROVIDER_KEY); never the value")
    pk.add_argument("--secure-ref", default="",
                    help="secure-storage reference, e.g. keyring:my-key")
    pk.add_argument("--purpose", default="llm",
                    choices=["llm", "higgsfield", "engine"])
    pk.add_argument("--base-url", default="",
                    help="provider base URL (OpenAI-compatible providers)")
    pk.add_argument("--cost-tier", default="standard",
                    choices=["free", "cheap", "standard", "premium"])
    pk.add_argument("--capability", action="append", default=[],
                    help="capability tag for this key's models (repeatable): "
                         "code, reasoning, creative, prompt_writing")
    pk.set_defaults(func=cmd_keys_add)
    pk = keys_sub.add_parser("remove", parents=[common],
                             help="remove key metadata (secret untouched)")
    pk.add_argument("--provider", required=True)
    pk.add_argument("--label", required=True)
    pk.set_defaults(func=cmd_keys_remove)

    p = sub.add_parser("models", help="model-list check per key")
    models_sub = p.add_subparsers(dest="models_command", required=True)
    pm = models_sub.add_parser(
        "check", parents=[common],
        help="check which models each registered key can reach")
    pm.add_argument("--provider", default="")
    pm.add_argument("--label", default="")
    pm.add_argument("--base-url", default="")
    pm.add_argument("--mock", action="store_true",
                    help="fictional models, no network, no real key")
    pm.add_argument("--no-save", action="store_true",
                    help="do not save the model-list snapshot to the registry")
    pm.set_defaults(func=cmd_models_check)

    p = sub.add_parser("route", parents=[common],
                       help="route roles to the cheapest eligible model")
    p.add_argument("--role", default="",
                   help="director | coder | video_prompt | character | qa "
                        "(default: all)")
    p.add_argument("--mock", action="store_true",
                   help="route fictional sample models")
    p.add_argument("--models-json", default="",
                   help="JSON file with a model list instead of the registry")
    p.set_defaults(func=cmd_route)

    p = sub.add_parser("playbook", help="strict game+anime playbook loader")
    pb_sub = p.add_subparsers(dest="playbook_command", required=True)
    pp = pb_sub.add_parser("load", parents=[common],
                           help="assemble chunks by tier/task/budget")
    pp.add_argument("--tier", required=True, choices=["S", "M", "L", "s", "m", "l"])
    pp.add_argument("--task", default="core",
                    choices=["core", "higgsfield", "game", "anime",
                             "tools", "mcp", "full"])
    pp.add_argument("--budget", type=int, default=None,
                    help="context budget in estimated tokens")
    pp.add_argument("--playbook-dir", default="")
    pp.add_argument("--text", action="store_true",
                    help="print the assembled playbook text")
    pp.set_defaults(func=cmd_playbook_load)
    pp = pb_sub.add_parser("index", parents=[common],
                           help="list every playbook chunk")
    pp.add_argument("--playbook-dir", default="")
    pp.set_defaults(func=cmd_playbook_index)

    p = sub.add_parser("higgsfield", help="Higgsfield catalog + dry-run")
    hf_sub = p.add_subparsers(dest="higgsfield_command", required=True)
    ph = hf_sub.add_parser(
        "dry-run", parents=[common],
        help="build + validate a generation request; sends nothing")
    ph.add_argument("--model", required=True, help="catalog model id")
    ph.add_argument("--prompt", required=True)
    ph.add_argument("--purpose", required=True, choices=["game", "anime"],
                    help="scope lock: game or anime only")
    ph.add_argument("--media", action="append", default=[],
                    help="role=url (repeatable): start/end/reference/video/audio")
    ph.add_argument("--setting", action="append", default=[],
                    help="key=value (repeatable), validated against the "
                         "model allow-list")
    ph.add_argument("--catalog", default="")
    ph.set_defaults(func=cmd_higgsfield_dry_run)
    ph = hf_sub.add_parser("catalog", parents=[common],
                           help="list catalog models")
    ph.add_argument("--kind", default="", choices=["", "image", "video"])
    ph.add_argument("--catalog", default="")
    ph.set_defaults(func=cmd_higgsfield_catalog)
    ph = hf_sub.add_parser("model-info", parents=[common],
                           help="settings/media/paths for one model")
    ph.add_argument("--model", required=True)
    ph.add_argument("--catalog", default="")
    ph.set_defaults(func=cmd_higgsfield_model_info)

    p = sub.add_parser("scope", help="game+anime scope guard")
    scope_sub = p.add_subparsers(dest="scope_command", required=True)
    ps = scope_sub.add_parser("check", parents=[common],
                              help="check a purpose/text against the scope lock")
    ps.add_argument("--purpose", default=None)
    ps.add_argument("--text", default="")
    ps.set_defaults(func=cmd_scope_check)

    p = sub.add_parser("mcp", help="MCP server for Claude / every agent")
    mcp_sub = p.add_subparsers(dest="mcp_command", required=True)
    pmcp = mcp_sub.add_parser(
        "serve", parents=[common],
        help="serve MCP (delegates to connector.mcp_server when present)")
    pmcp.set_defaults(func=cmd_mcp_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, KeyError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
