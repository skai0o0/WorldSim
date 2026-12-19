"""In-person time together and explicit friendship offers on the playable clock."""

from ..life.state import digest
from .development import experience, traits


def pair_key(a, b):
    return "|".join(sorted((a, b)))


def bond(world, a, b):
    return world.state.get("friendships", {}).get(pair_key(a, b), {})


def relationship(world, a, b, *, private):
    tie = world.residents[a]["ties"].get(b)
    if not tie:
        return None
    result = {k: tie[k] for k in ("kind", "trust", "closeness", "friction")}
    if private and (state := bond(world, a, b)):
        result["friendship"] = state["status"]
        result["initiated_by"] = "self" if state["initiator"] == a else "listener"
    if private and (dating := world.state.get("courtships", {}).get(pair_key(a, b))):
        result["courtship"] = dating["status"]
        result["invited_by"] = "self" if dating["initiator"] == a else "listener"
    return result


def connections(world, a):
    for b, tie in sorted(world.residents[a]["ties"].items()):
        state = bond(world, a, b)
        terms = (
            world.address_view(a)
            if b == world.actor
            else world.terms(a, b, not together(world, a, b))
        )
        source = tie["source"]
        yield {
            "target": b,
            "affection": tie.get("affection"),
            "courtship": world.state.get("courtships", {}).get(pair_key(a, b)),
            **{
                k: tie[k]
                for k in ("kind", "trust", "closeness", "friction", "attraction")
            },
            "self_term": terms["self_term"],
            "address_term": terms["address_term"],
            "days_together": tie.get("days_together", 0),
            "friendship": state.get(
                "status", "existing" if tie["kind"] == "friend" else "none"
            ),
            "initiator": state.get("initiator"),
            "changed_at": state.get("at"),
            "source": source.get("kind") if source else None,
        }


def together(world, a, b):
    return (
        b in world.present(world.residents[a]["place"], a)
        and world.residents[a]["activity"] != "sleep"
    )


def attach(world, a, b):
    # A real introduction is sufficient for a contact, never for friendship.
    for actor, target in [(a, b), (b, a)]:
        ties = world.residents[actor]["ties"]
        if target not in ties:
            terms = world.base_terms(actor, target, False)
            ties[target] = {
                "kind": "acquaintance",
                "trust": 40,
                "closeness": 20,
                "friction": 0,
                "attraction": None,
                "source": None,
                "own": terms["self_term"],
                "other": terms["address_term"],
            }


def eligible_pair(world, a, b):
    return all(
        world.residents[i]["ties"].get(j, {}).get("kind") not in ("family", "friend")
        for i, j in ((a, b), (b, a))
    )


def contact(world, a, b, kind):
    """Only a completed joint activity can count toward time spent together."""
    from .courtship import feel

    attach(world, a, b)
    for actor, other in ((a, b), (b, a)):
        tie = world.residents[actor]["ties"][other]
        if (
            kind == "company"
            or actor == a
            and kind == "shared"
            or actor == b
            and kind == "accepted_meal"
        ):
            feel(world, actor, other, kind)
        first = tie.get("last_contact") != world.day
        if first:
            tie["last_contact"] = world.day
            tie["days_together"] = tie.get("days_together", 0) + 1
        if kind == "company":
            tie["last_visit"] = world.day
            experience(world, actor, "company")
            if first and actor != world.actor:
                tie["closeness"] = min(100, tie["closeness"] + 2)
                if tie["kind"] == "acquaintance":
                    tie["trust"] = min(60, tie["trust"] + 1)
                tie["source"] = {"kind": kind, "at": world.state["at"], "source": other}
    world.social_log.append(
        {"kind": kind, "actor": a, "target": b, "at": world.state["at"]}
    )


def qualifies(world, a, b):
    rule = world.spec.friendship_rule
    tie = world.residents[a]["ties"].get(b)
    return bool(
        tie
        and tie["trust"] >= rule.trust
        and tie["friction"] <= rule.max_friction
        and tie["closeness"] >= rule.closeness
        and tie.get("days_together", 0) >= rule.days_together
    )


def willing(world, a, b, *, initiate):
    # This decision has no access to the other person's feelings, score or goals.
    r = world.residents[a]
    return (
        a != world.actor
        and a not in world.spec.private_circle
        and qualifies(world, a, b)
        and r["energy"] >= 15
        and r["hunger"] < 85
        and world.disposition(a, b)[0] not in ("guarded", "upset")
        and (not initiate or traits(world, a)["initiative"] >= 35)
    )


