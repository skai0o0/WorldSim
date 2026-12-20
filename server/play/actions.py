"""Effects, evidence and eligible speakers for one ordered step."""

from ..scene.planner import normalize
from . import (
    addressing,
    conversation,
    courtship,
    discussion,
    intimacy,
    loans,
    money,
    phone,
    relationships,
    space,
)
from .affordances import ActionRegistry
from .clock import World
from .development import experience, traits


class Halt(Exception):
    pass


MOVEMENTS = {
    "sit": "ngồi xuống.",
    "stand": "đứng dậy.",
    "wave": "vẫy tay.",
    "nod": "gật đầu.",
    "shake": "lắc đầu.",
    "smile": "mỉm cười.",
}


def nearby(world, target):
    if not target or target == world.actor or target not in world.residents:
        raise Halt("recipient")
    if target not in world.present(world.me["place"]):
        raise Halt("out_of_range")


def meal(world, target):
    site = world.me["place"]
    price = world.package.meal_price
    if target != world.actor:
        nearby(world, target)
    if world.state["meals"][site] < 1:
        raise Halt("sold_out")
    if world.me["cash"] < price:
        raise Halt("no_funds")
    customer = world.residents[target]
    if target != world.actor:
        tie = customer["ties"].get(world.actor)
        world.emit(
            "offer", world.actor, f"Mời {world.people[target].name} ăn cơm.", target
        )
        if (
            not tie
            or tie["friction"] > 20
            or customer["hunger"] < 30
            or not world.available(target)
            or any(
                m <= world.minute + 15
                and a == target
                and kind in ("finish", "leave", "appointment", "personal_time", "sleep")
                for m, _, a, kind, _ in world.queue
            )
            or world.minute >= 1350
        ):
            world.emit("decline", target, "không nhận lời mời.", world.actor)
            return
        tie.update(
            trust=min(100, tie["trust"] + 1),
            closeness=min(100, tie["closeness"] + 2),
            source={
                "kind": "accepted_meal",
                "at": world.state["at"],
                "source": world.actor,
            },
        )
        world.orders[target] = customer["activity"]
        world.schedule(world.minute + 15, 0, target, world.resume)
    world.me["cash"] -= price
    world.state["meals"][site] -= 1
    customer.update(hunger=5, energy=min(100, customer["energy"] + 6), activity="meal")
    world.emit("meal", target, "nhận phần cơm và ngồi ăn.")
    if target != world.actor:
        experience(world, target, "helped")
        relationships.contact(world, world.actor, target, "accepted_meal")
    if target == world.actor:
        world.advance(15)
        customer.update(activity="rest")


def walk(world, place, trace):
    here = world.me["place"] or world.me["destination"]
    if not place:
        raise Halt("place")
    if world.me["place"] == place:
        raise Halt("already_here")
    duration = world.sites[here].walk + world.sites[place].walk if here != place else 0
    if duration and world.me["energy"] < 4:
        raise Halt("tired")
    if failure := space.exit_site(world, trace):
        raise Halt(failure)
    world.state.pop("zone", None)
    if duration:
        world.state.pop("posture", None)
        world.state.pop("facing", None)
        if world.me["place"]:
            world.emit("leave", world.actor, "rời đi.")
        world.me.update(
            place=None,
            activity="walk",
            destination=place,
            energy=world.me["energy"] - 4,
        )
        world.advance(duration)
    if world.gate and place == world.gate.site and world.minute < world.gate.opens:
        world.emit(
            "closed",
            world.actor,
            "Cửa vẫn đóng.",
            audience=[world.actor],
        )
        world.me.update(activity="waiting")
        return "closed"
    world.me.update(place=place, activity="rest", destination=None)
    world.emit("enter", world.actor, f"Tới {world.sites[place].name}.")


