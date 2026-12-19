import asyncio
from copy import deepcopy
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy import create_engine, text

from server.config import ROOT, Settings, database_url
from server.life.engine import Day
from server.life.package import Package
from server.life.state import assess_report, digest, initial, packet, replay
from server.life.templates import MANAGER, alley, studio
from server.main import create_app
from server.scene.seed import HUY, MAI, VY
from server.sessions import identity, revoke


def simulate(package, days):
    state = initial(package)
    history = []
    for _ in range(days):
        original = deepcopy(state)
        events = Day(package, state).run()
        assert replay(original, events) == state
        history.append(events)
    return state, history


def test_independent_week():
    p = alley()
    state, history = simulate(p, 7)
    assert len(p.places) == 3 and len(p.people) == 6
    assert state["day"] == 7 and all(
        person["progress"] > 0 for person in state["people"].values()
    )
    assert state["exchange"] == "kept" and not state["slot"]
    assert [e["kind"] for e in history[1]].count("kept") == 1
    assert state["people"][MANAGER]["ties"][HUY]["trust"] == 62
    assert state["people"][MAI]["ties"][HUY]["trust"] == 60
    assert state["people"][VY]["ties"][HUY]["own"] == "em"
    assert state["people"][VY]["belief"]["previous"]["value"] == MAI
    assert state["people"][VY]["belief"]["value"] == HUY
    assert state["people"][HUY]["commitment"]["status"] == "kept"
    assert (
        assess_report(state)["status"] == "unresolved"
        and assess_report(state)["transfer"] == 0
    )
    assert all(r["day"] >= 3 for a in state["people"].values() for r in a["memory"])
    assert all(
        e["day"] == 1 for day in history for e in day if e["basis"] == "loan_report"
    )
    assert simulate(p, 7) == (state, history)


@pytest.mark.parametrize(
    ("author", "terms", "amount", "supported"),
    [
        (MAI, "consider", 5000000, False),
        (VY, "promise", 5000000, False),
        (MAI, "promise", 2000000, False),
        (MAI, "promise", 5000000, True),
    ],
)
def test_prior_message_is_not_a_payment(author, terms, amount, supported):
    raw = alley().model_dump()
    raw["prior_message"] = {
        "author": author,
        "recipient": VY if author == MAI else MAI,
        "minute": 1200,
        "terms": terms,
        "amount": amount,
    }
    p = Package.model_validate(raw)
    assert assess_report(initial(p)) is None
    state, _history = simulate(p, 7)
    report = assess_report(state)
    assert (report["status"] == "supported") == supported and report["transfer"] == 0
    assert packet(p, state, HUY, 1440)["loan_terms"] is None
    assert (packet(p, state, MAI, 1440)["loan_terms"] is not None) == (
        terms == "promise"
    )
    assert (
        state["people"][MAI]["cash"] == simulate(alley(), 7)[0]["people"][MAI]["cash"]
    )


def test_board_and_recipient_scope():
    p = alley()
    a, events = simulate(p, 1)
    b = p.model_copy(deep=True)
    b.exchange.reason = "Đi nhận bằng lái"
    other, _ = simulate(b, 1)
    for person in p.people:
        assert (packet(p, a, person.id, 1440) == packet(b, other, person.id, 1440)) == (
            person.id not in (MAI, HUY)
        )
    assert p.exchange.reason not in str(packet(p, a, VY, 1440))
    assert "5000000" not in str(packet(p, a, HUY, 1440))
    before = replay(initial(p), events[0], 721)
    assert before["people"][HUY]["memory"][-1]["kind"] == "alert"
    assert p.exchange.reason not in str(packet(p, before, HUY, 721))
    assert before["people"][VY]["belief"]["value"] == MAI
    assert not any(
        r["channel"] == "read" and r["source"] == MAI
        for r in a["people"][MAI]["memory"]
    )
    p.boards[0].audience = "managers"
    limited, _ = simulate(p, 1)
    assert limited["people"][VY]["belief"] is None
    assert limited["people"][MANAGER]["belief"]["value"] == HUY
    p.boards[0].audience = "closed"
    assert simulate(p, 1)[0]["board"] is None


