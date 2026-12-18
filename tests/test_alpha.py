"""Generated integrity checks. Keep these separate from language evaluation cases."""

from collections import Counter
from copy import deepcopy
from time import perf_counter

import pytest

from scripts.live_trial import language_cases
from server.assessment import parse_assessment
from server.life.engine import Day
from server.life.state import digest, initial, packet, replay
from server.life.templates import alley
from server.scene.engine import execute
from server.scene.planner import plan
from server.scene.seed import HUY, MAI, VY, initial_state
from server.scene.writer import approved_line


def test_corpus_partitions():
    rows = language_cases()
    assert (
        len(rows)
        == len({r["case_id"] for r in rows})
        == len({r["evidence"] for r in rows})
        == 240
    )
    counts = Counter((r["case_id"].split("_")[0], r["split"]) for r in rows)
    for group in (
        "address",
        "perception",
        "duties",
        "boundaries",
        "implication",
        "intent",
    ):
        for split, size in (("development", 20), ("calibration", 10), ("holdout", 10)):
            assert counts[group, split] == size
    assert all(r["supported"] in ("true", "false") and r["claim"] for r in rows)


def validate_trace(package, before, events, after):
    available = {p.id: [] for p in package.people}
    cash = {i: r["cash"] for i, r in before["people"].items()}
    stock = {p.id: p.meals for p in package.places}
    counts = Counter()
    for e in events:
        for i, o in e["seen"].items():
            available[i].append(o)
            assert o["minute"] == e["minute"] and o["day"] == e["day"]
            if o["kind"] == "buy":
                stock[o["source"]] -= 1
                cash[i] -= o["amount"]
            if o["kind"] == "wages":
                cash[i] += o["amount"]
        if e["kind"] == "savings":
            cash[e["actor"]] -= 20000
        for i, changes in e["changes"].items():
            if "cash" in changes:
                assert cash[i] == changes["cash"] >= 0
            for field in ("belief", "commitment"):
                if field in changes:
                    assert changes[field]["source"] in available[i]
                    counts[field] += 1
            if "ties" in changes:
                changed = changes["ties"][e["target"]]
                assert changed["source"] in available[i]
                counts["relationship"] += 1
            for need in ("hunger", "energy"):
                if need in changes:
                    assert 0 <= changes[need] <= 100
        if e["kind"] == "depart":
            assert e["changes"][e["actor"]]["place"] is None
    assert min(stock.values()) >= 0 and stock == after["meals"]
    assert cash == {i: r["cash"] for i, r in after["people"].items()}
    assert all(
        r["place"] == p.home and r["activity"] == "sleep"
        for p in package.people
        if (r := after["people"][p.id])
    )
    return counts


def test_twenty_months():
    package = alley(True)
    assert len(package.people) == 24 and len(package.places) == 8
    totals = Counter()
    hashes = set()
    days = []
    for seed in range(20):
        package.seed = seed
        state = initial(package)
        for day in range(1, 31):
            before = deepcopy(state)
            start = perf_counter()
            events = Day(package, state).run()
            days.append((perf_counter() - start) * 1000)
            assert state["day"] == day and events[-1]["kind"] == "pause"
            assert digest(replay(before, events)) == digest(state)
            totals.update(validate_trace(package, before, events, state))
            totals.update({"events": len(events), "days": 1})
        hashes.add(digest(state))
        assert all(p["progress"] > 0 for p in state["people"].values())
    assert len(hashes) == 20
    print("Load", dict(totals), "local_day_p95_ms", round(sorted(days)[569], 3))


def public_slice(command):
    state = initial_state()
    observed = []
    packets = []
    reactions = []

    def write(data):
        packets.append(data)
        return approved_line(data["intent"]), {}

    for step in plan(command, state):
        results, choices, stop = execute(state, step, write)
        assert not stop
        observed.extend(e.model_dump() for audience, e in results if HUY in audience)
        reactions.extend(c.model_dump() for c in choices if c.actor != MAI)
    return observed, packets, reactions


def test_thousand_pairs():
    package = alley()
    counts = Counter()
    for i in range(1000):
        package.seed = i
        package.boards[0].audience = ["staff", "managers", "closed"][i % 3]
        package.places[0].meals = i % 5
        alternate = package.model_copy(deep=True)
        alternate.exchange.reason = f"Nhận giấy hẹn số {i + 1}"
        states = []
        packets = []
        for p in (package, alternate):
            s = initial(p)
            events = Day(p, s).run()
            packets.append({a: packet(p, s, a, 1440) for a in s["people"]})
            states.append(
                [
                    (
                        e["kind"],
                        e["basis"],
                        e["options"],
                        e["seen"].get(VY),
                        e["changes"].get(VY),
                    )
                    for e in events
                    if e["actor"] == VY or VY in e["seen"]
                ]
            )
        assert states[0] == states[1]
        for actor in packets[0]:
            informed = actor in (MAI, HUY)
            assert (packets[0][actor] != packets[1][actor]) == informed
            counts["positive" if informed else "invariant"] += 1
        line = '"Dạ không cô Sáu ơi, chị ấy ở lại nhà bạn." *Tôi nhắn chị Mai.* '
        first = public_slice(line + f'"Chị xem phòng số {i + 10} nhé."')
        second = public_slice(line + f'"Chị xem phòng số {i + 11} nhé."')
        assert first == second and first[0] and first[1] and first[2]
        counts["counter"] += 1
    print("Privacy", dict(counts))


@pytest.mark.parametrize(
    "value",
    [
        '{"supported":1}',
        '{"supported":"true"}',
        '{"supported":true,"supported":false}',
        "[]",
        '{"supported":true} ok',
        '{"supported":true,"payment":0}',
        '{"supported":NaN}',
        "null",
    ],
)
def test_assessment_rejects_invalid_records(value):
    with pytest.raises(ValueError):
        parse_assessment(value)
    assert parse_assessment(' { "supported" : true } ') is True
    assert parse_assessment('{"supported":false}') is False
