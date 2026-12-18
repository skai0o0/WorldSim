from copy import deepcopy

import pytest
from pydantic import ValidationError

from server.life.engine import Day
from server.life.package import GateDelay, Package
from server.life.state import digest, initial, packet, replay
from server.life.templates import MANAGER, alley
from server.scene.seed import HUY, MAI, SAU, VY


def delayed(relay="named", opens=496):
    p = alley()
    p.gate = GateDelay(site="rice_shop", day=1, opens=opens, relay=relay)
    return p


def run(p):
    state = initial(p)
    journal = Day(p, state).run()
    assert replay(initial(p), journal) == state
    return journal


def at(p, journal, minute, actor):
    return packet(p, replay(initial(p), journal, minute), actor, minute)


def test_unknown_lock_only_affects_actual_arrivals():
    p, other = delayed(), alley()
    events, baseline = run(p), run(other)
    assert [e for e in events if e["minute"] < 480] == [
        e for e in baseline if e["minute"] < 480
    ]
    for actor in (HUY, MANAGER):
        waiting = at(p, events, 480, actor)
        assert waiting["body"]["place"] is None
        assert waiting["body"]["destination"] == "rice_shop"
        assert waiting["body"]["activity"] == "waiting"
        assert "Tạp dề" not in waiting["body"]["outfit"]
        assert waiting["memory"][-1]["kind"] == "gate_locked"
        assert "opens" not in str(waiting) and "496" not in str(waiting)
        assert not waiting["belief"]
        inside = at(p, events, 496, actor)
        assert inside["body"]["activity"] == "work"
        assert "Tạp dề" in inside["body"]["outfit"]
        assert "gate_open" in [r["kind"] for r in inside["memory"]]
        assert inside["belief"]
        normal = replay(initial(other), baseline)["people"][actor]
        late = replay(initial(p), events)["people"][actor]
        assert late["worked"] == normal["worked"] - 16
        assert late["cash"] == normal["cash"]
    for actor in (VY, MAI, SAU):
        assert at(p, events, 540, actor) == at(other, baseline, 540, actor)
    assert at(p, events, 541, VY) != at(other, baseline, 541, VY)
    assert at(p, events, 721, SAU) == at(other, baseline, 721, SAU)


@pytest.mark.parametrize("relay", ["named", "unnamed", "off"])
def test_two_routes_preserve_only_the_attribution_heard(relay):
    p = delayed(relay)
    events = run(p)
    assert "gate_news" not in at(p, events, 720, MAI)
    heard = at(p, events, 721, MAI)
    reports = {r["source"]: r for r in heard["memory"] if r["kind"] == "gate_report"}
    if relay == "off":
        assert not reports and "gate_news" not in heard
        return
    assert set(reports) == {HUY, VY}
    assert reports[HUY]["origin"] == HUY and reports[HUY]["firsthand"]
    assert reports[VY]["address_term"] == "chị" and reports[HUY]["address_term"] == "em"
    assert not reports[VY]["firsthand"] and "based_on" not in reports[VY]
    assert reports[VY]["origin"] == (HUY if relay == "named" else None)
    assert heard["gate_news"] == {
        "site": "rice_shop",
        "reports": 2,
        "named_origins": [HUY],
        "repeated": int(relay == "named"),
        "unattributed": int(relay == "unnamed"),
    }
    assert heard["ties"] == at(p, events, 720, MAI)["ties"]
    assert not any(r["kind"] == "gate_locked" for r in heard["memory"])
    state = replay(initial(p), events)
    old = deepcopy(state)
    tomorrow = Day(p, state).run()
    assert not any(e["kind"].startswith("gate_") for e in tomorrow)
    assert replay(old, tomorrow) == state
    assert "gate_news" not in packet(p, state, MAI, 1440)


def test_losing_contact_does_not_reveal_an_unnamed_source():
    p = delayed("unnamed")
    p.exchange = None
    p.bonds = [b for b in p.bonds if (b.actor, b.target) != (HUY, MAI)]
    heard = at(p, run(p), 721, MAI)
    assert not heard["gate_news"]["named_origins"]
    assert heard["gate_news"]["unattributed"] == 1
    [relay] = [r for r in heard["memory"] if r["kind"] == "gate_report"]
    assert HUY not in str(relay)
    p.people = [
        x.model_copy(update={"finish": 721}) if x.id == VY else x for x in p.people
    ]
    assert "gate_news" not in at(p, run(p), 721, MAI)


@pytest.mark.parametrize("opens", [481, 540])
def test_gate_does_not_break_a_confirmed_cover(opens):
    p = delayed(opens=opens)
    p.gate.day = 2
    for person in p.people:
        if person.id == MAI:
            person.start = 480
    state = initial(p)
    for _ in range(7):
        old = deepcopy(state)
        events = Day(p, state).run()
        assert replay(old, events) == state
        if state["day"] == 2:
            assert (
                next(e["minute"] for e in events if e["kind"] == "cover_started")
                == opens
            )
    assert state["exchange"] == "kept"


def test_gate_validation_and_previous_engine():
    p = delayed()
    for invalid in [{"site": "rooms"}, {"opens": 541}, {"day": 0}, {"relay": "all"}]:
        raw = p.model_dump()
        raw["gate"].update(invalid)
        with pytest.raises(ValidationError):
            Package.model_validate(raw)
    p = alley()
    state = initial(p)
    for _ in range(7):
        Day(p, state, "life_v2").run()
    assert (
        digest(state)
        == "2e87bd8b513cbb33e0269cdec9ab345d9b51d7736dc51ac988f670e56660944b"
    )
