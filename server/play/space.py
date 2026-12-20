"""Resident play uses the creator's room graph and finite, local objects."""

import re

from ..life.rules import effective_zone_access, role_matches
from ..scene.planner import normalize
from .contracts import TableView


def permitted(person, site, zone, *, minute=None, access_rules=()):
    if access_rules and minute is not None:
        return effective_zone_access(person, site, zone, minute, access_rules)
    return {
        "public": True,
        "staff": person.work == site.id,
        "home": person.home == site.id,
        "listed": person.id in zone.allowed,
        "closed": False,
    }[zone.access]


def is_locked(world, site_id, zone_id):
    rooms = world.zones.get(site_id, {})
    zone_obj = rooms.get(zone_id)
    if zone_obj is None:
        return False
    return bool(world.state.get("locks", {}).get(f"{site_id}:{zone_id}", zone_obj.locked))


def can_lock(world, actor, site, zone_obj):
    if not zone_obj.lockable:
        return False
    return (
        permitted(
            world.people[actor],
            site,
            zone_obj,
            minute=world.minute,
            access_rules=world.package.access_rules,
        )
        or zone(world, actor, site.id) == zone_obj.id
    )


def initialize(world):
    world.stations = {}
    world.zones = {}
    for site in world.package.places:
        if not site.zones:
            continue
        world.zones[site.id] = {z.id: z for z in site.zones}
        # A station is a preference. It cannot bypass an authored closed or restricted passage,
        # while runtime door locks during play do not evict occupants already inside a room.
        for z in site.zones:
            for actor in z.stations:
                static_allowed = {
                    cand.id
                    for cand in site.zones
                    if permitted(
                        world.people[actor],
                        site,
                        cand,
                        minute=world.minute,
                        access_rules=world.package.access_rules,
                    )
                    and not cand.locked
                }
                if z.id in site.reached(static_allowed):
                    world.stations[site.id, actor] = z.id


def routes(world, actor, site, origin=None):
    if not site.zones:
        return {}
    allowed = {
        z.id
        for z in site.zones
        if permitted(
            world.people[actor],
            site,
            z,
            minute=world.minute,
            access_rules=world.package.access_rules,
        )
        and (z.id == origin or not is_locked(world, site.id, z.id))
    }
    return site.reached(allowed, origin)


def paths(world):
    site = world.sites.get(world.me["place"])
    return routes(world, world.actor, site, zone(world, world.actor)) if site else {}


def zone(world, actor, site=None):
    site = site or world.residents[actor]["place"]
    if site not in world.zones:
        return None
    if actor == world.actor and world.state.get("zone"):
        return world.state["zone"]
    trip = world.journeys.get(actor)
    if trip and trip["site"] == site:
        return trip["zone"]
    if actor != world.actor and (site, actor) in world.stations:
        return world.stations[site, actor]
    return world.sites[site].zones[0].id


def label(world, actor):
    place = world.residents[actor]["place"]
    return world.zones[place][zone(world, actor)].name if place in world.zones else None


def crossing(world, destination, trace):
    actor = world.actor
    me = world.me
    place = me["place"]
    rooms = world.zones.get(place, {})
    target = next(
        (z.id for z in rooms.values() if normalize(z.name) == normalize(destination)),
        None,
    )
    if not target:
        return "unknown_zone"
    origin = zone(world, actor)
    if target == origin:
        return "already_here"
    route = paths(world).get(target)
    if not route:
        unlocked_allowed = {
            z.id
            for z in world.sites[place].zones
            if permitted(
                world.people[actor],
                world.sites[place],
                z,
                minute=world.minute,
                access_rules=world.package.access_rules,
            )
        }
        if target in world.sites[place].reached(unlocked_allowed, origin):
            return "zone_locked"
        return "zone_restricted"
    trace["route"] = {"site": place, "zones": [origin, *route], "minutes": len(route)}
    world.state.pop("posture", None)
    world.state.pop("facing", None)
    for nxt in route:
        world.emit("leave_zone", actor, "rời khỏi " + label(world, actor) + ".")
        me.update(place=None, activity="walk", destination=place)
        world.advance(1)
        me.update(place=place, activity="rest", destination=None)
        world.state["zone"] = nxt
        world.emit("enter_zone", actor, "tới " + rooms[nxt].name + ".")
    return None


def exit_site(world, trace):
    place = world.me["place"]
    if place in world.zones:
        entry = world.sites[place].zones[0]
        if zone(world, world.actor) != entry.id:
            return crossing(world, entry.name, trace)


