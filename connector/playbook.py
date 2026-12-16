"""Playbook/trainer loader (BLUEPRINT.md section 4).

Product version of the logic prototyped in adk/trainer.py (the ADK crew
is Muse's internal helper, not shipped product; this module is
self-contained stdlib). It assembles strict game+anime playbook chunks
by model tier (S/M/L) and token budget.

This is the honest "training" equivalent: system prompt + playbook
chunks + tools + isolated memory. An API model's parameters/memory
cannot be erased or retrained through a key, and nothing here claims
otherwise.

The playbook files declare chunks with markers at the top of each file:

    <!-- CHUNK: hf-models | tiers: M,L (S: catalog slice only) | est-tokens: 800 -->

Markers are declarations, not inline delimiters, so this loader maps
each declared chunk to the file segment(s) it covers via SEGMENT_MAP.
Unknown future chunks fall back to their whole file: better to load
extra context than to silently drop rules.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PLAYBOOK_DIR = Path(
    os.environ.get("HIGGSFIELD_CONNECTOR_PLAYBOOK_DIR")
    or PROJECT_ROOT / "playbook"
)

_CHUNK_RE = re.compile(
    r"<!--\s*CHUNK:\s*(?P<id>[\w-]+)\s*\|\s*tiers:\s*(?P<tiers>[^|]+?)\s*"
    r"\|\s*est-tokens:\s*(?P<tokens>\d+)\s*-->"
)

# Which chapters a task pulls in, on top of 00-core-rules which always loads
# (BLUEPRINT.md section 4). Chapter keys are the numeric file prefixes.
TASK_CHAPTERS = {
    "core": [],
    "higgsfield": ["01"],
    "game": ["02", "01"],
    "anime": ["03", "01"],
    "tools": ["04"],
    "mcp": ["05"],
    "full": ["01", "02", "03", "04", "05"],
}

# chunk id -> segment selectors. A selector is "INTRO" (text before the first
# ## heading), a heading substring, or ("heading substring", first_step,
# last_step) for a numbered-step range inside that section.
SEGMENT_MAP = {
    "core": ["INTRO", "Scope lock", "Anti-fake", "Money and keys", "Truth rules", "Working method"],
    "hf-overview": ["INTRO"],
    "hf-models": ["Model kinds"],
    "hf-lifecycle": ["Lifecycle"],
    "hf-camera-grammar": ["Camera grammar"],
    "game-overview": ["INTRO"],
    "game-assets": [("Step-by-step", 1, 5)],
    "game-cutscene-trailer": [("Step-by-step", 6, 8)],
    "game-verify": [("Step-by-step", 9, 9), "Rules specific to games"],
    "anime-overview": ["INTRO"],
    "anime-consistency": [("Step-by-step", 1, 2)],
    "anime-scene": [("Step-by-step", 3, 7)],
    "anime-finish": [("Step-by-step", 8, 9), "Rules specific to anime"],
    "tools-overview": ["INTRO", "Tiers and honest limits"],
    "tools-character": ["Character pipeline"],
    "tools-export": ["Environment / prop pipeline", "Connection rules"],
    "mcp-overview": ["INTRO", "MCP server"],
    "mcp-tools": ["Tool list", "Capability routing"],
    "mcp-packaging": ["Packaging per agent family", "Verification before claiming"],
}


def _parse_tiers(raw: str) -> tuple[set[str], str]:
    """'M,L (S: catalog slice only)' -> ({'M','L'}, 'S: catalog slice only')."""
    note = ""
    m = re.search(r"\(([^)]*)\)", raw)
    if m:
        note = m.group(1).strip()
        raw = raw[: m.start()]
    tiers = {t.strip().upper() for t in raw.split(",") if t.strip()}
    return tiers, note


def _segments(text: str) -> dict[str, str]:
    """Split a chapter into INTRO + one segment per ##/### heading."""
    # Drop the title line and chunk-marker comments; they are metadata.
    lines = [
        ln for ln in text.splitlines()
        if not ln.startswith("# ") and "CHUNK:" not in ln
    ]
    segments: dict[str, list[str]] = {"INTRO": []}
    current = "INTRO"
    for ln in lines:
        if ln.startswith("##"):
            current = ln.lstrip("#").strip()
            segments.setdefault(current, [])
        else:
            segments[current].append(ln)
    return {k: "\n".join(v).strip() for k, v in segments.items()}


def _numbered_range(section: str, first: int, last: int) -> str:
    """Extract numbered items first..last (with their wrapped lines)."""
    items: dict[int, list[str]] = {}
    current = None
    for ln in section.splitlines():
        m = re.match(r"^(\d+)\.\s", ln)
        if m:
            current = int(m.group(1))
            items[current] = [ln]
        elif current is not None:
            items[current].append(ln)
    return "\n".join(
        "\n".join(items[n]).rstrip() for n in range(first, last + 1) if n in items
    ).strip()