def test_recall_changes_a_real_choice_without_new_knowledge():
    p = alley()
    p.seed = 2
    state, _ = simulate(p, 2)
    without_recall = deepcopy(state)
    original = state["people"][HUY]["memory"]
    without_recall["people"][HUY]["memory"] = [
        r for r in original if r["kind"] != "shared"
    ]
    with_memory = next(e for e in Day(p, state).run() if e["kind"] == "offer")
    without_memory = next(
        e for e in Day(p, without_recall).run() if e["kind"] == "offer"
    )
    assert with_memory["actor"] == without_memory["actor"] == HUY
    assert with_memory["target"] == MAI and without_memory["target"] == VY
    source = with_memory["seen"][HUY]["recalled"]
    assert next(r for r in original if r["number"] == source)["source"] == MAI
    assert "recalled" not in with_memory["seen"][MAI]


def test_older_preview_keeps_its_original_rules():
    p = alley()
    state = initial(p)
    for _ in range(7):
        Day(p, state, "life_v1").run()
    assert (
        digest(state)
        == "a63b23fc95ab53a5f615778071925d5526156dc063927d67d73d29ab71adc878"
    )


def test_decline_and_no_approval():
    p = alley()
    next(r for r in p.people if r.id == HUY).day_off = 3
    state, days = simulate(p, 2)
    assert state["exchange"] == "declined" and state["board"] is None
    assert not any(e["kind"] == "kept" for e in days[1])
    p = alley()
    next(r for r in p.people if r.id == MANAGER).day_off = 0
    state, _ = simulate(p, 2)
    assert state["exchange"] == "unconfirmed" and state["board"] is None


def test_meal_conservation_and_replay():
    p = alley()
    p.places[0].meals = 1
    p.people[1].cash = 0
    state, days = simulate(p, 1)
    at_lunch = replay(initial(p), days[0], 760)
    assert at_lunch["meals"]["rice_shop"] == 0
    paid = [
        r
        for e in days[0]
        for r in e["seen"].values()
        if r["source"] == "rice_shop" and r["kind"] == "buy"
    ]
    assert len(paid) == 1 and paid[0]["amount"] == p.meal_price
    assert at_lunch["people"][VY]["cash"] == 0
    assert all(a["cash"] >= 0 for a in state["people"].values())
    assert any(e["basis"] == "no_funds" for e in days[0])
    assert any(e["basis"] == "sold_out" for e in days[0])
    p.people.reverse()
    assert digest(simulate(p, 1)[0]) == digest(state)


def test_templates_and_invalid_creator_rules():
    assert simulate(studio(), 7)[0]["exchange"] == "kept"
    p = alley(True)
    assert len(p.people) == 24 and len(p.places) == 8
    assert simulate(p, 30)[0]["day"] == 30
    for path, value in [
        (("places", 0, "walk"), 0),
        (("people", 1, "age"), 17),
        (("people", 1, "home"), "absent"),
        (("people", 1, "finish"), 500),
        (("boards", 0, "emit"), "board_posted"),
        (("boards", 0, "fields"), ["reason"]),
        (("exchange", "manager"), VY),
        (("people", 1, "id"), MAI),
        (("boards", 0, "audience"), "public"),
    ]:
        data = p.model_dump()
        obj = data
        for key in path[:-1]:
            obj = obj[key]
        obj[path[-1]] = value
        with pytest.raises(ValidationError):
            Package.model_validate(data)
    p.boards.append(p.boards[0].model_copy(update={"audience": "closed"}))
    with pytest.raises(ValidationError, match="conflicting_board_rules"):
        Package.model_validate(p.model_dump())


@pytest.fixture(scope="module")
def url():
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    return cfg.attributes["database_url"]


