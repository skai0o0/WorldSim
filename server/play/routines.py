"""Short journeys on the same clock as shifts, conversations and phone calls."""

from ..life.state import digest
from . import space
from .development import traits


def station(world, actor, site):
    return world.stations.get((site.id, actor), site.zones[0].id)


def home_walk(world, actor):
    home = world.sites[world.people[actor].home]
    if not home.zones:
        return 0
    return len(space.routes(world, actor, home)[station(world, actor, home)])


def log(world, actor, kind, witnesses=(), **details):
    r = world.residents[actor]
    world.indoor_log.append(
        dict(
            actor=actor,
            at=world.state["at"],
            kind=kind,
            site=r["place"],
            zone=space.zone(world, actor),
            witnesses=list(witnesses),
            **details,
        )
    )


def journey(world, actor, site, origin, steps, purpose):
    world.journeys[actor] = {
        "site": site.id,
        "zone": origin,
        "steps": steps,
        "purpose": purpose,
    }
    world.schedule(world.minute + 1, 1, actor, world.indoor_step)


def enter(world, actor, site):
    """Clock in at the public door. A closed gate is handled before this hook."""
    if not site.zones:
        return
    door = site.zones[0].id
    path = space.routes(world, actor, site)[station(world, actor, site)]
    if path:
        journey(world, actor, site, door, path, "inbound")
        world.residents[actor]["activity"] = "walk"
    log(world, actor, "entry", world.present(site.id, actor))


def leave_area(world, actor, purpose):
    site = world.residents[actor]["place"]
    witnesses = world.present(site, actor)
    world.emit(
        "depart" if purpose == "outbound" else "leave_zone",
        actor,
        "rời " + space.label(world, actor) + ".",
        audience=witnesses,
    )
    log(world, actor, "leave", witnesses, purpose=purpose)


def start(world, actor, path, purpose):
    r = world.residents[actor]
    site = world.sites[r["place"]]
    origin = space.zone(world, actor)
    leave_area(world, actor, purpose)
    journey(world, actor, site, origin, path, purpose)
    # A person who just stepped away is no longer in earshot of the origin.
    r.update(place=None, destination=site.id, activity="walk")


def exit_site(world, actor, destination):
    site = world.sites[world.residents[actor]["place"]]
    if not site.zones:
        return False
    origin = space.zone(world, actor)
    path = space.routes(world, actor, site, origin)[site.zones[0].id]
    if not path:
        return False
    start(world, actor, path, "outbound")
    world.journeys[actor]["destination"] = destination
    return True


def step(world, actor):
    """Advance one link. Intermediate areas remain occupied until the next tick."""
    trip = world.journeys[actor]
    site = world.sites[trip["site"]]
    r = world.residents[actor]
    purpose = trip["purpose"]
    previous = trip["zone"]
    target = trip["steps"].pop(0)
    if space.routes(world, actor, site, previous).get(target) != [target]:
        raise ValueError("invalid_indoor_link")
    if r["place"]:
        leave_area(world, actor, purpose)
    trip["zone"] = target
    r.update(place=site.id, destination=None)
    witnesses = world.present(site.id, actor)
    world.emit(
        "enter_zone",
        actor,
        "tới " + space.label(world, actor) + ".",
        audience=witnesses,
    )
    log(world, actor, "arrive", witnesses, purpose=purpose)
    if trip["steps"]:
        world.schedule(world.minute + 1, 1, actor, world.indoor_step)
    elif purpose == "outbound":
        # Keep the door as the current area until the street departure is recorded.
        world.street_departure(actor, trip["destination"])
        del world.journeys[actor]
    elif purpose == "water":
        pause(world, actor)
    else:
        del world.journeys[actor]
        r["activity"] = "work" if world.people[actor].work == site.id else "rest"


def schedule_water(world, actor):
    """Workload and a small stable variation stagger one opportunity per long shift."""
    site = world.sites[world.people[actor].work]
    if not any(z.water_point for z in site.zones):
        return
    shift = world.shifts[actor]
    jitter = int(digest([world.package.seed, world.day, actor, "water"])[:8], 16) % 15
    due = world.minute + 240 + traits(world, actor)["focus"] // 5 + jitter
    if due < shift.finish:
        world.schedule(due, 4, actor, world.water_break, 0)


def consider(world, actor, attempts):
    """The locations are known to staff. The actual supply is checked only on site."""
    site = world.sites[world.people[actor].work]
    r = world.residents[actor]
    if r["place"] != site.id or actor in world.journeys:
        return
    origin = space.zone(world, actor)
    paths = space.routes(world, actor, site, origin)
    options = [z for z in site.zones if z.water_point and z.id in paths]
    if not options:
        log(world, actor, "unreachable")
        return
    point = min(options, key=lambda z: len(paths[z.id]))
    path = paths[point.id]
    end = world.minute + len(path) * 2 + 1
    if end >= world.shifts[actor].finish:
        log(world, actor, "shift_due")
        return
    line = world.state.get("phone_call")
    busy = r["activity"] != "work" or (line and line["target"] == actor)
    if busy or world.minute < 760 <= end:
        log(world, actor, "defer")
        retry = 776 if world.minute < 760 <= end else world.minute + 5
        if attempts < 4 and retry < world.shifts[actor].finish:
            world.schedule(retry, 4, actor, world.water_break, attempts + 1)
        return
    if path:
        start(world, actor, path, "water")
    else:
        pause(world, actor)


def pause(world, actor):
    world.residents[actor]["activity"] = "water_break"
    world.schedule(world.minute + 1, 1, actor, world.drink_water)


def drink(world, actor):
    r = world.residents[actor]
    site = world.sites[r["place"]]
    area = space.zone(world, actor)
    point = world.zones[site.id][area]
    if not point.water_point or r["activity"] != "water_break":
        raise ValueError("invalid_water_break")
    before = space.stock(world, site.id, area)
    after = before.copy()
    if before["water"]:
        after["water"] -= 1
        after["empty"] += 1
        text = "uống một ly nước rồi để ly lại."
    elif before["empty"] and before["refills"]:
        after["refills"] -= 1
        text = "rót nước từ bình, uống rồi đặt ly xuống."
    if before != after:
        world.state.setdefault("tables", {}).setdefault(site.id, {})[area] = after
        witnesses = world.present(site.id, actor)
        world.emit("drink", actor, text, audience=witnesses)
        log(world, actor, "drink", witnesses, before=before, after=after)
    else:
        world.emit(
            "no_drink",
            actor,
            "Không còn ly." if not before["empty"] else "Bình hết nước rồi.",
            audience=[actor],
        )
        log(world, actor, "empty", [actor], before=before, after=after)
    path = space.routes(world, actor, site, area)[station(world, actor, site)]
    if path:
        start(world, actor, path, "return")
    else:
        r["activity"] = "work"