def stock(world, place, area):
    state = world.state
    if area is None:
        return {
            "water": state["water"].get(place, 0),
            "empty": state.get("empty_glasses", {}).get(place, 0),
            "refills": 0,
        }
    original = world.zones[place][area]
    return dict(
        state.get("tables", {})
        .get(place, {})
        .get(
            area,
            {
                "water": original.water,
                "refills": original.refills,
                "empty": 0,
            },
        )
    )


def supply(world):
    totals = world.state["water"].copy()
    for place, zones in world.zones.items():
        totals[place] = sum(stock(world, place, z)["water"] for z in zones)
    return totals


def objects(world, place, area):
    moved = world.state.get("moved", {}).get(place, {})
    for z in world.sites[place].zones:
        for item in z.objects:
            if moved.get(item.id, z.id) == area:
                yield item


def held(world):
    return world.state.get("held_item")


def table(world, actor):
    place = world.residents[actor]["place"]
    if not place:
        return None
    area = zone(world, actor)
    return TableView(
        **stock(world, place, area),
        objects=list(objects(world, place, area)),
        held=held(world) if actor == world.actor else None,
    )


def visible(world, actor):
    here = table(world, actor)
    if not here:
        return {}
    return {
        "zone": label(world, actor),
        "water_glasses": here.water,
        "empty_glasses": here.empty,
        "pitcher_servings": here.refills,
        "objects": [item.name for item in here.objects],
    }


def describe(world, actor):
    here = table(world, actor)
    parts = []
    if here.water:
        parts.append(f"{here.water} ly nước")
    if here.empty:
        parts.append(f"{here.empty} ly rỗng")
    if here.refills:
        parts.append(f"bình nước còn rót được {here.refills} ly")
    parts.extend(item.name for item in here.objects)
    return "Trên bàn có " + ", ".join(parts) + "." if parts else "Trên bàn không có gì."


def requested(choice):
    if not choice["addressed"] or choice["channel"] not in ("room", "whisper"):
        return False
    question = normalize(choice["text"])
    # The planner has already resolved the vocative. Match one immediate request.
    question = re.sub(r"^[\w ]{1,35} ơi[, ]+", "", question)
    return bool(
        re.fullmatch(
            r"(?:(?:anh|chị|cô|chú|em|bạn) )?(?:có thể )?(?:rót|châm)(?: thêm)? "
            r"(?:(?:giùm|giúp|dùm) (?:em|anh|chị|con|tôi|mình) (?:một )?(?:ly )?nước"
            r"|(?:một )?(?:ly )?nước (?:giùm|giúp|dùm) (?:em|anh|chị|con|tôi|mình))"
            r"(?: nha| nhé| nghen| với| đi| được không| được hông)?(?: ạ)?",
            question,
        )
    )


def can_refill(world, choice):
    speaker, listener = choice["speaker"], choice["listener"]
    if (
        not requested(choice)
        or listener != world.actor
        or speaker not in world.present(world.me["place"])
    ):
        return False
    surface = table(world, speaker)
    r = world.residents[speaker]
    return bool(
        surface.empty
        and surface.refills
        and r["activity"] in ("rest", "work")
        and r["energy"] >= 15
        and r["hunger"] < 85
        and not world.state.get("hand_request")
        and not world.state.get("phone_call")
        and world.disposition(speaker, listener)[0] not in ("guarded", "upset")
    )


def refill(world, choice, trace):
    if not can_refill(world, choice):
        return False
    speaker = choice["speaker"]
    place = world.residents[speaker]["place"]
    area = zone(world, speaker)
    before = stock(world, place, area)
    after = {
        "water": before["water"] + 1,
        "empty": before["empty"] - 1,
        "refills": before["refills"] - 1,
    }
    world.state.setdefault("tables", {}).setdefault(place, {})[area] = after
    # A private request may lead to a publicly visible act. No listener is attributed.
    witnesses = world.present(place, speaker)
    world.emit(
        "refill",
        speaker,
        "rót đầy một ly nước rồi đặt lại trên bàn.",
        audience=witnesses,
        second=choice.get("second"),
    )
    trace["surface"] = {
        "site": place,
        "zone": area,
        "before": before,
        "after": after,
        "witnesses": witnesses,
    }
    return True


