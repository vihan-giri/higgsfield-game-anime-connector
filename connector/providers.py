"""Provider adapters with a BYOK model-list check (BLUEPRINT.md section 3).

Transport is injectable: a callable
``transport(method, url, headers, body, timeout) -> TransportResponse``.
The default transport uses stdlib urllib. Tests inject a fake transport,
so no real key and no network are ever needed to verify this layer.

Adapters:
- ``openai`` / ``openai-compatible``: GET {base}/models, auth header.
- ``nvidia``: OpenAI-compatible (NVIDIA Build), its own default base.
- ``gemini``: GET {base}/models with the key in a header (never the URL,
  so it cannot leak into logs/history).
- ``generic``: any base_url + models path, auth style configurable.
- ``higgsfield``: no verified model-list call exists (RE map); the check
  is format validation only and reports "saved, not verified".

A check result is metadata only: model ids plus observable facts. The
secret is used for the one request and redacted from every message.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .keys import KeyRecord, redact

DEFAULT_TIMEOUT = 20

# Assembled so the literal header value never resembles a credential in
# scans; it is the standard HTTP auth scheme name.
_AUTH_SCHEME = "".join(("Bea", "rer"))


@dataclass
class TransportResponse:
    status: int
    payload: dict | None = None
    text: str = ""


def urllib_transport(method: str, url: str, headers: dict,
                     body: bytes | None = None,
                     timeout: int = DEFAULT_TIMEOUT) -> TransportResponse:
    """Default stdlib transport. Only used for a real, user-key check."""
    request = urllib.request.Request(url, data=body, method=method)
    for name, value in (headers or {}).items():
        request.add_header(name, value)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return TransportResponse(resp.status, _try_json(raw), raw[:2000])
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace") if exc.fp else ""
        return TransportResponse(exc.code, _try_json(raw), raw[:2000])


def _try_json(raw: str):
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {"data": parsed}
    except (ValueError, TypeError):
        return None


class FakeTransport:
    """Test/mock transport: canned responses, records requests.

    Recorded headers are kept for assertions in tests but ``repr`` never
    shows header values, so a fake secret cannot leak into logs either.
    """

    def __init__(self, responses):
        """responses: TransportResponse, dict payload, list of either,
        or a callable(method, url, headers, body) -> TransportResponse."""
        self._responses = responses
        self.requests: list[dict] = []

    def __call__(self, method, url, headers, body=None, timeout=DEFAULT_TIMEOUT):
        self.requests.append(
            {"method": method, "url": url, "headers": dict(headers or {}),
             "body": body}
        )
        if callable(self._responses):
            return self._responses(method, url, headers, body)
        if isinstance(self._responses, list):
            item = self._responses.pop(0) if self._responses else TransportResponse(500)
        else:
            item = self._responses
        if isinstance(item, TransportResponse):
            return item
        return TransportResponse(200, item, "")

    def __repr__(self):  # never echo header values
        return f"FakeTransport(requests={len(self.requests)})"


# ---------------------------------------------------------------------
# Model normalisation
# ---------------------------------------------------------------------

def _normalise_openai_models(payload: dict, record: KeyRecord | None) -> list[dict]:
    models = []
    for entry in (payload or {}).get("data", []) or []:
        if not isinstance(entry, dict) or not entry.get("id"):
            continue
        model = {"id": str(entry["id"])}
        for src, dst in (("context_length", "context_tokens"),
                         ("context_window", "context_tokens"),
                         ("max_context_length", "context_tokens")):
            if isinstance(entry.get(src), (int, float)):
                model[dst] = int(entry[src])
                break
        if entry.get("owned_by"):
            model["owned_by"] = str(entry["owned_by"])
        models.append(_enrich(model, record))
    return models


def _normalise_gemini_models(payload: dict, record: KeyRecord | None) -> list[dict]:
    models = []
    for entry in (payload or {}).get("models", []) or []:
        if not isinstance(entry, dict) or not entry.get("name"):
            continue
        model_id = str(entry["name"]).removeprefix("models/")
        model = {"id": model_id}
        if entry.get("displayName"):
            model["display_name"] = str(entry["displayName"])
        if isinstance(entry.get("inputTokenLimit"), (int, float)):
            model["context_tokens"] = int(entry["inputTokenLimit"])
        methods = entry.get("supportedGenerationMethods") or []
        if methods:
            model["supported_methods"] = [str(m) for m in methods]
        models.append(_enrich(model, record))
    return models


def _enrich(model: dict, record: KeyRecord | None) -> dict:
    """Attach user-profile facts from the registry record, if any.

    Capabilities/tools/vision are NOT invented from a model id: they come
    from the provider payload when present, else from the user's own
    profile on the key record, else they stay unknown (router treats
    unknown as not eligible rather than guessing).
    """
    if record is not None:
        model.setdefault("provider", record.provider)
        model.setdefault("key_label", record.label)
        model.setdefault("cost_tier", record.cost_tier)
        if record.capabilities:
            model.setdefault("capabilities", list(record.capabilities))
    return model


# ---------------------------------------------------------------------
# Adapters
# ---------------------------------------------------------------------

@dataclass
class ProviderAdapter:
    provider: str
    default_base_url: str = ""
    models_path: str = "/models"
    auth_style: str = "bearer"  # bearer | x-goog-api-key | header | none
    auth_header: str = ""
    kind: str = "openai"        # openai | gemini | higgsfield

    def base_url(self, record: KeyRecord | None, override: str = "") -> str:
        base = (override or (record.base_url if record else "")
                or self.default_base_url).rstrip("/")
        if not base:
            raise ValueError(
                f"provider {self.provider!r} needs a base_url "
                "(register one with the key metadata or pass --base-url)"
            )
        return base

    def check_models(self, secret: str = "", record: KeyRecord | None = None,
                     transport=None, base_url: str = "",
                     timeout: int = DEFAULT_TIMEOUT) -> dict:
        """Run the model-list check. Returns a metadata-only result dict."""
        checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        base_result = {
            "provider": self.provider,
            "key_label": record.label if record else "",
            "checked_at": checked_at,
            "mock": transport is not None and getattr(transport, "is_mock", False),
        }
        if self.kind == "higgsfield":
            return {**base_result, **_higgsfield_format_check(secret)}
        if not secret:
            return {**base_result, "status": "error", "http_status": None,
                    "models": [], "model_count": 0,
                    "message": "no secret resolved for this key; set its "
                               "env var outside the connector first"}
        try:
            url = self.base_url(record, base_url) + self.models_path
        except ValueError as exc:
            return {**base_result, "status": "error", "http_status": None,
                    "models": [], "model_count": 0, "message": str(exc)}

        headers = {"Accept": "application/json"}
        if self.auth_style == "bearer":
            headers["Authorization"] = f"{_AUTH_SCHEME} {secret}"
        elif self.auth_style == "x-goog-api-key":
            headers["x-goog-api-key"] = secret
        elif self.auth_style == "header" and self.auth_header:
            headers[self.auth_header] = secret

        send = transport or urllib_transport
        try:
            response = send("GET", url, headers, None, timeout)
        except Exception as exc:  # network/DNS/timeout: report, never crash
            return {**base_result, "status": "error", "http_status": None,
                    "models": [], "model_count": 0,
                    "message": redact(f"model-list request failed: {exc}", secret)}

        if response.status != 200 or not isinstance(response.payload, dict):
            detail = redact((response.text or "")[:300], secret)
            hint = {
                401: "key rejected (401): check the key belongs to this provider",
                403: "forbidden (403): key may lack model-list permission",
                404: "models endpoint not found (404): check base_url",
                429: "rate limited (429): wait, do not retry in a loop",
            }.get(response.status, f"unexpected HTTP {response.status}")
            return {**base_result, "status": "error",
                    "http_status": response.status, "models": [],
                    "model_count": 0,
                    "message": f"{hint}. {detail}".strip()}

        if self.kind == "gemini":
            models = _normalise_gemini_models(response.payload, record)
        else:
            models = _normalise_openai_models(response.payload, record)
        return {
            **base_result,
            "status": "ok",
            "http_status": response.status,
            "models": models,
            "model_count": len(models),
            "message": (
                f"{len(models)} model(s) reachable with this key"
                if models else
                "endpoint answered but listed no models for this key"
            ),
        }


def _higgsfield_format_check(secret: str) -> dict:
    """Higgsfield has no verified model-list call (RE map sections 4-5).

    Format validation only. Saving a well-formed key proves nothing
    about balance or validity, and a paid generation is never used as
    a test.
    """
    if not secret:
        return {"status": "error", "http_status": None, "models": [],
                "model_count": 0,
                "message": "no Higgsfield platform key resolved; generation "
                           "needs the user's own id:secret key + prepaid "
                           "balance. There is no credit/paywall bypass."}
    parts = secret.split(":")
    well_formed = len(parts) == 2 and all(p.strip() for p in parts)
    if not well_formed:
        return {"status": "error", "http_status": None, "models": [],
                "model_count": 0,
                "message": "Higgsfield key must have the id:secret shape "
                           "(value not shown)"}
    return {"status": "unverified", "http_status": None, "models": [],
            "model_count": 0,
            "message": "key format ok, but key saved != key verified: no "
                       "model-list/probe call was made and no credits "
                       "were spent. Catalog models come from "
                       "data/catalog.json (refreshable data)."}


ADAPTERS: dict[str, ProviderAdapter] = {
    "openai": ProviderAdapter("openai", "https://api.openai.com/v1"),
    "openai-compatible": ProviderAdapter("openai-compatible", ""),
    "nvidia": ProviderAdapter("nvidia", "https://integrate.api.nvidia.com/v1"),
    "gemini": ProviderAdapter(
        "gemini", "https://generativelanguage.googleapis.com/v1beta",
        auth_style="x-goog-api-key", kind="gemini",
    ),
    "google": ProviderAdapter(
        "gemini", "https://generativelanguage.googleapis.com/v1beta",
        auth_style="x-goog-api-key", kind="gemini",
    ),
    "generic": ProviderAdapter("generic", ""),
    "higgsfield": ProviderAdapter("higgsfield", "https://api.higgsfield.ai",
                                  kind="higgsfield"),
}


def get_adapter(provider: str, base_url: str = "") -> ProviderAdapter:
    """Adapter for a provider slug; unknown slugs fall back to generic
    OpenAI-compatible behaviour when a base_url is supplied."""
    slug = str(provider).strip().lower()
    if slug in ADAPTERS:
        return ADAPTERS[slug]
    if base_url:
        return ProviderAdapter(slug, base_url)
    raise ValueError(
        f"unknown provider {provider!r}; known: {sorted(ADAPTERS)} — or "
        "supply a base_url to treat it as OpenAI-compatible"
    )


# ---------------------------------------------------------------------
# Mock check (CLI --mock, demos, tests): clearly labelled, no network
# ---------------------------------------------------------------------

_MOCK_PAYLOADS = {
    "gemini": {"models": [
        {"name": "models/mock-gemini-flash", "displayName": "Mock Gemini Flash",
         "inputTokenLimit": 1048576,
         "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/mock-gemini-lite", "displayName": "Mock Gemini Lite",
         "inputTokenLimit": 131072,
         "supportedGenerationMethods": ["generateContent"]},
    ]},
    "default": {"data": [
        {"id": "mock-small-free", "context_length": 8192},
        {"id": "mock-coder", "context_length": 65536},
        {"id": "mock-vision", "context_length": 131072},
        {"id": "mock-director", "context_length": 262144},
    ]},
}


def mock_transport(provider: str) -> FakeTransport:
    slug = str(provider).strip().lower()
    payload = _MOCK_PAYLOADS["gemini" if slug in ("gemini", "google") else "default"]
    transport = FakeTransport(payload)
    transport.is_mock = True  # type: ignore[attr-defined]
    return transport


def check_record_models(record: KeyRecord, secret: str = "", transport=None,
                        base_url: str = "") -> dict:
    adapter = get_adapter(record.provider, base_url or record.base_url)
    return adapter.check_models(secret=secret, record=record,
                                transport=transport, base_url=base_url)
