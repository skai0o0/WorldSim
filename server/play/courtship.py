"""Pair-specific feelings, private offers and short, revocable permission."""

import re

from ..scene.planner import normalize
from .development import traits
from .relationships import attach, pair_key, ready, together


def stop_words(words):
    value = re.sub(r"[,!.…?]+\s*", " ", normalize(words)).strip()
    return bool(
        re.fullmatch(
            r"(?:thôi )?(?:(?:anh|chị|em|bạn)(?: ơi)? )?(?:thôi )?"
            r"(?:(?:buông|thả) (?:tay(?: em| anh| chị| tôi| mình)?(?: ra)?|ra)"
            r"|đừng nắm(?: tay(?: em| anh| chị| tôi| mình)?)?(?: nữa)?|dừng lại"
            r"|(?:em|anh|chị|tôi|mình) (?:không|hông|hổng) muốn nắm tay(?: nữa)?)"
            r"(?: đi| nha| nhé| giùm em| nghen| giùm| được không)?",
            value,
        )
    )


def valid_setup(spec):
    people = {p.id for p in spec.package.people}
    family = {
        pair_key(b.actor, b.target) for b in spec.package.bonds if b.kind == "family"
    }
    seen = set()
    for item in spec.interests:
        a, b = item.owner, item.toward
        if (
            a == b
            or a == spec.actor
            or {a, b} - people
            or (a, b) in seen
            or pair_key(a, b) in family
        ):
            return False
        seen.add((a, b))
    return True


def initialize(world):
    world.interests = {(i.owner, i.toward): i for i in world.spec.interests}
    for (a, b), interest in world.interests.items():
        if b in world.residents[a]["ties"]:
            tie = world.residents[a]["ties"][b]
            if tie.get("attraction") is None:
                tie["attraction"] = interest.attraction


def status(world, a, b):
    return world.state.get("courtships", {}).get(pair_key(a, b))


def family(world, a, b):
    return any(
        world.residents[i]["ties"].get(j, {}).get("kind") == "family"
        for i, j in ((a, b), (b, a))
    )


def feel(world, actor, toward, cause):
    """Capture an experienced act independently of trust or willingness to date."""
    if actor == world.actor:
        return
    tie = world.residents[actor]["ties"].get(toward)
    if not tie:
        return
    interest = world.interests.get((actor, toward))
    if interest and tie.get("attraction") is None:
        tie["attraction"] = interest.attraction
    signs = {
        "company": 1,
        "shared": 1,
        "accepted_meal": 1,
        "care": 1,
        "pressure": -2,
        "hurt": -1,
    }
    amount = signs.get(cause, 0)
    if not amount:
        return
    stamp = "recent_warmth" if amount > 0 else "recent_hurt"
    if tie.get(stamp) == world.day:
        return
    tie[stamp] = world.day
    prior = tie.get("affection", 50)
    tie["affection"] = min(100, max(0, prior + amount))
    changes = {"affection": tie["affection"] - prior}
    # A positive attraction signal is authored by this resident's creator.
    # Kindness cannot turn unknown or absent attraction into desire.
    if interest and interest.attraction > 0 and (cause == "company" or amount < 0):
        old = tie["attraction"]
        limit = min(100, interest.attraction + 8)
        tie["attraction"] = max(0, min(limit, old + amount))
        changes["attraction"] = tie["attraction"] - old
    world.social_log.append(
        {
            "kind": "feelings",
            "actor": actor,
            "target": toward,
            "at": world.state["at"],
            "cause": cause,
            "deltas": changes,
        }
    )


def wants_date(world, actor, other, *, initiate):
    """Only this resident's own evidence may inform a decision."""
    interest = world.interests.get((actor, other))
    if not interest or interest.approach == "unavailable" or not interest.attraction:
        return False
    if initiate and (
        interest.approach != "open" or traits(world, actor)["initiative"] < 45
    ):
        return False
    r = world.residents[actor]
    tie = r["ties"].get(other)
    rule = world.spec.dating_rule
    return bool(
        tie
        and ready(world, actor)
        and r["energy"] >= 25
        and r["hunger"] < 75
        and world.disposition(actor, other)[0] not in ("upset", "guarded")
        and tie["attraction"] is not None
        and tie["attraction"] >= rule.attraction
        and tie["closeness"] >= rule.closeness
        and tie["trust"] >= rule.trust
        and tie["friction"] <= rule.max_friction
        and tie.get("days_together", 0) >= rule.days_together
    )


