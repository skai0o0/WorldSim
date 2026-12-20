"""Small daily changes grounded in events the resident actually experienced."""

from .contracts import Temperament

# Each kind of experience can contribute at most once per person per day.
# Opposing experiences cancel before the daily cap is applied.
INFLUENCE = {
    "company": {"initiative": 1, "patience": 1},
    "shared": {"generosity": 1},
    "helped": {"generosity": 1, "initiative": 1},
    "care": {"patience": 1},
    "pressure": {"initiative": -1, "patience": -1},
    "hurt": {"patience": -1},
    "repair": {"patience": 1},
    "practice": {"focus": 1},
    "exhaustion": {"focus": -1, "patience": -1},
    "missed_meal": {"generosity": -1},
    "rejected": {"initiative": -1},
    "kept_secret": {"discretion": 1, "focus": 1},
    "confided": {"discretion": -1},
}
DEFAULT = Temperament()


def initialize(world):
    for actor, person in world.residents.items():
        person.setdefault("stress", 20)
        person.setdefault("social", 55)
        if actor == world.actor or "growth" in person:
            if actor != world.actor:
                person["growth"]["traits"].setdefault("discretion", 50)
                person["growth"]["balance"].setdefault("discretion", 0)
            continue
        baseline = world.spec.temperaments.get(actor, DEFAULT).model_dump()
        person["growth"] = {
            "traits": baseline,
            "today": [],
            "history": [],
            "balance": dict.fromkeys(baseline, 0),
        }


def traits(world, actor):
    return world.residents[actor]["growth"]["traits"]


def experience(world, actor, kind):
    if actor != world.actor:
        today = world.residents[actor]["growth"]["today"]
        if kind not in today:
            today.append(kind)


def finish_day(world):
    from . import knowledge

    for actor, person in world.residents.items():
        if actor == world.actor:
            continue
        person["stress"] = max(0, min(100, person.get("stress", 20) - 6))
        person["social"] = max(0, min(100, person.get("social", 55) - 3))
        g = person["growth"]
        values = g["traits"]
        base = world.spec.temperaments.get(actor, DEFAULT)
        # An integer rate in hundredths. A single day cannot shift an axis.
        rate = 70 + (values["patience"] + values["focus"]) // 5
        rate = max(60, min(120, rate + (person["energy"] - person["hunger"]) // 4))
        changes = {}
        for axis, current in values.items():
            influence = sum(INFLUENCE[c].get(axis, 0) for c in g["today"])
            credit = g["balance"][axis]
            if influence:
                credit += rate if influence > 0 else -rate
            elif credit:
                credit -= (1 if credit > 0 else -1) * min(abs(credit), 20)
            if abs(credit) >= 180:
                delta = 1 if credit > 0 else -1
                credit -= delta * 180
                if (
                    0 <= current + delta <= 100
                    and abs(current + delta - getattr(base, axis)) <= 18
                ):
                    values[axis] += delta
                    changes[axis] = delta
            g["balance"][axis] = credit
        entry = {
            "day": world.day,
            "causes": g["today"],
            "rate": rate,
            "changes": changes,
        }
        g["history"] = [*g["history"][-6:], entry]
        g["today"] = []
        if changes:
            world.social_log.append({"kind": "development", "actor": actor, **entry})
    knowledge.consolidate_beliefs(world)


def routine(world, kind, actor, details):
    if kind in ("study", "savings", "craft"):
        experience(world, actor, "practice")
    elif kind == "rest" and details.get("basis") == "fatigue":
        experience(world, actor, "exhaustion")
    elif kind == "no_meal":
        experience(world, actor, "missed_meal")
    elif kind == "shared":
        experience(world, actor, "helped")
        experience(world, details["target"], "shared")


def style(world, actor):
    """Use only the speaking resident's current tendencies. Omit neutral defaults."""
    values = traits(world, actor)
    return {axis: value for axis, value in values.items() if value != 50}