def _chunk_text(chunk_id: str, segments: dict[str, str], whole_file: str) -> str:
    selectors = SEGMENT_MAP.get(chunk_id)
    if selectors is None:
        return whole_file  # unknown chunk: conservative whole-file fallback
    parts = []
    for sel in selectors:
        if isinstance(sel, tuple):
            heading, first, last = sel
            for name, body in segments.items():
                if heading.lower() in name.lower():
                    parts.append(_numbered_range(body, first, last))
                    break
        else:
            for name, body in segments.items():
                if sel == "INTRO" and name == "INTRO":
                    parts.append(body)
                    break
                if sel != "INTRO" and sel.lower() in name.lower():
                    parts.append(f"## {name}\n\n{body}")
                    break
    return "\n\n".join(p for p in parts if p).strip()


def parse_playbook(playbook_dir=None) -> list[dict]:
    """Parse every chapter into chunk records (id, tiers, est-tokens, text)."""
    playbook_dir = Path(playbook_dir) if playbook_dir else DEFAULT_PLAYBOOK_DIR
    chunks = []
    for path in sorted(playbook_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        segments = _segments(text)
        whole = "\n\n".join(
            (f"## {k}\n\n{v}" if k != "INTRO" else v)
            for k, v in segments.items() if v
        )
        for m in _CHUNK_RE.finditer(text):
            tiers, note = _parse_tiers(m.group("tiers"))
            chunks.append(
                {
                    "id": m.group("id"),
                    "chapter": path.name[:2],
                    "file": path.name,
                    "tiers": sorted(tiers),
                    "tier_note": note,
                    "est_tokens": int(m.group("tokens")),
                    "text": _chunk_text(m.group("id"), segments, whole),
                }
            )
    return chunks


def load_playbook(tier: str, task: str = "core", context_budget_tokens=None,
                  playbook_dir=None) -> dict:
    """Assemble playbook chunks for one model tier + task within a budget.

    Core rules always load (even if they alone exceed the budget — that is
    flagged, never silently dropped). Remaining chunks load in chapter
    priority order while the estimated token budget allows; every excluded
    chunk is reported with its reason (tier or budget).

    Core rules (chapter 00) always load and carry the scope lock.
    """
    tier = str(tier).upper()
    if tier not in {"S", "M", "L"}:
        raise ValueError(f"tier must be S, M or L, got {tier!r}")
    if task not in TASK_CHAPTERS:
        raise ValueError(f"task must be one of {sorted(TASK_CHAPTERS)}, got {task!r}")

    wanted_chapters = ["00"] + TASK_CHAPTERS[task]
    all_chunks = parse_playbook(playbook_dir)
    # Priority: core first, then task chapters in listed order.
    ordered = sorted(
        (c for c in all_chunks if c["chapter"] in wanted_chapters),
        key=lambda c: wanted_chapters.index(c["chapter"]),
    )

    included, excluded, total = [], [], 0
    for chunk in ordered:
        meta = {k: chunk[k] for k in ("id", "chapter", "file", "tiers", "est_tokens")}
        if tier not in chunk["tiers"]:
            reason = f"tier {tier} not in {chunk['tiers']}"
            if chunk["tier_note"]:
                reason += f" ({chunk['tier_note']})"
            excluded.append({**meta, "reason": reason})
            continue
        is_core = chunk["chapter"] == "00"
        if (
            not is_core
            and context_budget_tokens is not None
            and total + chunk["est_tokens"] > context_budget_tokens
        ):
            excluded.append(
                {**meta, "reason": f"over context budget {context_budget_tokens} "
                                    f"(running total {total} + {chunk['est_tokens']})"}
            )
            continue
        included.append(chunk)
        total += chunk["est_tokens"]

    text = "\n\n".join(
        f"<!-- playbook chunk: {c['id']} ({c['file']}, ~{c['est_tokens']} tokens) -->\n{c['text']}"
        for c in included
    )
    return {
        "tier": tier,
        "task": task,
        "context_budget_tokens": context_budget_tokens,
        "est_tokens_total": total,
        "over_budget": bool(
            context_budget_tokens is not None and total > context_budget_tokens
        ),
        "included_chunks": [c["id"] for c in included],
        "excluded_chunks": excluded,
        "text": text,
        "note": (
            "Playbook loading is guidance, not retraining: API model "
            "parameters/memory cannot be erased via a key."
        ),
    }


def chunk_index(playbook_dir=None) -> list[dict]:
    """Metadata for every declared chunk, without the text (for docs/QA)."""
    return [
        {k: c[k] for k in ("id", "chapter", "file", "tiers", "tier_note", "est_tokens")}
        for c in parse_playbook(playbook_dir)
    ]