def work(world):
    actor = world.actor
    p = world.people[actor]
    r = world.me
    sh_start, sh_finish = p.effective_hours()
    if (
        p.work != r["place"]
        or p.day_off == world.weekday
        or not sh_start <= world.minute < sh_finish
    ):
        raise Halt("shift")
    minutes = sh_finish - world.minute
    if r["energy"] < 15:
        raise Halt("tired")
    wage = p.wage * minutes // (sh_finish - sh_start)
    r.update(activity="work", outfit=p.outfit + " · " + p.uniform)
    world.emit("work", actor, "vào ca.")
    world.advance(minutes)
    r.update(
        activity="rest",
        outfit=p.outfit,
        cash=r["cash"] + wage,
        energy=max(0, r["energy"] - minutes // 24),
        stress=min(100, r.get("stress", 20) + max(2, minutes // 120)),
    )
    world.emit(
        "pay", actor, f"Hết ca. Nhận {wage:,} đồng.".replace(",", "."), audience=[actor]
    )


def bid(world, target, channel, text, trace, *, initiative=False):
    actor = world.actor
    present = world.present(world.me["place"])
    ids = [target] if target else [i for i in present if i != actor]
    offers = []
    for i in ids:
        r = world.residents[i]
        # In idle time anyone in earshot can be approached, including another NPC.
        listeners = (
            [j for j in present if j != i and j in r["ties"] and world.available(j)]
            if initiative
            else [actor]
        )
        listener = (
            max(
                listeners,
                key=lambda j: r["ties"][j]["closeness"] - r["ties"][j]["friction"],
                default=None,
            )
            if initiative
            else actor
        )
        tie = r["ties"].get(listener, {})
        basis = "addressed" if target else "nearby"
        if not world.available(i) or r["energy"] < 5:
            basis = "occupied"
        elif not target and world.disposition(i, listener)[0] == "guarded":
            basis = "keeping_distance"
        elif initiative and (
            not tie
            or tie["friction"] >= 20
            or r["activity"] == "meal"
            or traits(world, i)["initiative"] < 25
        ):
            basis = "pass"
        else:
            weight = tie.get("closeness", 0) - tie.get("friction", 0)
            if not target:
                weight += (traits(world, i)["initiative"] - 50) // 3
            offers.append((r["activity"] == "meal", -weight, i, listener))
        trace["bids"].append({"id": i, "basis": basis, "listener": listener})
    if not offers:
        return
    _, _, speaker, listener = min(offers)
    audience = present if channel == "room" else sorted((speaker, actor))
    return {
        "speaker": speaker,
        "listener": listener,
        "addressed": bool(target),
        "alternate": sorted(offers)[1][2:] if len(offers) > 1 else None,
        "channel": channel,
        "text": text,
        "audience": audience,
        "initiative": initiative,
    }


def apply(world: World, step, trace):
    kind, target, raw = step["kind"], step.get("target"), step["raw"]
    actor, me = world.actor, world.me
    present = world.present(me["place"])
    if me["place"] in world.zones:
        trace["zone"] = space.zone(world, actor)
        trace["present"] = present
    response, pause = None, None
    if (
        not me["place"]
        and kind not in phone.CONTROLS
        and kind
        not in (
            "mode",
            "message",
            "draft",
            "send",
            "wait",
            "walk",
            "thought",
        )
    ):
        raise Halt("outside")
    if (world.state["glass"] or space.held(world)) and kind in (
        "work",
        "eat",
        "sleep",
        "walk",
    ):
        raise Halt("hands")
    if kind == "interpretation_failed":
        raise Halt(kind)
    if phone.blocked(world, kind):
        raise Halt("line_busy")
    hand = world.state.get("hand_request")
    if kind == "release" and "target" not in step:
        if not hand:
            raise Halt("no_touch")
        target = hand["target"]
    if hand and kind in (
        "walk",
        "move_zone",
        "pick_item",
        "take_empty",
        "sleep",
        "work",
        "take",
        "take_drink",
        "eat",
        "treat",
        "visit",
        "rest",
    ):
        if hand["status"] == "holding":
            raise Halt("release_first")
        courtship.cancel_contact(world, actor, hand["target"])
    if norm_block := REGISTRY.check_norms(world, step):
        raise Halt(norm_block)
    if registered := REGISTRY.lookup(kind):
        response, pause = registered.handler(world, step, trace)
    elif kind == "call":
        line = phone.current(world)
        if not line or line["phase"] != "connected":
            raise Halt("not_connected")
        if target and target != line["target"]:
            raise Halt("wrong_line")
        if not conversation.matches_recipient(world, line["target"], raw, remote=True):
            raise Halt("recipient")
        phone.say(world, actor, raw, trace)
        form = addressing.notice(world, line["target"], raw, kind)
        response = bid(world, line["target"], kind, raw, trace)
        if response:
            phone.scope(world, response)
            if form:
                response["form"] = form
    elif kind in phone.CONTROLS:
        pause = phone.control(world, step, trace, Halt)
    elif kind == "unclear_cash":
        raise Halt("unclear_cash")
    elif kind in money.KINDS:
        nearby(world, target)
        loans.handoff(world, step, trace, Halt)
    elif kind in (
        "ask_date",
        "await_date",
        "withdraw_date",
        "accept_date",
        "decline_date",
        "end_date",
        "ask_hand",
        "hold_hand",
        "release",
    ):
        nearby(world, target)
        failure = courtship.respond(world, kind, target)
        if failure:
            raise Halt(failure)
    elif kind in MOVEMENTS:
        if kind in ("sit", "stand"):
            world.state["posture"] = "Ngồi" if kind == "sit" else "Đứng"
        if kind == "smile":
            world.state.update(
                gesture_until=world.state["at"] + 2, gesture={"expression": "Mỉm cười"}
            )
        world.emit("movement", actor, MOVEMENTS[kind])
    elif kind == "face":
        nearby(world, target)
        world.state.update(facing=target, attention_until=world.state["at"] + 2)
        world.emit(
            "movement", actor, "quay sang " + world.people[target].name + ".", target
        )
    elif kind == "mode":
        if not target or target == actor:
            raise Halt("recipient")
    elif kind in ("message", "draft", "send"):
        if kind == "send":
            draft = world.state["draft"]
            if not draft:
                raise Halt("no_draft")
            target, raw = draft["target"], draft["text"]
        if not target or target == actor or target not in world.people:
            raise Halt("recipient")
        if kind == "draft":
            world.state["draft"] = {"target": target, "text": raw}
        else:
            if not conversation.matches_recipient(world, target, raw, remote=True):
                raise Halt("recipient")
            if kind == "send":
                world.state["draft"] = None
            world.emit("sent", actor, raw, target, audience=[actor])
            world.state["inbox"].append(
                {"target": target, "text": raw, "said_at": world.state["at"]}
            )
            trace["delivery"] = "delivered"
            world.check_mail()
    elif kind in ("room", "whisper"):
        members = None
        if kind == "room":
            address = conversation.resolve(world, step)
            if address["basis"] == "out_of_range":
                raise Halt("out_of_range")
            if address["basis"] == "day_or_person":
                raise Halt("day_or_person")
            if address.get("choices"):
                raise Halt("listener_needed")
            if address["basis"] == "conflict":
                raise Halt("recipient")
            target = address["target"]
            members = address.get("members")
            trace["addressing"] = address
        if target or kind == "whisper":
            nearby(world, target)
        if kind == "whisper" and not conversation.matches_recipient(
            world, target, raw, remote=False
        ):
            raise Halt("recipient")
        audience = present if kind == "room" else [actor, target]
        world.emit(
            kind,
            actor,
            raw,
            target,
            audience=audience,
            addressees=members,
            second=0 if members is not None else None,
        )
        if (
            hand
            and hand["target"] in audience
            and target in (hand["target"], None)
            and courtship.stop_words(raw)
        ):
            courtship.cancel_contact(world, hand["target"], actor)
            trace["decision"] = "stopped_contact"
        elif (
            (cur_int := intimacy.active(world))
            and cur_int["partner"] in audience
            and target in (cur_int["partner"], None)
            and intimacy.stop_words(raw)
        ):
            intimacy.clear(world, actor, cur_int["partner"], reason="stopped")
            world.state.setdefault("touch_refusals", {})[cur_int["partner"]] = world.day
            trace["decision"] = "stopped_intimacy"
        elif members is not None:
            response = discussion.schedule(world, address, raw, audience, trace)
        else:
            form = addressing.notice(world, target, raw, kind)
            response = bid(world, target, kind, raw, trace)
            if response and form:
                response["form"] = form
            if response and kind == "room" and address.get("repeat"):
                response.update(repeat=True, question=address.get("question"))
    elif kind in (
        "take",
        "take_drink",
        "take_empty",
        "drink",
        "put",
        "pour",
        "pick_item",
        "put_item",
        "examine",
    ):
        if failure := space.handle(world, step, trace):
            raise Halt(failure)
    elif kind in ("phone", "gesture", "thought"):
        if kind == "gesture":
            value = normalize(raw)
            world.state["gesture_until"] = world.state["at"] + 2
            world.state["gesture"] = (
                {"expression": "Mỉm cười"} if value.endswith("cười") else {}
            )
        world.emit(kind, actor, raw, audience=[actor] if kind == "thought" else present)
    elif kind == "look":
        names = [world.people[i].name for i in present if i != actor]
        people = (
            ("Có " + ", ".join(names) + " ở đây.") if names else "Không thấy ai ở gần."
        )
        world.emit(
            kind,
            actor,
            people + " " + space.describe(world, actor),
            audience=[actor],
        )
    elif kind == "move_zone":
        if failure := space.crossing(world, step["destination"], trace):
            raise Halt(failure)
    elif kind == "walk":
        pause = walk(world, step["place"], trace)
    elif kind == "work":
        work(world)
    elif kind in (
        "visit",
        "ask_friend",
        "accept_friend",
        "decline_friend",
        "end_friend",
    ):
        nearby(world, target)
        if kind == "visit":
            relationships.visit(world, target)
        else:
            failure = relationships.respond(world, kind, target)
            if failure:
                raise Halt(failure)
    elif kind in ("eat", "treat"):
        meal(world, actor if kind == "eat" else target)
    elif kind in ("wait", "rest", "sleep"):
        minutes = step["minutes"]
        if "stop" in step and (not step["stop"] or step["stop"] == actor):
            raise Halt("recipient")
        if not 1 <= minutes <= 1440:
            raise Halt("duration")
        if kind == "sleep" and me["place"] != world.people[actor].home:
            raise Halt("home")
        world.emit(kind, actor, raw, audience=[actor])
        if kind == "sleep":
            me["activity"] = "sleep"
        if world.advance(
            minutes,
            step.get("stop"),
            cue=step.get("cue", "leave"),
            interrupt=kind == "wait",
        ):
            pause = "condition"
            trace["cue"] = step.get("cue", "leave")
            trace["witnessed"] = step["stop"]
            trace["unspent_minutes"] = minutes - (
                world.state["at"] - trace["started_at"]
            )
        elif world.line_pause and kind == "wait":
            pause = world.line_pause
            trace["unspent_minutes"] = minutes - (
                world.state["at"] - trace["started_at"]
            )
        if kind != "wait":
            me.update(
                energy=min(
                    100, me["energy"] + minutes // (4 if kind == "sleep" else 7)
                ),
                activity="rest",
            )
        world.emit(
            "time", actor, world.clock.strftime("%H:%M · %d/%m"), audience=[actor]
        )
        if (
            kind == "wait"
            and not pause
            and not phone.current(world)
            and minutes >= 10
            and not world.due
            and world.state["at"] - world.state["last_initiative"] >= 60
        ):
            response = bid(world, None, "room", "", trace, initiative=True)
            if response:
                world.state["last_initiative"] = world.state["at"]
    else:
        raise Halt(
            {"invalid": "syntax", "ambiguous": "recipient"}.get(kind, "unsupported")
        )
    phone.attention(world)
    # Never let a delayed message displace a spoken turn, or run on a draft.
    if not pause and world.due and not phone.current(world):
        if kind in ("send", "message"):
            threads = [target] if target in world.due else []
        elif kind in ("wait", "rest", "sleep", "walk", "work", "eat"):
            threads = sorted(world.due, key=lambda i: (world.due[i]["since"], i))
        else:
            threads = []
        for person in threads:
            response = bid(world, person, "message", world.due[person]["text"], trace)
            if response:
                if form := world.due[person].get("form"):
                    response["form"] = form
                response["said_at"] = world.due[person].get(
                    "said_at", world.state["at"]
                )
                del world.due[person]
                break
    return response, pause


def _handle_use_affordance(world: World, step, trace):
    failure = space.use_affordance(
        world, step["object_id"], step["affordance_id"], trace
    )
    if failure:
        raise Halt(failure)
    return None, None


def _handle_toggle_lock(world: World, step, trace):
    failure = space.toggle_lock(world, step.get("zone_name"), step["lock"], trace)
    if failure:
        raise Halt(failure)
    return None, None


def _handle_read_object(world: World, step, trace):
    failure = space.read_object(world, step["item"], trace)
    if failure:
        raise Halt(failure)
    return None, None


def _handle_wear_item(world: World, step, trace):
    failure = space.wear_item(world, step["item"], trace)
    if failure:
        raise Halt(failure)
    return None, None


def _handle_give_item(world: World, step, trace):
    target = step.get("target")
    nearby(world, target)
    failure = space.give_item(world, step.get("item"), target, trace)
    if failure:
        raise Halt(failure)
    return None, None


def _handle_expressive_act(world: World, step, trace):
    text = (step.get("text") or "").strip()
    if not text or len(text) > 160 or any(c in text for c in '"“”*<>'):
        raise Halt("unsupported")
    world.state["gesture_until"] = world.state["at"] + 2
    world.state["gesture"] = {}
    world.emit("movement", world.actor, text)
    return None, None


def _handle_intimacy(world: World, step, trace):
    target = step.get("target")
    nearby(world, target)
    failure = intimacy.propose(world, step["kind"], target, trace)
    if failure:
        raise Halt(failure)
    return None, None


def _handle_stop_intimacy(world: World, step, trace):
    cur = intimacy.active(world)
    hand = world.state.get("hand_request")
    if cur:
        intimacy.clear(world, world.actor, cur["partner"], reason="stopped")
        trace["decision"] = "stopped_intimacy"
        return None, None
    if hand:
        courtship.cancel_contact(world, world.actor, hand["target"])
        trace["decision"] = "stopped_contact"
        return None, None
    raise Halt("no_touch")


REGISTRY = ActionRegistry()
REGISTRY.register("use_affordance", _handle_use_affordance)
REGISTRY.register("toggle_lock", _handle_toggle_lock)
REGISTRY.register("read_object", _handle_read_object)
REGISTRY.register("wear_item", _handle_wear_item)
REGISTRY.register("give_item", _handle_give_item)
REGISTRY.register("expressive_act", _handle_expressive_act)
REGISTRY.register(
    ("ask_close", "ask_embrace", "ask_kiss", "ask_intimate", "ask_explicit"),
    _handle_intimacy,
)
REGISTRY.register("stop_intimacy", _handle_stop_intimacy)
