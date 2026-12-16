#!/usr/bin/env python3
"""Higgsfield Game+Anime Connector — local app server (stdlib only, no build).

Serves the static UI in this folder and JSON endpoints backed by
../data/catalog.json and ../playbook/*.md.

Safety rules enforced here:
- Dry-run only. This server NEVER calls Higgsfield or any external API,
  and never submits a generation. No fake generation, ever.
- Secrets are never accepted or stored. Key endpoints take metadata only
  (provider / label / env-var reference); any secret-like field is rejected.
  Real keys belong in OS secure storage (Windows Credential Manager /
  Android Keystore) or an environment variable the user controls.
- Scope lock: game + anime only.

Run:  python3 app/server.py [--port 8765]   then open http://127.0.0.1:8765/
"""
import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
CATALOG_PATH = ROOT / "data" / "catalog.json"
PLAYBOOK_DIR = ROOT / "playbook"
STATIC = {"index.html": "text/html; charset=utf-8",
          "app.js": "text/javascript; charset=utf-8",
          "style.css": "text/css; charset=utf-8"}
SECRET_FIELDS = {"key", "api_key", "apikey", "secret", "token", "password",
                 "authorization", "credential", "credentials"}
LTX_IDS = {"ltx-2.5-fast", "ltx-2.5-pro"}  # start frame silently dropped (RE map)


def load_catalog():
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def playbook_chapters():
    out = []
    for p in sorted(PLAYBOOK_DIR.glob("*.md")):
        text = p.read_text(encoding="utf-8")
        title = next((ln[2:].strip() for ln in text.splitlines()
                      if ln.startswith("# ")), p.stem)
        out.append({"id": p.stem, "file": p.name, "title": title,
                    "bytes": len(text.encode("utf-8"))})
    return out


def _secret_fields_in(payload):
    return sorted(k for k in payload if k.lower() in SECRET_FIELDS)


def validate_key_metadata(payload):
    """Metadata only. Returns (ok, errors, record). Never stores secrets."""
    errors = []
    bad = _secret_fields_in(payload)
    if bad:
        errors.append(f"secret field(s) {bad} rejected: never send a real key "
                      "to this app; store only provider/label/env-ref metadata")
    provider = str(payload.get("provider", "")).strip()
    label = str(payload.get("label", "")).strip()
    env_ref = str(payload.get("env_ref", "")).strip()
    purpose = str(payload.get("purpose", "llm")).strip()
    if not provider:
        errors.append("provider is required (e.g. higgsfield, gemini, openai)")
    if not label:
        errors.append("label is required (a name you recognise, not the key)")
    if env_ref and not re.fullmatch(r"[A-Z][A-Z0-9_]{2,63}", env_ref):
        errors.append("env_ref must be an ENV_VAR_NAME like HIGGSFIELD_API_KEY")
    if purpose not in ("llm", "higgsfield", "engine"):
        errors.append("purpose must be llm, higgsfield or engine")
    record = {"provider": provider, "label": label, "env_ref": env_ref or None,
              "purpose": purpose, "verified": False,
              "note": "metadata only — key saved is not key verified; "
                      "verification needs a model-list/estimate probe with "
                      "the real key in secure storage"}
    return (not errors), errors, record


