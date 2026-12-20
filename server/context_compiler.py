"""Eight-step Context Compiler: viewer-filtered, origin-deduplicated, KV-cache aligned."""

import json
from typing import Literal

from .play import knowledge
from .scene.planner import normalize

DECISION_TOKEN_LIMIT = 480
WRITER_TOKEN_LIMIT = 900
LOGIC_TOKEN_LIMIT = 1200

DECISION_KEY_ORDER = (
    "task",
    "resident",
    "listener",
    "addressed",
    "channel",
    "audience",
    "activity",
    "condition",
    "goal",
    "boundary",
    "secret_boundary",
    "disposition",
    "relationship",
    "tendencies",
    "intent",
    "episodes",
    "heard",
)

WRITER_KEY_ORDER = (
    "task",
    "resident",
    "age",
    "occupation",
    "voice",
    "setting",
    "local_time",
    "place",
    "visible_table",
    "public_places",
    "shift",
    "activity",
    "outfit",
    "posture",
    "expression",
    "gaze",
    "hands",
    "condition",
    "visible_listener",
    "listener",
    "relationship",
    "address",
    "audience",
    "channel",
    "disposition",
    "move",
    "intent",
    "observations",
    "recalled",
    "numbered_report",
    "heard",
)


def estimate_tokens(obj) -> int:
    serialized = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return max(1, round(len(serialized.encode("utf-8")) / 3.2))


def compress_rumor_episodes(episodes: list[dict]) -> tuple[list[dict], int]:
    """Collapse repeated claims sharing one known original_source; never merge unknown origins."""
    seen_origins: dict[tuple[str, str], dict] = {}
    output: list[dict] = []
    compressed = 0
    for ep in episodes:
        origin = ep.get("original_source")
        text_norm = normalize(ep.get("text", ""))
        if ep.get("channel") == "reported_claim" and origin:
            key = (text_norm, str(origin))
            if key in seen_origins:
                existing = seen_origins[key]
                existing["corroboration"] = "single_origin"
                existing["report_count"] = existing.get("report_count", 1) + 1
                compressed += 1
                continue
            item = {**ep, "corroboration": "single_origin", "report_count": 1}
            seen_origins[key] = item
            output.append(item)
        elif ep.get("channel") == "reported_claim" and not origin:
            output.append({**ep, "corroboration": "unverified_unknown_origin"})
        else:
            output.append(ep)
    return output, compressed


def compile_memories(
    conn,
    sid,
    world,
    choice,
    short_term: list[dict],
    *,
    max_items: int = 16,
    max_chars: int = 2800,
) -> tuple[list[dict], dict]:
    """Merge short-term play_memories with long-horizon play_episodes (filtered per viewer)."""
    long_term = knowledge.retrieve_episodes(conn, sid, world, choice, limit=12)
    merged: list[dict] = []
    seen = set()
    candidates = len(short_term) + len(long_term)
    for item in (*short_term, *long_term):
        key = (item.get("minute"), normalize(item.get("text", "")))
        if key in seen:
            continue
        seen.add(key)
        merged.append(item)
    deduped, compressed = compress_rumor_episodes(merged)
    selected: list[dict] = []
    total_chars = 0
    for item in deduped:
        size = len(item.get("text", ""))
        if len(selected) >= max_items or total_chars + size > max_chars:
            continue
        total_chars += size
        selected.append(item)
    stats = {
        "candidates": candidates,
        "selected": len(selected),
        "long_term_hits": len(long_term),
        "compressed_rumors": compressed,
    }
    return selected, stats


def order_for_kv_cache(
    packet: dict, *, stage: Literal["decision", "writer"]
) -> dict:
    """Place stable resident/world prefix fields before dynamic per-turn fields."""
    order = DECISION_KEY_ORDER if stage == "decision" else WRITER_KEY_ORDER
    ordered = {k: packet[k] for k in order if k in packet}
    for k, v in packet.items():
        if k not in ordered:
            ordered[k] = v
    return ordered


def enforce_token_budget(
    packet: dict,
    *,
    limit: int,
    list_key: str,
    preserve_indices: set[int] | None = None,
) -> tuple[dict, dict]:
    """Trim lowest-priority list entries while preserving essentials (heard, address, boundary)."""
    before = estimate_tokens(packet)
    result = dict(packet)
    dropped = 0
    items = list(result.get(list_key) or [])
    if before > limit and items:
        keep_ids = preserve_indices or set()
        # Drop from the middle/oldest non-preserved entries first; keep the newest turn.
        idx = len(items) - 1
        while estimate_tokens({**result, list_key: items}) > limit and len(items) > 1:
            while idx >= 0 and (idx in keep_ids or idx == 0):
                idx -= 1
            if idx < 0:
                break
            items.pop(idx)
            dropped += 1
            idx -= 1
        result[list_key] = items
    after = estimate_tokens(result)
    return result, {
        "estimated_tokens": after,
        "tokens_before_trim": before,
        "token_limit": limit,
        "dropped_items": dropped,
    }