def handle(world, step, trace):
    kind, raw = step["kind"], step["raw"]
    state = world.state
    actor = world.actor
    site = world.me["place"]
    area = zone(world, actor)
    now = stock(world, site, area)
    before = now.copy()
    glass = state["glass"]
    item = held(world)
    if kind in ("take", "take_drink", "take_empty", "pick_item") and (item or glass):
        return "hands"
    if kind in ("take", "take_drink", "take_empty"):
        key = "empty" if kind == "take_empty" else "water"
        if not now[key]:
            return "no_empty" if key == "empty" else "no_water"
        now[key] -= 1
        state["glass"] = "empty" if key == "empty" else "full"
    if kind in ("drink", "take_drink"):
        if state["glass"] != "full":
            return "empty"
        state["glass"] = "empty"
    elif kind == "pour":
        if glass != "empty":
            return "need_empty"
        if not now["refills"]:
            return "no_pitcher"
        now["refills"] -= 1
        state["glass"] = "full"
    elif kind == "put":
        if not glass:
            return "no_glass"
        now["water" if glass == "full" else "empty"] += 1
        state["glass"] = None
    if kind in ("pick_item", "put_item", "examine"):
        name = normalize(step["item"])
        carried = item and normalize(item["name"]) == name
        if kind == "put_item":
            if not carried:
                return "not_held"
            state["moved"][site][item["id"]] = area
            state.pop("held_item")
            trace["object"] = item["id"]
        else:
            obj = next(
                (x for x in objects(world, site, area) if normalize(x.name) == name),
                None,
            )
            if kind == "examine" and (obj or carried):
                info = obj.model_dump() if obj else item
                text = (
                    info["name"]
                    + " · "
                    + (info["description"] or "Không thấy gì đặc biệt.")
                )
                world.emit("examine", actor, text, audience=[actor])
                trace["object"] = info["id"]
                return
            if not obj:
                return "object_missing"
            if not obj.portable:
                return "fixed_object"
            # Allocate mutable placement only on the first real pickup.
            state.setdefault("moved", {}).setdefault(site, {})[obj.id] = None
            state["held_item"] = obj.model_dump()
            trace["object"] = obj.id
    if now != before:
        if area is None:
            state["water"][site] = now["water"]
            state.setdefault("empty_glasses", {})[site] = now["empty"]
        else:
            state.setdefault("tables", {}).setdefault(site, {})[area] = now
    trace["surface"] = {
        "site": site,
        "zone": area,
        "before": before,
        "after": now,
        "glass": state["glass"],
    }
    world.emit(kind, actor, raw, audience=[actor])
    others = [i for i in world.present(site, actor) if i != actor]
    if others:
        description = {
            "take": "cầm ly nước lên.",
            "take_empty": "cầm ly rỗng lên.",
            "take_drink": "nhấc ly nước lên uống.",
            "drink": "uống nước.",
            "pour": "rót nước vào ly.",
            "put": "đặt ly xuống bàn.",
            "pick_item": f"cầm {step.get('item', '')} lên.",
            "put_item": f"đặt {step.get('item', '')} xuống bàn.",
        }[kind]
        world.emit(kind, actor, description, audience=others)


def find_object(world, site, area, *, object_id=None, name=None):
    item = held(world)
    if item and (
        (object_id and item["id"] == object_id)
        or (name and normalize(item["name"]) == name)
    ):
        for z in world.sites[site].zones:
            for obj in z.objects:
                if obj.id == item["id"]:
                    return obj, True
    for obj in objects(world, site, area):
        if (object_id and obj.id == object_id) or (
            name and normalize(obj.name) == name
        ):
            return obj, False
    return None, False


def toggle_lock(world, target_zone_name, lock, trace):
    actor = world.actor
    place = world.me["place"]
    rooms = world.zones.get(place, {})
    if not rooms:
        return "unknown_zone"
    origin = zone(world, actor)
    site_obj = world.sites[place]
    if target_zone_name:
        target = next(
            (
                z
                for z in rooms.values()
                if normalize(z.name) == normalize(target_zone_name)
            ),
            None,
        )
        if not target:
            return "unknown_zone"
        origin_obj = rooms[origin]
        if (
            target.id != origin
            and target.id not in origin_obj.links
            and origin not in target.links
        ):
            return "out_of_range"
    else:
        target = rooms[origin]
    if not target.lockable:
        return "not_lockable"
    if not can_lock(world, actor, site_obj, target):
        return "zone_restricted"
    currently = is_locked(world, place, target.id)
    if currently == lock:
        return "already_locked" if lock else "already_unlocked"
    world.state.setdefault("locks", {})[f"{place}:{target.id}"] = lock
    trace["lock"] = {"site": place, "zone": target.id, "locked": lock}
    verb = "khóa cửa " if lock else "mở khóa cửa "
    world.emit("lock", actor, verb + target.name + ".")
    return None


def read_object(world, item_name, trace):
    actor = world.actor
    site = world.me["place"]
    if not site or site not in world.zones:
        return "object_missing"
    obj, _ = find_object(world, site, zone(world, actor), name=normalize(item_name))
    if not obj:
        return "object_missing"
    text = (
        obj.name + " · " + (obj.readable_text or obj.description or "Không thấy nội dung.")
    )
    world.emit("read_object", actor, text, audience=[actor])
    trace["object"] = obj.id
    return None