@pytest.fixture
async def worlds(url):
    async def no_inference(*args):
        pytest.fail("A preview or replay attempted inference")

    app = create_app(Settings(""), url, no_inference)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        assert (await client.get("/api/worlds")).status_code == 401
        await client.get("/api/profiles")
        package = (await client.get("/api/worlds/templates")).json()[0]
        payload = {"id": str(uuid4()), "package": package}
        first = await client.post("/api/worlds", json=payload)
        assert first.status_code == 201, first.text
        assert (await client.post("/api/worlds", json=payload)).json() == first.json()
        yield client, "/api/worlds/" + payload["id"]


def advance(days, rev=0):
    return {"id": str(uuid4()), "expected_revision": rev, "days": days}


async def test_creator_progress_tracks_a_single_fresh_setting_and_the_latest_replay(
    worlds, url
):
    client, path = worlds
    base = (await client.get(path)).json()
    start = {"id": str(uuid4())}
    runs = "/api/worlds/trials"
    progress = runs + "/" + start["id"]
    assert (
        await client.post(runs, json={**start, "note": "Nhận xét riêng"})
    ).status_code == 422
    first = await client.post(runs, json=start)
    assert first.status_code == 201
    assert first.json()["world_id"] is None
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE creator_trials SET started_at=started_at-interval '90 seconds' WHERE id=:id"
            ),
            start,
        )
    engine.dispose()
    assert (await client.post(runs, json=start)).json()["elapsed_ms"] >= 90000
    data = {"id": base["id"], "package": base["package"], "trial_id": start["id"]}
    assert (await client.post("/api/worlds", json=data)).status_code == 409
    data["id"] = str(uuid4())
    unrelated = {
        **base["package"],
        "bonds": [],
        "exchange": None,
        "report": None,
        "prior_message": None,
    }
    empty = await client.post("/api/worlds", json={**data, "package": unrelated})
    assert empty.status_code == 422 and "trial_missing_address" in empty.text
    assert Package.model_validate(unrelated).bonds == []
    assert (
        await client.post(
            "/api/worlds", json={**data, "parent": base["id"], "parent_revision": 0}
        )
    ).status_code == 422
    assert (await client.get(progress)).json()["world_id"] is None
    made = await client.post("/api/worlds", json=data)
    assert made.status_code == 201 and made.json()["id"] == data["id"]
    assert (await client.post("/api/worlds", json=data)).json() == made.json()
    assert (
        await client.post("/api/worlds", json={**data, "id": str(uuid4())})
    ).status_code == 409
    assert len((await client.get("/api/worlds")).json()) == 2
    current = "/api/worlds/" + data["id"]
    for n in (0, 1, 2):
        if n:
            assert (
                await client.post(current + "/runs", json=advance(1, n - 1))
            ).status_code == 200
        state = (await client.get(progress)).json()
        assert state["world_id"] == data["id"]
        assert state["version"] == made.json()["version"] and state["revision"] == n
        assert state["state_hash"] == (await client.get(current)).json()["state_hash"]
        assert state["elapsed_ms"] >= 90000
        assert set(state) == {
            "id",
            "world_id",
            "revision",
            "version",
            "state_hash",
            "elapsed_ms",
        }
        assert len((await client.get(current)).json()["runs"]) == n


async def test_creator_progress_rejects_other_and_revoked_sessions(worlds, url):
    client, path = worlds
    payload = {"id": str(uuid4())}
    runs = "/api/worlds/trials"
    progress = runs + "/" + payload["id"]
    assert (await client.post(runs, json=payload)).status_code == 201
    world = {
        "trial_id": payload["id"],
        "package": (await client.get(path)).json()["package"],
        "id": str(uuid4()),
    }
    engine = create_engine(url)
    with engine.begin() as conn:
        assert revoke(conn, identity(client.cookies["worldsim_session"]))
    engine.dispose()
    for status in (401, 404):
        if status == 404:
            await client.get("/api/profiles")
        assert (await client.get(progress)).status_code == status
        assert (await client.post(runs, json=payload)).status_code == status
        assert (await client.post("/api/worlds", json=world)).status_code == status
    assert (await client.get("/api/worlds")).json() == []


