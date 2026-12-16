"""BYOK key registry — METADATA ONLY, never a plaintext secret.

BLUEPRINT.md sections 3 and 9: keys live only in OS secure storage or,
for this stdlib core, in an environment variable the user sets outside
the connector. The registry JSON stores provider, label, purpose, the
env-var NAME (or a secure-storage reference such as ``keyring:...``),
capabilities, cost tier, and the model-list cache from the last check.
A secret value is resolved from the environment at the moment of use
and is never written to disk, logged, or returned by listing APIs.

Any secret-looking field name or value is rejected on the way in, so a
pasted key cannot end up in the registry file by accident.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

REGISTRY_ENV_VAR = "HIGGSFIELD_CONNECTOR_REGISTRY"
DEFAULT_REGISTRY_PATH = (
    Path.home() / ".config" / "higgsfield-connector" / "keys.json"
)

PURPOSES = ("llm", "higgsfield", "engine")
COST_TIERS = ("free", "cheap", "standard", "premium")

# Field names that must never appear in registry/model metadata.
FORBIDDEN_FIELDS = {
    "api_key", "apikey", "api-key", "key", "secret", "client_secret",
    "token", "access_token", "refresh_token", "password", "passwd",
    "authorization", "credential", "credentials", "private_key",
    "session", "cookie",
}

_ENV_VAR_RE = re.compile(r"^[A-Z_][A-Z0-9_]{1,127}$")
_SECURE_REF_RE = re.compile(
    r"^(keyring|dpapi|keystore|keychain|secret-service):[A-Za-z0-9._/-]{1,200}$"
)
_PROVIDER_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")

# Well-known credential prefixes, assembled from fragments so this
# detector file itself does not trip secret scanners. Detection only;
# these are not credentials.
_SECRET_PREFIXES = tuple(
    "".join(parts)
    for parts in (
        ("s", "k", "-"), ("s", "k", "-proj-"), ("A", "Iza"),
        ("n", "vapi-"), ("g", "hp_"), ("g", "ithub_pat_"),
        ("A", "KIA"), ("x", "oxb-"), ("x", "oxp-"),
        ("B", "earer "),
    )
)
_PRIVATE_KEY_MARKER = "".join(("PRIVATE", " KEY"))
_LONG_TOKEN_RE = re.compile(r"^[A-Za-z0-9+/=_-]{40,}$")


def looks_like_secret(value: object) -> bool:
    """Heuristic: does this string look like a pasted credential?"""
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text:
        return False
    if any(text.startswith(p) for p in _SECRET_PREFIXES):
        return True
    if _PRIVATE_KEY_MARKER in text:
        return True
    # A single long unbroken token with mixed character classes is far
    # more likely a key than a label. Labels have spaces / are short.
    if _LONG_TOKEN_RE.match(text) and any(c.isdigit() for c in text) \
            and any(c.isalpha() for c in text):
        return True
    return False


def reject_secret_fields(data: object, path: str = "") -> None:
    """Recursively reject secret-named fields anywhere in metadata."""
    if isinstance(data, dict):
        for key, value in data.items():
            name = str(key).lower()
            if name in FORBIDDEN_FIELDS:
                raise ValueError(
                    f"field {path + str(key)!r} is forbidden: the registry "
                    "stores key metadata only (env var name / secure "
                    "reference), never a secret value"
                )
            reject_secret_fields(value, path + str(key) + ".")
    elif isinstance(data, (list, tuple)):
        for i, item in enumerate(data):
            reject_secret_fields(item, f"{path}[{i}].")


def _check_not_secret(field_name: str, value: object) -> None:
    if looks_like_secret(value):
        raise ValueError(
            f"{field_name} looks like a pasted secret value; store the "
            "secret in an environment variable or OS secure storage and "
            "register only its env var name / secure reference"
        )


@dataclass
class KeyRecord:
    """Metadata for one BYOK key. Deliberately has no secret field."""

    provider: str
    label: str
    env_var: str = ""
    secure_ref: str = ""
    purpose: str = "llm"
    base_url: str = ""
    cost_tier: str = "standard"
    capabilities: list = field(default_factory=list)
    models_cache: list = field(default_factory=list)
    last_check: dict | None = None
    added_at: str = ""

    def validate(self) -> "KeyRecord":
        provider = str(self.provider).strip().lower()
        if not _PROVIDER_RE.match(provider):
            raise ValueError(
                f"provider {self.provider!r} must be a short slug like "
                "'openai', 'gemini', 'nvidia' or 'generic'"
            )
        self.provider = provider
        self.label = str(self.label).strip()
        if not self.label or len(self.label) > 120:
            raise ValueError("label is required (max 120 chars); it is a "
                             "human name for the key, never the key itself")
        _check_not_secret("label", self.label)
        _check_not_secret("provider", self.provider)

        if self.purpose not in PURPOSES:
            raise ValueError(f"purpose must be one of {PURPOSES}, got {self.purpose!r}")
        if self.cost_tier not in COST_TIERS:
            raise ValueError(f"cost_tier must be one of {COST_TIERS}, got {self.cost_tier!r}")

        self.env_var = str(self.env_var or "").strip()
        self.secure_ref = str(self.secure_ref or "").strip()
        if not self.env_var and not self.secure_ref:
            raise ValueError(
                "one of env_var (name only, e.g. MY_PROVIDER_KEY) or "
                "secure_ref (e.g. keyring:higgsfield-connector/my-key) "
                "is required; the secret value itself is never stored"
            )
        if self.env_var and not _ENV_VAR_RE.match(self.env_var):
            raise ValueError(
                f"env_var {self.env_var!r} must be an environment variable "
                "NAME in UPPER_SNAKE_CASE, not a value"
            )
        if self.secure_ref and not _SECURE_REF_RE.match(self.secure_ref):
            raise ValueError(
                "secure_ref must look like keyring:<name>, dpapi:<name>, "
                "keystore:<name>, keychain:<name> or secret-service:<name>"
            )
        self.base_url = str(self.base_url or "").strip().rstrip("/")
        if self.base_url:
            if not self.base_url.startswith(("https://", "http://localhost",
                                              "http://127.0.0.1")):
                raise ValueError("base_url must be https:// (or localhost for dev)")
            _check_not_secret("base_url", self.base_url)
            if "@" in self.base_url.split("://", 1)[-1]:
                raise ValueError("base_url must not embed credentials")
        self.capabilities = [str(c).strip().lower() for c in self.capabilities if str(c).strip()]
        reject_secret_fields(self.models_cache, "models_cache.")
        if self.last_check is not None:
            reject_secret_fields(self.last_check, "last_check.")
        return self

    @classmethod
    def from_dict(cls, data: dict) -> "KeyRecord":
        if not isinstance(data, dict):
            raise ValueError("key record must be an object")
        reject_secret_fields(data)
        known = {f for f in cls.__dataclass_fields__}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"unknown key-record field(s): {sorted(unknown)}")
        return cls(**data).validate()

    def to_dict(self) -> dict:
        return asdict(self)

    def public_dict(self, environ: dict | None = None) -> dict:
        """Listing shape: metadata + whether the secret source is present.

        Presence is a boolean only; the value is never included.
        """
        env = os.environ if environ is None else environ
        data = self.to_dict()
        data["secret_source"] = (
            f"env:{self.env_var}" if self.env_var else self.secure_ref
        )
        data["secret_present"] = bool(self.env_var and env.get(self.env_var))
        data["model_count"] = len(self.models_cache)
        return data


class KeyRegistry:
    """JSON-file registry of KeyRecord metadata (path configurable)."""

    def __init__(self, path: str | Path | None = None):
        if path is None:
            path = os.environ.get(REGISTRY_ENV_VAR) or DEFAULT_REGISTRY_PATH
        self.path = Path(path).expanduser()

    # -- persistence -------------------------------------------------
    def load(self) -> list[KeyRecord]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            reject_secret_fields({k: v for k, v in raw.items() if k != "keys"})
            entries = raw.get("keys", [])
        elif isinstance(raw, list):
            entries = raw
        else:
            raise ValueError(f"registry file {self.path} has an unknown shape")
        return [KeyRecord.from_dict(e) for e in entries]

    def save(self, records: list[KeyRecord]) -> None:
        payload = {"version": 1, "keys": [r.validate().to_dict() for r in records]}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Atomic write via a temp file in the same directory.
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, sort_keys=True)
                fh.write("\n")
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass  # best effort; contents are metadata only anyway
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # -- operations --------------------------------------------------
    def list(self) -> list[KeyRecord]:
        return self.load()

    def get(self, provider: str, label: str) -> KeyRecord | None:
        for record in self.load():
            if record.provider == provider.lower() and record.label == label:
                return record
        return None

    def add(self, record: KeyRecord | dict) -> KeyRecord:
        if isinstance(record, dict):
            record = KeyRecord.from_dict(record)
        record.validate()
        records = self.load()
        if any(r.provider == record.provider and r.label == record.label
               for r in records):
            raise ValueError(
                f"a key labelled {record.label!r} already exists for "
                f"provider {record.provider!r}; labels must be unique per provider"
            )
        if not record.added_at:
            record.added_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        records.append(record)
        self.save(records)
        return record

    def remove(self, provider: str, label: str) -> bool:
        records = self.load()
        kept = [r for r in records
                if not (r.provider == provider.lower() and r.label == label)]
        if len(kept) == len(records):
            return False
        self.save(kept)
        return True

    def update_check(self, provider: str, label: str, check: dict) -> KeyRecord:
        """Store a model-list check snapshot (metadata only)."""
        reject_secret_fields(check)
        records = self.load()
        for record in records:
            if record.provider == provider.lower() and record.label == label:
                record.models_cache = list(check.get("models", []))
                record.last_check = {
                    k: check.get(k)
                    for k in ("status", "checked_at", "http_status",
                              "model_count", "message", "mock")
                    if k in check
                }
                self.save(records)
                return record
        raise KeyError(f"no key labelled {label!r} for provider {provider!r}")


def resolve_secret(record: KeyRecord, environ: dict | None = None,
                   secure_resolver=None) -> str:
    """Resolve the secret VALUE at moment of use. Never persist/log it.

    Env-var records read the environment. Secure-ref records need an
    injected resolver (OS keychain integration is a packaging-stage
    concern); without one this fails plainly instead of pretending.
    """
    env = os.environ if environ is None else environ
    if record.env_var:
        value = env.get(record.env_var, "")
        if not value:
            raise ValueError(
                f"environment variable {record.env_var} is not set; set it "
                "outside the connector (never paste the value into files/chat)"
            )
        return value
    if secure_resolver is not None:
        return secure_resolver(record.secure_ref)
    raise ValueError(
        f"secure reference {record.secure_ref!r} needs OS secure-storage "
        "integration, which this stdlib core does not bundle; use an "
        "env_var reference for now"
    )


def redact(text: object, secret: str = "") -> str:
    """Remove a secret value from any message before showing/storing it."""
    out = str(text)
    if secret:
        out = out.replace(secret, "[redacted]")
    return out
