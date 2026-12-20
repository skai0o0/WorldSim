"""Multi-hop attributed rumor propagation with strict origin deduplication."""

from . import development, knowledge


def record_shareable_claim(
    world,
    viewer: str,
    claim_id: str,
    text: str,
    *,
    immediate_speaker: str | None,
    original_source: str | None,
    topic_tags: list[str] | None = None,
    subject: str | None = None,
    sensitivity: str = "open",
) -> None:
    """Record one shareable (non-secret) claim in viewer's personal rumor pool."""
    if sensitivity != "open":
        return
    pool = world.state.setdefault("rumor_pool", {}).setdefault(viewer, {})
    entry = pool.setdefault(
        claim_id,
        {
            "claim_id": claim_id,
            "subject": subject or claim_id,
            "text": text,
            "topic_tags": topic_tags or knowledge.extract_tags(text),
            "immediate_speakers": [],
            "known_origins": [],
            "unknown_origin_count": 0,
            "relayed_to": [],
        },
    )
    if immediate_speaker and immediate_speaker not in entry["immediate_speakers"]:
        entry["immediate_speakers"].append(immediate_speaker)
    if original_source:
        if original_source not in entry["known_origins"]:
            entry["known_origins"].append(original_source)
    else:
        entry["unknown_origin_count"] += 1
    entry["original_source"] = (
        entry["known_origins"][0] if len(entry["known_origins"]) == 1 else None
    )


def maybe_capture_public_event(world, event: dict, audience: list[str]) -> None:
    """Auto-capture notable public workplace/street sightings as shareable claims."""
    kind = event.get("kind")
    if kind not in ("closed", "gate_open", "give_item", "wear", "affordance"):
        return
    # Private/self events stay out of rumor propagation.
    if len(audience) < 2:
        return
    source = event.get("source")
    if not source:
        return
    claim_id = f"{kind}:{event.get('at')}:{source}"
    text = f"{world.people[source].name} {event.get('text', '').strip()}"
    for viewer in audience:
        record_shareable_claim(
            world,
            viewer,
            claim_id,
            text,
            immediate_speaker=source,
            original_source=source,
            subject=source,
        )


def _format_relay(world, text: str, attributed_origin: str | None) -> str:
    if attributed_origin and attributed_origin in world.people:
        name = world.people[attributed_origin].name
        return f"Nghe {name} nói: {text}"
    return f"Có nghe ai đó kể: {text}"


def relay_claim(
    world,
    speaker: str,
    listener: str,
    claim_id: str,
    *,
    attribute: bool | None = None,
) -> dict | None:
    """Relay one specific claim from speaker to listener and update listener's beliefs."""
    pool = world.state.get("rumor_pool", {}).get(speaker, {})
    claim = pool.get(claim_id)
    if not claim or listener in claim.get("relayed_to", []):
        return None
    discretion = development.traits(world, speaker).get("discretion", 50)
    if attribute is None:
        attribute = discretion <= 55
    known_origins = claim.get("known_origins", [])
    attributed_origin = (
        known_origins[0] if attribute and len(known_origins) == 1 else None
    )
    relayed_text = _format_relay(world, claim["text"], attributed_origin)
    claim.setdefault("relayed_to", []).append(listener)

    record_shareable_claim(
        world,
        listener,
        claim_id,
        claim["text"],
        immediate_speaker=speaker,
        original_source=attributed_origin,
        topic_tags=claim.get("topic_tags"),
        subject=claim.get("subject"),
    )
    receipt = world.emit(
        "rumor",
        speaker,
        relayed_text,
        listener,
        audience=[speaker, listener],
    )
    # Attach attribution metadata on the emitted receipt dict for knowledge.record_episodes.
    raw_event, _ = world.receipts[-1]
    raw_event["claim_id"] = claim_id
    raw_event["original_source"] = attributed_origin
    raw_event["unattributed"] = attributed_origin is None
    knowledge.consolidate_beliefs(world)
    return {
        "claim_id": claim_id,
        "speaker": speaker,
        "listener": listener,
        "attributed_origin": attributed_origin,
        "text": relayed_text,
        "receipt": receipt.at,
    }


def maybe_relay_rumor(world, speaker: str, listener: str) -> dict | None:
    """Allow an autonomous resident to share at most one non-secret claim during a visit."""
    if speaker == world.actor or speaker not in world.residents:
        return None
    discretion = development.traits(world, speaker).get("discretion", 50)
    if discretion >= 75:
        return None
    tie = world.residents[speaker]["ties"].get(listener)
    if not tie or tie["trust"] < 45 or tie["friction"] > 15:
        return None
    pool = world.state.get("rumor_pool", {}).get(speaker, {})
    for claim_id, claim in sorted(pool.items()):
        if listener in claim.get("relayed_to", []):
            continue
        if claim.get("subject") == listener:
            continue
        return relay_claim(world, speaker, listener, claim_id)
    return None