def validate_dry_run(payload, catalog=None):
    """Validate a Higgsfield request against catalog.json. Submits nothing."""
    catalog = catalog or load_catalog()
    models = {m["id"]: m for m in catalog["models"]}
    errors, warnings = [], []
    bad = _secret_fields_in(payload)
    if bad:
        errors.append(f"secret field(s) {bad} rejected: dry-run needs no key")
    scope = str(payload.get("scope", "")).strip().lower()
    if scope not in ("game", "anime"):
        errors.append("scope lock: this connector only does game + anime; "
                      "set scope to 'game' or 'anime'")
    model_id = str(payload.get("model_id", "")).strip()
    model = models.get(model_id)
    if model is None:
        errors.append(f"unknown model_id '{model_id}': never invent model ids; "
                      f"pick one of the {len(models)} catalog models")
        return {"ok": False, "dry_run": True, "would_submit": False,
                "errors": errors, "warnings": warnings}
    prompt = str(payload.get("prompt", "")).strip()
    if not prompt:
        errors.append("prompt is required")
    settings = payload.get("settings") or {}
    if not isinstance(settings, dict):
        errors.append("settings must be an object")
        settings = {}
    clean = {}
    for name, spec in model.get("settings", {}).items():
        if name not in settings:
            if "default" in spec:
                clean[name] = spec["default"]
            continue
        val = settings[name]
        t = spec.get("type")
        if t == "enum":
            if str(val) not in [str(v) for v in spec["values"]]:
                errors.append(f"setting {name}={val!r} not in allow-list "
                              f"{spec['values']}")
            else:
                clean[name] = val
        elif t == "range":
            try:
                num = float(val)
            except (TypeError, ValueError):
                errors.append(f"setting {name}={val!r} is not a number")
                continue
            if num < spec["min"] or num > spec["max"]:
                errors.append(f"setting {name}={val} outside "
                              f"{spec['min']}..{spec['max']}")
            else:
                clean[name] = int(num) if num == int(num) else num
        elif t == "boolean":
            if not isinstance(val, bool):
                errors.append(f"setting {name} must be true/false")
            else:
                clean[name] = val
        else:
            clean[name] = val
    for name in settings:
        if name not in model.get("settings", {}):
            errors.append(f"unknown setting '{name}' for {model_id} "
                          "(not in catalog allow-list)")
    media = payload.get("media_counts") or {}
    if not isinstance(media, dict):
        errors.append("media_counts must be an object like {\"start\": 1}")
        media = {}
    roles = model.get("media_roles", {})
    for role, count in media.items():
        if role not in roles:
            errors.append(f"media role '{role}' not declared for {model_id} "
                          f"(declared: {sorted(roles) or 'prompt-only'})")
        elif not isinstance(count, int) or count < 0 or count > roles[role]:
            errors.append(f"media {role}={count} exceeds cap {roles[role]}")
    if model_id in LTX_IDS and media.get("start"):
        errors.append("LTX quirk: start frame would be silently dropped by "
                      "this model's path — blocked; use prompt-only or "
                      "another model for start-frame work")
    paths = model.get("platform_paths", {})
    variant = None
    if media.get("start") and media.get("end") and "firstLast" in paths:
        variant = "firstLast"
    elif media.get("reference") and "reference" in paths:
        variant = "reference"
    elif media.get("start") and "image" in paths:
        variant = "image"
    elif "text" in paths:
        variant = "text"
    elif paths:
        variant = next(iter(paths))
        if not media:
            warnings.append(f"{model_id} has no text path (image/reference "
                            "input required); prompt-only fallback is "
                            "unverified — attach the declared media")
    if not errors:
        warnings.append("DRY RUN ONLY: nothing was submitted, no credits "
                        "spent. Real generation needs your own Higgsfield "
                        "platform id:secret key + balance, estimate first.")
    return {"ok": not errors, "dry_run": True, "would_submit": False,
            "model_id": model_id, "model_name": model["name"],
            "kind": model["kind"], "scope": scope or None,
            "settings": clean, "media_counts": media,
            "platform_path_variant": variant,
            "platform_path": paths.get(variant) if variant else None,
            "errors": errors, "warnings": warnings}


class Handler(BaseHTTPRequestHandler):
    keys_metadata = []  # in-memory only, metadata only, gone on restart

    def log_message(self, fmt, *args):  # quiet; never log bodies/keys
        pass

    def _json(self, code, obj):
        body = json.dumps(obj, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html", "/app.js", "/style.css"):
            name = "index.html" if path == "/" else path[1:]
            f = APP_DIR / name
            if not f.exists():
                return self._json(404, {"error": f"{name} missing"})
            body = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", STATIC[name])
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/health":
            cat = load_catalog()
            self._json(200, {"ok": True, "app": "higgsfield-connector",
                             "scope": "game+anime only", "dry_run_only": True,
                             "models": len(cat["models"]),
                             "playbook_chapters": len(playbook_chapters())})
        elif path == "/api/catalog":
            self._json(200, load_catalog())
        elif path == "/api/playbook":
            self._json(200, {"chapters": playbook_chapters()})
        elif path.startswith("/api/playbook/"):
            cid = path.rsplit("/", 1)[-1]
            if not re.fullmatch(r"[0-9]{2}-[a-z0-9-]+", cid):
                return self._json(400, {"error": "bad chapter id"})
            f = PLAYBOOK_DIR / f"{cid}.md"
            if not f.exists():
                return self._json(404, {"error": f"no chapter {cid}"})
            self._json(200, {"id": cid,
                             "markdown": f.read_text(encoding="utf-8")})
        elif path == "/api/keys":
            self._json(200, {"keys": self.keys_metadata,
                             "note": "metadata only; secrets never stored here"})
        else:
            self._json(404, {"error": f"no route {path}"})

    def do_POST(self):
        path = self.path.split("?")[0]
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise ValueError("body must be a JSON object")
        except Exception as e:
            return self._json(400, {"ok": False, "errors": [f"bad JSON: {e}"]})
        if path == "/api/dry-run":
            result = validate_dry_run(payload)
            self._json(200 if result["ok"] else 422, result)
        elif path == "/api/keys":
            ok, errors, record = validate_key_metadata(payload)
            if ok:
                self.keys_metadata.append(record)
            self._json(201 if ok else 422,
                       {"ok": ok, "errors": errors, "record": record if ok else None})
        else:
            self._json(404, {"error": f"no route {path}"})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Higgsfield Connector (game+anime, dry-run only) "
          f"http://{args.host}:{args.port}/  Ctrl+C to stop")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