def wear_item(world, item_name, trace):
    actor = world.actor
    site = world.me["place"]
    if not site or site not in world.zones:
        return "object_missing"
    area = zone(world, actor)
    obj, carried = find_object(world, site, area, name=normalize(item_name))
    if not obj:
        return "object_missing"
    if not obj.wearable:
        return "not_wearable"
    if carried:
        world.state.pop("held_item", None)
    world.state.setdefault("moved", {}).setdefault(site, {})[obj.id] = None
    world.state.setdefault("worn", {})[actor] = obj.id
    world.me["outfit"] = obj.name
    trace["object"] = obj.id
    world.emit("wear", actor, f"mặc {obj.name}.")
    return None


def give_item(world, item_name, target, trace):
    actor = world.actor
    site = world.me["place"]
    item = held(world)
    if not item:
        return "not_held"
    if item_name and normalize(item["name"]) != normalize(item_name):
        return "not_held"
    r = world.residents[target]
    if not world.available(target) or world.disposition(target, actor)[0] in (
        "guarded",
        "upset",
    ):
        world.emit(
            "decline",
            target,
            f"không nhận {item['name']}.",
            actor,
            audience=world.present(site, actor),
        )
        trace["object"] = item["id"]
        trace["decision"] = "declined"
        return None
    world.state.pop("held_item", None)
    world.state.setdefault("inventory", {}).setdefault(target, []).append(item)
    tie = r["ties"].get(actor)
    if tie and tie.get("gift_day") != world.day:
        tie["gift_day"] = world.day
        tie["closeness"] = min(100, tie["closeness"] + 1)
        tie["source"] = {"kind": "gift", "at": world.state["at"], "source": actor}
    trace["object"] = item["id"]
    trace["recipient"] = target
    world.emit(
        "give_item", actor, f"đưa {item['name']} cho {world.people[target].name}.", target
    )
    return None


def use_affordance(world, object_id, affordance_id, trace):
    actor = world.actor
    site = world.me["place"]
    if not site or site not in world.zones:
        return "object_missing"
    area = zone(world, actor)
    obj, _ = find_object(world, site, area, object_id=object_id)
    if not obj:
        return "object_missing"
    aff = next((a for a in obj.affordances if a.id == affordance_id), None)
    if not aff:
        return "unsupported"
    if not role_matches(aff.requires_role, world.people[actor], site):
        return "role_restricted"
    if aff.requires_free_hands and (world.state.get("glass") or held(world)):
        return "hands"
    current_state = world.state.get("object_states", {}).get(obj.id, obj.initial_state)
    if aff.requires_state and current_state != aff.requires_state:
        return "wrong_object_state"
    zone_obj = world.zones[site][area]
    bystanders = [i for i in world.present(site, actor) if i != actor]
    if aff.requires_privacy == "private":
        if zone_obj.privacy != "private" or bystanders:
            return "privacy_needed"
    elif (
        aff.requires_privacy == "semi_private"
        and zone_obj.privacy not in ("semi_private", "private")
    ):
        return "privacy_needed"
    charges = world.state.get("object_charges", {}).get(obj.id, obj.charges)
    if aff.effect.consume_charge and charges is not None and charges <= 0:
        return "depleted"
    if aff.cost and world.me["cash"] < aff.cost:
        return "no_funds"
    if aff.cost:
        world.me["cash"] -= aff.cost
    if aff.effect.consume_charge and charges is not None:
        world.state.setdefault("object_charges", {})[obj.id] = charges - 1
    if aff.effect.next_state is not None:
        world.state.setdefault("object_states", {})[obj.id] = aff.effect.next_state
    if aff.effect.energy:
        world.me["energy"] = max(0, min(100, world.me["energy"] + aff.effect.energy))
    if aff.effect.hunger:
        world.me["hunger"] = max(0, min(100, world.me["hunger"] + aff.effect.hunger))
    if aff.effect.stress:
        current_stress = world.me.get("stress", 20)
        world.me["stress"] = max(0, min(100, current_stress + aff.effect.stress))
    if aff.effect.posture:
        world.state["posture"] = aff.effect.posture
    if aff.effect.expression:
        world.state.update(
            gesture_until=world.state["at"] + 2,
            gesture={"expression": aff.effect.expression},
        )
    if aff.effect.minutes > 0:
        world.advance(aff.effect.minutes)
    trace["affordance"] = {
        "object": obj.id,
        "affordance": aff.id,
        "cost": aff.cost,
        "minutes": aff.effect.minutes,
        "visibility": aff.visibility,
    }
    world.emit("affordance", actor, aff.actor_text, audience=[actor])
    if aff.visibility == "zone" and bystanders:
        world.emit(
            "affordance",
            actor,
            aff.witness_text or aff.actor_text,
            audience=bystanders,
        )
    return None