def note(world, actor, other, kind, words, *, visible=False):
    audience = (
        world.present(world.residents[actor]["place"], actor)
        if visible
        else [actor, other]
    )
    world.emit(
        "contact" if visible else "personal", actor, words, other, audience=audience
    )
    world.social_log.append(
        {"kind": kind, "actor": actor, "target": other, "at": world.state["at"]}
    )


def change(world, a, b, result, line=None):
    previous = status(world, a, b)
    now = world.state["at"]
    entry = {
        "status": result,
        "initiator": a if result == "invited" else previous["initiator"],
        "changed_by": a,
        "at": now,
    }
    if result == "invited":
        lifetime = min(30, 1439 - world.minute)
        entry["expires_at"] = now + lifetime
        world.schedule(world.minute + lifetime, 1, "", world.expire_offer, a, b, now)
    world.state.setdefault("courtships", {})[pair_key(a, b)] = entry
    verb = {
        "invited": "ngỏ ý hẹn hò với",
        "dating": "nhận lời hẹn hò với",
        "declined": "từ chối lời ngỏ của",
        "withdrawn": "rút lại lời ngỏ với",
        "ended": "nói lời chia tay với",
    }[result]
    if line:
        spoken(world, a, b, "date_" + result, line)
    else:
        note(world, a, b, "date_" + result, f"{verb} {world.people[b].name}.")
    if result in ("declined", "ended", "withdrawn"):
        cancel_contact(world, a, b)


def expire_offer(world, a, b, at):
    entry = status(world, a, b)
    if entry and entry["status"] == "invited" and entry["at"] == at:
        entry.update(
            status="expired", at=world.state["at"], changed_by=None, expires_at=None
        )
        world.social_log.append(
            {"kind": "date_expired", "actor": a, "target": b, "at": world.state["at"]}
        )


def propose(world, a, b):
    if b == world.actor:
        world.personal = (a, b, "date_invited")
        return
    change(world, a, b, "invited")
    response = "dating" if wants_date(world, b, a, initiate=False) else "declined"
    if a == world.actor:
        world.personal = (b, a, "date_" + response)
    else:
        change(world, b, a, response)


def after_visit(world, a, b):
    if family(world, a, b) or world.minute >= 1438:
        return False
    entry = status(world, a, b)
    if entry:
        if entry["status"] == "dating":
            for i, j in ((a, b), (b, a)):
                if i != world.actor and world.residents[i]["ties"][j]["friction"] >= 25:
                    change(world, i, j, "ended")
                    break
        return entry["status"] in ("invited", "dating")
    for i, j in ((a, b), (b, a)):
        if i != world.actor and wants_date(world, i, j, initiate=True):
            propose(world, i, j)
            return True
    return False


def respond(world, kind, target):
    a = world.actor
    if family(world, a, target):
        return "family"
    entry = status(world, a, target)
    current = entry["status"] if entry else None
    if kind == "ask_date":
        if current in ("invited", "dating"):
            return "already_asked"
        if current in ("declined", "ended", "withdrawn") and entry["changed_by"] != a:
            return "respect_boundary"
        if not ready(world, target) or world.minute >= 1438:
            return "busy"
        attach(world, a, target)
        initialize(world)
        propose(world, a, target)
    elif kind in ("await_date", "withdraw_date"):
        if current != "invited" or entry["initiator"] != a:
            return "no_outgoing_offer"
        if kind == "withdraw_date":
            change(world, a, target, "withdrawn")
            return
        # A writer outage left the original invitation open. Never replay the offer
        # or extend its deadline. The recipient's circumstances may have changed.
        if not ready(world, target):
            return "busy"
        yes = wants_date(world, target, a, initiate=False)
        world.personal = (target, a, "date_dating" if yes else "date_declined")
    elif kind == "end_date":
        if current != "dating":
            return "no_date"
        change(world, a, target, "ended")
    elif kind in ("accept_date", "decline_date"):
        if current != "invited" or entry["initiator"] != target:
            return "no_date_offer"
        if kind == "accept_date" and not wants_date(world, target, a, initiate=False):
            return "changed_conditions"
        change(world, a, target, "dating" if kind == "accept_date" else "declined")
    else:
        return hand(world, kind, target)


def cancel_contact(world, a, b):
    current = world.state.get("hand_request")
    if not current or {world.actor, current["target"]} != {a, b}:
        return
    world.state.pop("hand_request")
    if current["status"] == "holding":
        note(
            world, a, b, "released", f"buông tay {world.people[b].name}.", visible=True
        )
    else:
        note(
            world,
            a,
            b,
            "cancelled",
            f"dừng lại trước khi nắm tay {world.people[b].name}.",
        )


