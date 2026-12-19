"""Creator priorities flow through calendars, owner views, personal evidence and replay."""

from copy import deepcopy
from itertools import permutations
from uuid import uuid4

import pytest
from pydantic import ValidationError

from server.life.package import Package
from server.life.state import initial, packet
from server.life.templates import MANAGER, alley
from server.scene.seed import HUY, MAI, SAU, VY
from tests.test_life import advance, simulate
from tests.test_play import begin, setup, submit

pytest_plugins = ["tests.test_life", "tests.test_play"]

SHOP = "rice_shop"
NEW = "new_employee"
BASE = {
    "id": "shop_hours",
    "name": "Ca chung",
    "work": SHOP,
    "priority": 10,
    "effects": {"finish": 1080, "wage": 180000, "uniform": "Tạp dề màu gạch"},
}
LEAD = {
    "id": "late_close",
    "name": "Quản lý chốt ca",
    "work": SHOP,
    "role": "manager",
    "priority": 30,
    "effects": {"finish": 1170, "wage": 260000},
}
INDIVIDUAL = {
    "id": "exception",
    "name": "Ca riêng",
    "resident": HUY,
    "priority": 40,
    "effects": {"finish": 1005},
}


def package(*rules, add=False):
    data = alley().model_dump()
    data["profile_rules"] = list(rules)
    if add:
        data["people"].append(
            {**data["people"][2], "id": NEW, "name": "Duyên", "finish": 1020}
        )
    return Package.model_validate(data)


def resident(v, actor):
    return next(p for p in v["residents"] if p["id"] == actor)


def test_independent_priority_per_field_and_future_hires():
    expected = None
    for rules in permutations((BASE, LEAD, INDIVIDUAL)):
        pkg = package(*rules, add=True)
        before = pkg.model_dump()
        changes = pkg.rulings()
        if expected is None:
            expected = changes
        assert changes == expected
        result = pkg.effective_people()
        assert set(changes) == {MAI, HUY, VY, MANAGER, NEW}
        assert result[NEW].finish == 1080 and result[NEW].wage == 180000
        assert result[MANAGER].finish == 1170 and result[MANAGER].wage == 260000
        assert result[HUY].finish == 1005 and result[HUY].wage == 180000
        assert result[MANAGER].uniform == result[NEW].uniform == "Tạp dề màu gạch"
        assert result[SAU].finish == 960
        change = next(c for c in changes[MANAGER] if c.field == "finish")
        assert change.winners == ["late_close"] and change.overridden == ["shop_hours"]
        assert change.original == 1200
        assert before == pkg.model_dump() and pkg.people[-1].finish == 1020


def test_scope_intersection_and_no_implicit_specificity():
    special = {
        **INDIVIDUAL,
        "priority": 2,
        "effects": {"finish": 960, "cash": 0},
        "home": "rooms",
        "role": "staff",
    }
    pkg = package(BASE, special)
    assert pkg.effective_people()[HUY].finish == 1080
    assert initial(pkg)["people"][HUY]["cash"] == 0
    assert initial(pkg)["people"][MAI]["cash"] == 85000
    moved = pkg.model_dump()
    moved["people"][2]["work"] = "market"
    moved["exchange"] = None
    result = Package.model_validate(moved).effective_people()
    assert result[HUY].finish == 960


def test_identical_ties_coexist_and_different_values_fail_when_scopes_meet():
    same = {
        **BASE,
        "id": "same",
        "role": "staff",
        "effects": {"finish": 1080, "start": 510},
    }
    pkg = package(same, BASE)
    assert next(r for r in pkg.rulings()[HUY] if r.field == "finish").winners == [
        "same",
        "shop_hours",
    ]
    conflict = {**same, "effects": {"finish": 1140}}
    with pytest.raises(
        ValidationError, match="conflicting_profile_rules .* finish same shop_hours"
    ):
        package(BASE, conflict)
    with pytest.raises(ValidationError, match="duplicate_profile_rule"):
        package(BASE, BASE)
    empty = {**BASE, "work": "rooms"}
    pkg = package(empty, {**conflict, "work": "rooms"})
    assert not pkg.rulings()
    data = pkg.model_dump()
    data["people"].append(
        {
            **data["people"][2],
            "id": NEW,
            "name": "Duyên",
            "home": "market",
            "work": "rooms",
        }
    )
    with pytest.raises(ValidationError, match="conflicting_profile_rules new_employee"):
        Package.model_validate(data)


@pytest.mark.parametrize(
    "change",
    [
        {"priority": -1},
        {"priority": True},
        {"priority": 101},
        {"work": "missing"},
        {"resident": "missing"},
        {"home": SHOP},
        {"role": "visitor"},
        {"effects": {}},
        {"effects": {"wage": True}},
        {"effects": {"wage": -1}},
        {"effects": {"cash": "10000"}},
        {"effects": {"finish": 1201}},
        {"effects": {"day_off": 7}},
        {"effects": {"start": 961}},
        {"effects": {"uniform": " "}},
        {"effects": {"age": 19}},
        {"effects": {"manager": True}},
        {"effects": {"consent": True}},
        {"effects": {"name": "Người khác"}},
        {"effects": {"goal": "Bỏ việc"}},
    ],
)
def test_invalid_or_unauthorized_rule(change):
    with pytest.raises(ValidationError):
        package({**BASE, **change})


