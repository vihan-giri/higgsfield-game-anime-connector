"""Higgsfield Free Connector core — game + anime only.

Free, stdlib-only, BYOK: one or many user API keys (metadata registry,
secret values only in env vars / OS secure storage), model-list check
per key, capability routing, strict playbook loading by tier, and a
Higgsfield client that dry-runs by default. Real Higgsfield generation
needs the user's own funded platform id:secret key + credits; there is
no paywall/credit bypass, and playbook guidance does not erase or
retrain an API model's parameters/memory.

Lite = Forma + Godot, Pro desktop = full Blender (packaging stage);
this package is the shared core both tiers and the MCP server use.
"""

from .higgsfield import HiggsfieldClient
from .keys import KeyRecord, KeyRegistry
from .playbook import chunk_index, load_playbook
from .providers import check_record_models, get_adapter
from .router import classify_tier, route_models, route_task
from .scope import OutOfScopeError, assert_in_scope, check_scope

__version__ = "0.2.0"

__all__ = [
    "HiggsfieldClient",
    "KeyRecord",
    "KeyRegistry",
    "OutOfScopeError",
    "assert_in_scope",
    "check_record_models",
    "check_scope",
    "chunk_index",
    "classify_tier",
    "get_adapter",
    "load_playbook",
    "route_models",
    "route_task",
    "__version__",
]