def on_distress(world, a, b, reaction):
    if reaction not in ("pressure", "hurt"):
        return
    cancel_contact(world, a, b)
    entry = status(world, a, b)
    # No private conversation is manufactured when someone is elsewhere.
    if not entry or not together(world, a, b):
        return
    if entry["status"] == "invited" and entry["initiator"] == a:
        change(world, a, b, "withdrawn")
    elif (
        entry["status"] == "dating" and world.residents[a]["ties"][b]["friction"] >= 12
    ):
        change(world, a, b, "ended")


def expire_contact(world, at):
    request = world.state.get("hand_request")
    if request and request["expires_at"] == at:
        other = request["target"]
        world.state.pop("hand_request")
        if request["status"] == "holding":
            note(
                world,
                other,
                world.actor,
                "released",
                "buông tay " + world.people[world.actor].name + ".",
                visible=True,
            )
        else:
            world.social_log.append(
                {
                    "kind": "permission_expired",
                    "actor": other,
                    "target": world.actor,
                    "at": at,
                }
            )


def hand(world, kind, target):
    a = world.actor
    current = world.state.get("hand_request")
    if kind == "release":
        if not current or current["target"] != target:
            return "no_touch"
        cancel_contact(world, a, target)
        return
    if world.state["glass"] or world.state.get("held_item"):
        return "hands"
    if kind == "hold_hand" and (
        not current
        or current["status"] != "agreed"
        or current["target"] != target
        or current["place"] != world.me["place"]
        or current["expires_at"] <= world.state["at"]
    ):
        return "no_permission"
    if kind == "ask_hand" and current:
        return "hand_pending"
    if world.minute >= 1437 or not ready(world, target):
        return "busy"
    accepted = status(world, a, target)
    preference = world.interests.get((target, a))
    wants = bool(
        preference
        and preference.hand_holding == "ask"
        and accepted
        and accepted["status"] == "dating"
        and world.residents[target]["energy"] >= 35
        and world.residents[target]["hunger"] < 70
        and world.disposition(target, a)[0] not in ("upset", "guarded")
        and world.residents[target]["activity"] == "rest"
        and world.residents[target]["ties"][a]["friction"] == 0
        and not any(
            m <= world.minute + 2 and actor == target
            for m, _, actor, _, _ in world.queue
        )
    )
    if kind == "ask_hand":
        if world.state.get("touch_refusals", {}).get(target) == world.day:
            return "give_space"
        note(
            world,
            a,
            target,
            "ask_hand",
            f"hỏi {world.people[target].name} có muốn nắm tay không.",
        )
        world.personal = (target, a, "agreed_hand" if wants else "refused_hand")
    elif kind == "hold_hand":
        if not wants:
            return "changed_conditions"
        current["status"] = "holding"
        note(
            world,
            a,
            target,
            "held_hand",
            f"nắm tay {world.people[target].name}.",
            visible=True,
        )
    else:
        return "unsupported"


def spoken(world, actor, other, intent, line):
    world.emit("whisper", actor, line, other, audience=[actor, other])
    world.social_log.append(
        {"kind": intent, "actor": actor, "target": other, "at": world.state["at"]}
    )


def publish(world, line):
    """Participant-facing replies take effect only with an approved complete line."""
    speaker, listener, intent = world.personal
    if intent.startswith("date_"):
        change(world, speaker, listener, intent.removeprefix("date_"), line)
        return
    if intent in (
        "agreed_close",
        "refused_close",
        "agreed_kiss",
        "refused_kiss",
        "agreed_intimate",
        "refused_intimate",
        "agreed_explicit",
        "refused_explicit",
        "suggest_private_room",
        "slow_down_intimacy",
    ):
        from . import intimacy

        intimacy.finalize(world, speaker, listener, intent, line)
        return
    spoken(world, speaker, listener, intent, line)
    if intent == "refused_hand":
        world.state.setdefault("touch_refusals", {})[speaker] = world.day
    elif intent == "agreed_hand":
        expires = world.state["at"] + 2
        world.state["hand_request"] = {
            "target": speaker,
            "place": world.me["place"],
            "status": "agreed",
            "expires_at": expires,
        }
        world.schedule(world.minute + 2, 1, "", world.expire_contact, expires)
