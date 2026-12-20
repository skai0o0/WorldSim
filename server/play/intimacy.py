"""Step-by-step, privacy-checked, revocable adult intimacy between consenting residents."""

import re

from ..scene.planner import normalize
from . import courtship, space
from .consent_gate import effective_intimacy_mode
from .development import experience
from .relationships import attach, pair_key, ready

STAGE_ORDER = (
    "close_touch",
    "embrace_kiss",
    "intimate_touch",
    "explicit_intimacy",
    "afterglow",
)
CEILING_LEVEL = {"hand": 0, "kiss": 1, "intimate": 2}
STAGE_MIN_CEILING = {
    "close_touch": 0,
    "embrace_kiss": 1,
    "intimate_touch": 2,
    "explicit_intimacy": 2,
}
STAGE_AFFECTION = {
    "close_touch": 50,
    "embrace_kiss": 55,
    "intimate_touch": 60,
    "explicit_intimacy": 62,
}
ACTION_TO_STAGE = {
    "ask_close": "close_touch",
    "ask_embrace": "embrace_kiss",
    "ask_kiss": "embrace_kiss",
    "ask_intimate": "intimate_touch",
    "ask_explicit": "explicit_intimacy",
}

INTIMACY_STOP_RE = re.compile(
    r"(?:thôi )?(?:khoan đã |đợi đã )?(?:(?:anh|chị|em|bạn)(?: ơi)? )?(?:thôi |khoan đã |đợi đã )?"
    r"(?:(?:dừng|buông|thả|lùi) (?:lại|ra|tay(?: em| anh| chị| tôi| mình)?(?: ra)?)"
    r"|đừng (?:ôm|hôn|chạm|đụng|làm vậy|làm thế)(?: nữa)?"
    r"|(?:em|anh|chị|tôi|mình) (?:chưa sẵn sàng|không muốn|hông muốn|hổng muốn)(?: nữa| tiếp)?)"
    r"(?: đâu| đi| nha| nhé| nghen| giùm| được không)?",
    re.IGNORECASE,
)


def stop_words(words: str) -> bool:
    if courtship.stop_words(words):
        return True
    value = re.sub(r"[,!.…?]+\s*", " ", normalize(words)).strip()
    return bool(INTIMACY_STOP_RE.fullmatch(value))


def active(world) -> dict | None:
    return world.state.get("intimacy")


def clear(world, actor: str, partner: str, *, reason: str = "released", visible: bool = True) -> None:
    current = world.state.pop("intimacy", None)
    if not current:
        return
    courtship.note(
        world,
        actor,
        partner,
        "intimate_withdrawn",
        f"dừng lại và giữ khoảng cách với {world.people[partner].name}.",
        visible=visible,
    )
    world.social_log.append(
        {"kind": "intimate_" + reason, "actor": actor, "target": partner, "at": world.state["at"]}
    )


def _effective_affection(tie: dict) -> int:
    val = tie.get("affection")
    if val is not None:
        return val
    return max(50, (tie.get("attraction") or 0) - 10)


def wants_intimacy(world, target: str, actor: str, stage: str) -> tuple[bool, str | None]:
    interest = world.interests.get((target, actor))
    if not interest or interest.approach == "unavailable" or not interest.attraction:
        return False, "declined"
    ceiling = CEILING_LEVEL.get(getattr(interest, "intimacy_ceiling", "hand"), 0)
    if ceiling < STAGE_MIN_CEILING[stage]:
        return False, "declined"
    if getattr(interest, "requires_dating", True):
        entry = courtship.status(world, actor, target)
        if not entry or entry["status"] != "dating":
            return False, "declined"
    r = world.residents[target]
    tie = r["ties"].get(actor)
    if not tie:
        return False, "declined"
    if (
        world.disposition(target, actor)[0] in ("upset", "guarded")
        or tie["friction"] > 8
        or tie["trust"] < world.spec.dating_rule.trust
        or _effective_affection(tie) < STAGE_AFFECTION[stage]
        or r["energy"] < 20
        or r["hunger"] >= 85
    ):
        return False, "declined"
    # Step-by-step progression: explicit intimacy requires already being close/embracing.
    if stage == "explicit_intimacy":
        cur = active(world)
        if (
            not cur
            or cur.get("partner") != target
            or cur.get("stage") not in ("embrace_kiss", "intimate_touch", "explicit_intimacy")
        ):
            return False, "slow_down"
    return True, None


def _privacy_check(world, actor: str, target: str, stage: str) -> bool:
    site = world.me["place"]
    if not site or site not in world.zones:
        return stage == "close_touch"
    area = space.zone(world, actor)
    zone_obj = world.zones[site][area]
    bystanders = [i for i in world.present(site, actor) if i not in (actor, target)]
    interest = world.interests.get((target, actor))
    pref = getattr(interest, "privacy_preference", "private_room") if interest else "private_room"
    if stage in ("intimate_touch", "explicit_intimacy"):
        if zone_obj.privacy != "private" or bystanders:
            return False
        return not (
            pref == "private_locked"
            and zone_obj.lockable
            and not space.is_locked(world, site, area)
        )
    return not (stage == "embrace_kiss" and bystanders and pref != "any_quiet")