async def test_persisted_preview_and_branch(worlds):
    client, path = worlds
    first = (await client.get(path)).json()
    assert first["revision"] == 0
    cmd = advance(7)
    run = await client.post(path + "/runs", json=cmd)
    assert run.status_code == 200, run.text
    assert (await client.post(path + "/runs", json=cmd)).json() == run.json()
    assert (
        await client.post(path + "/runs", json={**cmd, "days": 1})
    ).status_code == 409
    assert (await client.post(path + "/runs", json=advance(1))).status_code == 409
    assert (await client.post(path + "/runs", json=advance(24, 7))).status_code == 422
    full = (await client.get(path)).json()
    assert full["revision"] == 7 and len(full["runs"]) == 1
    assert full["clock"] == "2026-07-13T00:00:00+07:00"
    checks = (await client.get(path + "/replay")).json()
    partial = (await client.get(path + "/replay?start=3")).json()
    assert checks["checkpoints"][3:] == partial["checkpoints"]
    assert (
        checks["checkpoints"][-1] == full["state_hash"]
        and checks["inference_calls"] == 0
    )
    assert checks["events"] > partial["events"] > 0
    assert full["state_hash"] == digest(simulate(alley(), 7)[0])
    assert full["report"]["transfer"] == 0
    assert "memory" not in full["cards"][VY]
    at = (await client.get(path + "?day=1&minute=535")).json()
    assert (
        at["cards"][VY]["place"] is None
        and at["cards"][VY]["destination"] == "rice_shop"
    )
    assert at["cards"][VY]["activity"] == "walk"
    assert max(e["minute"] for e in at["events"]) <= 535
    resident = (await client.get(path + "/packets/" + VY + "?day=1&minute=750")).json()
    assert resident["belief"]["value"] == HUY and "phỏng vấn" not in str(resident)
    assert (await client.get(path)).json() == full
    package = full["package"]
    package["boards"][0]["audience"] = "managers"
    body = {
        "id": str(uuid4()),
        "parent": first["id"],
        "parent_revision": 7,
        "package": package,
    }
    assert (
        await client.post("/api/worlds", json={**body, "parent_revision": 2})
    ).status_code == 409
    child = (await client.post("/api/worlds", json=body)).json()
    assert child["version"] != full["version"] and child["revision"] == 0
    assert child["parent"] == first["id"]
    assert (await client.get(path)).json()["state_hash"] == full["state_hash"]
    client.cookies.clear()
    await client.get("/api/profiles")
    assert (await client.get("/api/worlds")).json() == []
    for suffix in ("", "/replay", "/packets/" + VY):
        assert (await client.get(path + suffix)).status_code == 404
    assert (await client.post(path + "/runs", json=cmd)).status_code == 404
    assert (await client.post("/api/worlds", json=body)).status_code == 404


async def test_duplicate_concurrent_and_recovery(worlds, monkeypatch, url):
    client, path = worlds
    original = Day.run

    def crash(self):
        if self.day == 2:
            raise ValueError("interrupted")
        return original(self)

    monkeypatch.setattr(Day, "run", crash)
    cmd = advance(3)
    assert (await client.post(path + "/runs", json=cmd)).status_code == 409
    assert (await client.get(path)).json()["runs"] == []
    monkeypatch.setattr(Day, "run", original)
    replies = await asyncio.gather(
        *(client.post(path + "/runs", json=body) for body in (cmd, cmd, advance(2)))
    )
    assert replies[0].status_code == replies[1].status_code
    assert replies[0].json() == replies[1].json()
    assert {r.status_code for r in replies} == {200, 409}
    world = (await client.get(path)).json()
    assert len(world["runs"]) == 1 and world["revision"] in (2, 3)
    with create_engine(url).begin() as conn:
        conn.execute(
            text("UPDATE world_days SET events='[]' WHERE world_id=:id AND day=1"),
            {"id": world["id"]},
        )
    assert (await client.get(path + "/replay")).status_code == 409
