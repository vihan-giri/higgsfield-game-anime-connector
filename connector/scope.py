"""Strict scope guard: game + anime only (BLUEPRINT.md sections 4 and 8).

The connector is not a general assistant. Every user-facing request must
declare a game or anime purpose; anything else is refused in one clear
line and redirected. This binds the agent's behaviour inside the
connector; it cannot stop a user editing local files (honest limit,
BLUEPRINT.md section 12, condition 2).
"""

from __future__ import annotations

ALLOWED_PURPOSES = ("game", "anime")

OUT_OF_SCOPE_MESSAGE = (
    "This connector only does game + anime. "
    "Give me a game or anime task."
)

# Production sub-tasks that are in scope because they serve a game/anime
# project (playbook chapters / routing), not standalone general work.
PRODUCTION_TASKS = ("core", "higgsfield", "game", "anime", "tools", "mcp", "full")

_IN_SCOPE_TERMS = (
    "game", "anime", "godot", "blender", "forma", "higgsfield",
    "cutscene", "trailer", "character sheet", "sprite", "level design",
    "episode", "shot list", "npc", "quest", "boss fight",
)

_OUT_OF_SCOPE_TERMS = (
    "marketing copy", "essay", "homework", "stock trading", "crypto trading",
    "dating profile", "resume writing", "tax return", "legal advice",
    "medical advice", "product ad", "advertisement copy", "seo blog",
    "cover letter", "business plan", "social media caption",
)


class OutOfScopeError(ValueError):
    """Raised when a request is outside the game + anime scope lock."""


def check_scope(purpose: str | None = None, text: str = "") -> dict:
    """Return {ok, purpose, reason, message} without raising.

    Strict rules:
    - An explicit purpose must be exactly "game" or "anime".
    - With no purpose, the text must clearly be game/anime production
      and must not carry a clear out-of-scope marker.
    - Ambiguous requests are refused and asked to declare a purpose,
      rather than silently treated as in scope.
    """
    normalized = str(purpose).strip().lower() if purpose else ""
    lowered = str(text or "").lower()

    if normalized:
        if normalized in ALLOWED_PURPOSES:
            return {"ok": True, "purpose": normalized, "reason": "declared purpose",
                    "message": ""}
        return {
            "ok": False,
            "purpose": normalized,
            "reason": f"purpose {normalized!r} is not game or anime",
            "message": OUT_OF_SCOPE_MESSAGE,
        }

    out_hits = [t for t in _OUT_OF_SCOPE_TERMS if t in lowered]
    in_hits = [t for t in _IN_SCOPE_TERMS if t in lowered]
    if out_hits and not in_hits:
        return {"ok": False, "purpose": None,
                "reason": f"out-of-scope marker(s): {out_hits}",
                "message": OUT_OF_SCOPE_MESSAGE}
    if in_hits:
        # Infer only the broad purpose; callers that need an exact
        # game-vs-anime split should pass purpose explicitly.
        inferred = "anime" if ("anime" in lowered or "episode" in lowered) else "game"
        return {"ok": True, "purpose": inferred,
                "reason": f"in-scope marker(s): {in_hits}", "message": ""}
    return {
        "ok": False,
        "purpose": None,
        "reason": "no game/anime purpose declared and none is clear from the text",
        "message": OUT_OF_SCOPE_MESSAGE + " (Declare purpose: game or anime.)",
    }


def assert_in_scope(purpose: str | None = None, text: str = "") -> str:
    """Return the validated purpose or raise OutOfScopeError."""
    result = check_scope(purpose=purpose, text=text)
    if not result["ok"]:
        raise OutOfScopeError(f"{result['message']} [{result['reason']}]")
    return result["purpose"]