def test_validate_final_calendar_and_legacy_digests():
    assert "profile_rules" not in alley().model_dump()
    assert package().model_dump() == alley().model_dump()
    with pytest.raises(ValidationError, match="invalid_rule_hours"):
        package({**INDIVIDUAL, "effects": {"start": 870}})
    with pytest.raises(ValidationError, match="no_shift_to_cover"):
        package({**INDIVIDUAL, "resident": MAI, "effects": {"day_off": 1}})
    pkg = package({**INDIVIDUAL, "effects": {"day_off": 0}})
    _, days = simulate(pkg, 7)
    assert all(e["kind"] != "clock_in" or e["actor"] != HUY for e in days[0])
    assert any(e["kind"] == "clock_in" and e["actor"] == HUY for e in days[1])


def test_preview_pays_every_worked_shift_without_overwriting_starting_cash():
    pkg = package(BASE, LEAD, add=True)
    original = pkg.model_dump()
    state, days = simulate(pkg, 30)
    first = days[0]
    for pid, minute, wage in [(NEW, 1080, 180000), (MANAGER, 1170, 260000)]:
        pay = next(e for e in first if e["kind"] == "wages" and e["actor"] == pid)
        assert pay["minute"] == minute and pay["seen"][pid]["amount"] == wage
        assert state["people"][pid]["cash"] > wage
        assert "shop_hours" not in str(packet(pkg, state, pid, minute))
    assert pkg.model_dump() == original


async def test_preview_is_read_only_and_a_fork_replays_its_own_laws(worlds):
    client, url = worlds
    parent = (await client.get(url)).json()
    raw = package(BASE, LEAD, add=True).model_dump(mode="json")
    law_url = "/api/worlds/preview-rules"
    preview = (await client.post(law_url, json=raw)).raise_for_status().json()
    assert len((await client.get("/api/worlds")).json()) == 1
    assert (await client.get(url)).json() == parent
    bad = deepcopy(raw)
    bad["profile_rules"][1]["priority"] = 10
    assert (await client.post(law_url, json=bad)).status_code == 422
    assert (
        await client.post("/api/worlds", json={"id": str(uuid4()), "package": bad})
    ).status_code == 422
    body = {
        "id": str(uuid4()),
        "parent": parent["id"],
        "parent_revision": 0,
        "package": raw,
    }
    for _ in range(2):
        (await client.post("/api/worlds", json=body)).raise_for_status()
    child = "/api/worlds/" + body["id"]
    (await client.post(child + "/runs", json=advance(3))).raise_for_status()
    view = (await client.get(child)).json()
    assert view["rulings"] == preview and view["package"] == raw
    assert (await client.get(child + "/replay")).json()["checkpoints"][-1] == view[
        "state_hash"
    ]
    snap = (await client.get(child + "?day=1&minute=1025")).json()
    assert snap["cards"][NEW]["activity"] == "work"
    assert "Tạp dề màu gạch" in snap["cards"][NEW]["outfit"]
    assert (await client.get(url)).json() == parent
    client.cookies.clear()
    assert (await client.post(law_url, json=raw)).status_code == 401


async def test_resident_play_uses_same_schedule_and_withholds_other_peoples_laws(local):
    client, calls = local
    seen = []
    for secret in ("Hợp đồng riêng", "Thỏa thuận cá nhân"):
        pkg = package(BASE, LEAD, {**INDIVIDUAL, "name": secret}, add=True)
        v = await begin(client, setup(pkg))
        assert v["package"]["people"][-1]["finish"] == 1020
        assert "Tạp dề màu gạch" in resident(v, NEW)["outfit"]
        v = await submit(client, v, '"Duyên ơi, bữa nay mấy giờ tan ca?"')
        assert v["trace"][0]["speaker"] == NEW and "6 giờ tối" in v["feed"][-1]["text"]
        assert calls.decisions[-1]["today_shift"] == {
            "edge": "finish",
            "time": "6 giờ tối",
        }
        seen.append((calls.decisions[-1], calls[-1]))
        assert secret not in str(seen[-1]) and "shop_hours" not in str(seen[-1])
        v = await submit(client, v, '"Anh Huy ơi, bữa nay anh mấy giờ tan ca?"')
        assert "4 giờ 45 chiều" in v["feed"][-1]["text"]
        v = await submit(client, v, "*Tôi chờ 290 phút.*")
        assert (
            resident(v, HUY)["place"] == "rooms"
            and resident(v, NEW)["activity"] == "work"
        )
    assert seen[0] == seen[1]


async def test_controlled_resident_uses_effective_shift_wage_and_one_time_cash(local):
    client, _ = local
    pkg = package(
        BASE,
        {
            **INDIVIDUAL,
            "resident": VY,
            "effects": {"cash": 42000, "start": 540, "finish": 960, "wage": 280000},
        },
    )
    v = await begin(client, setup(pkg, minute=540))
    assert resident(v, VY)["cash"] == 42000
    v = await submit(client, v, "*Tôi làm việc hết ca.*")
    assert v["elapsed"] == 960 and resident(v, VY)["cash"] == 322000
    v = await submit(client, v, "*Tôi chờ 500 phút.*")
    assert resident(v, VY)["cash"] == 322000