def propose(world, action_kind: str, target: str, trace: dict) -> str | None:
    actor = world.actor
    if courtship.family(world, actor, target):
        return "family"
    if world.people[actor].age < 18 or world.people[target].age < 18:
        return "adults_only"
    if world.state.get("glass") or world.state.get("held_item"):
        return "hands"
    stage = ACTION_TO_STAGE[action_kind]
    mode = effective_intimacy_mode(world.spec, world.state)
    if mode == "general" and stage != "close_touch":
        return "policy_ceiling"
    if world.state.get("touch_refusals", {}).get(target) == world.day:
        return "give_space"
    if not ready(world, target):
        return "busy"
    attach(world, actor, target)
    courtship.initialize(world)

    trace["intimacy_check"] = {
        "stage": stage,
        "mode": mode,
        "partner": target,
    }
    if not _privacy_check(world, actor, target, stage):
        world.personal = (target, actor, "suggest_private_room")
        world.state["pending_intimacy"] = {
            "stage": stage,
            "target": target,
            "mode": mode,
            "outcome": "suggest_private_room",
        }
        trace["intimacy_check"]["outcome"] = "privacy_needed"
        return None

    allowed, reason = wants_intimacy(world, target, actor, stage)
    if not allowed and reason == "slow_down":
        world.personal = (target, actor, "slow_down_intimacy")
        world.state["pending_intimacy"] = {
            "stage": stage,
            "target": target,
            "mode": mode,
            "outcome": "slow_down",
        }
        trace["intimacy_check"]["outcome"] = "slow_down"
        return None

    intent_prefix = {
        "close_touch": "close",
        "embrace_kiss": "kiss",
        "intimate_touch": "intimate",
        "explicit_intimacy": "explicit",
    }[stage]
    intent = f"{'agreed' if allowed else 'refused'}_{intent_prefix}"
    world.personal = (target, actor, intent)
    world.state["pending_intimacy"] = {
        "stage": stage,
        "target": target,
        "mode": mode,
        "outcome": "agreed" if allowed else "refused",
    }
    trace["intimacy_check"]["outcome"] = "agreed" if allowed else "refused"
    return None


def finalize(world, speaker: str, listener: str, intent: str, line: str) -> None:
    """Commit intimacy state ONLY after an approved complete line is produced."""
    pending = world.state.pop("pending_intimacy", None) or {}
    stage = pending.get("stage", "close_touch")
    mode = pending.get("mode") or effective_intimacy_mode(world.spec, world.state)
    now = world.state["at"]
    site = world.me["place"]
    area = space.zone(world, listener) if site in world.zones else None

    courtship.spoken(world, speaker, listener, intent, line)
    if intent.startswith("refused_"):
        world.state.setdefault("touch_refusals", {})[speaker] = world.day
        world.social_log.append(
            {"kind": intent, "actor": speaker, "target": listener, "at": now}
        )
        return
    if intent in ("suggest_private_room", "slow_down_intimacy"):
        return

    if stage == "explicit_intimacy":
        duration = 20
        world.state["intimacy"] = {
            "partner": speaker,
            "place": site,
            "zone": area,
            "stage": "afterglow",
            "status": "active",
            "started_at": now,
            "expires_at": now + 60,
        }
        if mode == "romantic_fade":
            world.emit(
                "personal",
                listener,
                "Đèn trong phòng khẽ dịu xuống; hai người ở lại bên nhau trong khoảng lặng riêng tư.",
                speaker,
                audience=[listener, speaker],
            )
        world.advance(duration)
        for person_id in (speaker, listener):
            r = world.residents[person_id]
            r["stress"] = max(0, r.get("stress", 20) - 18)
            r["social"] = min(100, r.get("social", 55) + 16)
            r["energy"] = max(10, r["energy"] - 6)
            if person_id != world.actor:
                tie = r["ties"].get(listener)
                if tie:
                    tie["affection"] = min(100, _effective_affection(tie) + 3)
                    tie["closeness"] = min(100, tie["closeness"] + 3)
                    tie["source"] = {"kind": "intimate", "at": now, "source": listener}
                experience(world, person_id, "care")
        # Record a private shared secret entry in state beliefs.
        secret_key = f"intimate_{pair_key(speaker, listener)}"
        holders = sorted((speaker, listener))
        world.state.setdefault("secret_holders", {})[secret_key] = holders
        for owner in holders:
            world.state.setdefault("beliefs", {}).setdefault(owner, {})[
                f"secret:{secret_key}"
            ] = {
                "subject": speaker,
                "kind": "secret_held",
                "polarity": "protected",
                "confidence": 100,
                "immediate_speaker": speaker,
                "original_source": speaker,
                "updated_at": world.state["at"],
                "day": world.day,
                "payload": {"secret_id": secret_key, "stakes": "relationship"},
            }
    else:
        world.state["intimacy"] = {
            "partner": speaker,
            "place": site,
            "zone": area,
            "stage": stage,
            "status": "active",
            "started_at": now,
            "expires_at": now + (15 if stage == "close_touch" else 20),
        }
        r = world.residents[speaker]
        r["stress"] = max(0, r.get("stress", 20) - 6)
        r["social"] = min(100, r.get("social", 55) + 6)
        if stage in ("embrace_kiss", "intimate_touch"):
            tie = r["ties"].get(listener)
            if tie:
                tie["affection"] = min(100, _effective_affection(tie) + 1)
                tie["source"] = {"kind": "intimate", "at": now, "source": listener}
    world.social_log.append(
        {"kind": intent, "actor": speaker, "target": listener, "at": now}
    )