def exchange(world, a, b, status):
    log = world.state.setdefault("friendships", {})
    now = world.state["at"]
    previous = bond(world, a, b)
    initiator = a if status in ("offered", "ended") else previous["initiator"]
    entry = {"initiator": initiator, "at": now, "status": status}
    if status in ("declined", "ended"):
        entry["retry_at"] = now + world.spec.friendship_rule.cooldown_days * 1440
        if status == "declined":
            owner, other = (
                (initiator, a) if initiator != world.actor else (a, initiator)
            )
            tie = world.residents[owner]["ties"][other]
            tie["closeness"] = max(0, tie["closeness"] - 3)
            tie["source"] = {"kind": "declined", "at": now, "source": other}
            if owner == initiator:
                experience(world, initiator, "rejected")
    log[pair_key(a, b)] = entry
    verb = {
        "offered": "ngỏ ý làm bạn với",
        "accepted": "nhận lời làm bạn với",
        "declined": "từ chối lời kết bạn của",
        "ended": "nói rõ là muốn dừng tình bạn với",
    }[status]
    world.emit("friendship", a, f"{verb} {world.people[b].name}.", b, audience=[a, b])
    world.social_log.append({"kind": status, "actor": a, "target": b, "at": now})


def ask(world, a, b):
    exchange(world, a, b, "offered")
    if b != world.actor:
        exchange(
            world,
            b,
            a,
            "accepted" if willing(world, b, a, initiate=False) else "declined",
        )


def consider(world, a, b):
    if not eligible_pair(world, a, b) or not together(world, a, b):
        return
    state = bond(world, a, b)
    if state and (
        state["status"] != "declined"
        or (world.actor in (a, b) and state["initiator"] != world.actor)
        or state["retry_at"] > world.state["at"]
        or state["at"] // 1440 + 1 >= world.day
    ):
        return
    for i, j in [(a, b), (b, a)]:
        if willing(world, i, j, initiate=True):
            ask(world, i, j)
            return


def respond(world, kind, target):
    a = world.actor
    state = bond(world, a, target)
    status = state.get("status")
    if not eligible_pair(world, a, target):
        return "existing_role"
    if kind == "ask_friend":
        if status in ("accepted", "offered"):
            return "already_asked"
        if status and state["retry_at"] > world.state["at"]:
            return "give_space"
        if not ready(world, target):
            return "busy"
        attach(world, a, target)
        ask(world, a, target)
    elif kind == "end_friend":
        if status != "accepted":
            return "no_friendship"
        exchange(world, a, target, "ended")
    else:
        if status != "offered" or state["initiator"] != target:
            return "no_invite"
        if kind == "accept_friend" and (
            not ready(world, target) or not willing(world, target, a, initiate=False)
        ):
            return "changed_conditions"
        exchange(
            world, a, target, "accepted" if kind == "accept_friend" else "declined"
        )


def ready(world, actor):
    r = world.residents[actor]
    return r["activity"] == "rest" and r["energy"] >= 12 and r["hunger"] < 85


def can_visit(world, actor, other):
    hand = world.state.get("hand_request")
    if hand and hand["target"] == actor:
        return False
    if not ready(world, actor) or world.minute + 10 >= 1440:
        return False
    if any(m <= world.minute + 10 and a == actor for m, _, a, _, _ in world.queue):
        return False
    person = world.residents[actor]
    tie = person["ties"].get(other, {})
    return (
        world.disposition(actor, other)[0] not in ("guarded", "upset")
        and tie.get("last_visit") != world.day
        and tie.get("friction", 0) <= 5 + traits(world, actor)["patience"] // 4
        and (traits(world, actor)["initiative"] >= 20 or tie.get("closeness", 0) >= 60)
    )


def start_visit(world, a, b):
    world.emit("visit", a, f"ngồi trò chuyện với {world.people[b].name}.", b)
    for actor in (a, b):
        if actor != world.actor:
            world.residents[actor]["activity"] = "visit"
    world.schedule(world.minute + 10, 0, b, world.finish_visit, a)


def visit(world, target):
    if not can_visit(world, target, world.actor):
        world.emit(
            "decline",
            target,
            "không nhận lời ngồi chơi.",
            world.actor,
            audience=[world.actor, target],
        )
        return
    start_visit(world, world.actor, target)
    world.advance(10)


def evening(world):
    # Prefer people the speaker knows but has not spent time with lately.
    # Each decision uses only personal ties and the people visibly at rest here.
    people = sorted(
        (a for a in world.residents if a != world.actor),
        key=lambda i: digest([world.package.seed, world.day, i]),
    )
    for a in people:
        r = world.residents[a]
        if not ready(world, a) or traits(world, a)["initiative"] < 35:
            continue
        options = [
            b
            for b in world.present(r["place"], a)
            if b not in (a, world.actor)
            and world.residents[b]["activity"] == "rest"
            and b in r["ties"]
            and can_visit(world, a, b)
        ]
        if not options:
            continue
        b = min(
            options,
            key=lambda i: (
                r["ties"][i].get("last_contact", 0),
                -r["ties"][i]["closeness"],
                i,
            ),
        )
        if can_visit(world, b, a):
            start_visit(world, a, b)
