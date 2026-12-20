"""Tests for M9 psychology (stress, social, goals, secrets) and life_v4 48-resident scaling."""

import json
from copy import deepcopy
from datetime import date
from uuid import uuid4

import httpx
from alembic import command
from alembic.config import Config

from server.config import ROOT, Settings, database_url
from server.life.engine import Day
from server.life.package import Bond, LifeProfile, Package, Place
from server.life.psychology import ActiveGoal, SecretRecord
from server.life.state import digest, initial, replay
from server.life.templates import alley
from server.main import create_app
from server.play.contracts import PlayCommand, PlayStart, Temperament
from server.scene.seed import HUY, MAI, VY


def large_neighborhood(count: int = 48, place_count: int = 16, seed: int = 10) -> Package:
    places = [
        Place(id=f"home_{i}", name=f"Nhà {i}", meals=8, walk=2 + (i % 4))
        for i in range(place_count // 2)
    ] + [
        Place(id=f"work_{i}", name=f"Tiệm {i}", meals=1, walk=2 + (i % 5))
        for i in range(place_count // 2)
    ]
    homes = [p.id for p in places[: place_count // 2]]
    works = [p.id for p in places[place_count // 2 :]]
    people = []
    for i in range(count):
        # Mix standard, early-morning (05:30-11:30), and late-evening (17:00-23:00) shifts!
        mode = i % 3
        ext = (330, 690) if mode == 1 else (1020, 1380) if mode == 2 else None
        people.append(
            LifeProfile(
                id=f"res_{i:02d}",
                name=f"Cư dân {i:02d}",
                age=20 + (i % 35),
                home=homes[i % len(homes)],
                work=works[i % len(works)],
                job="Thợ bánh" if mode == 1 else "Trực ca tối" if mode == 2 else "Bán hàng",
                goal="Ổn định cuộc sống",
                pursuit=("savings", "study", "craft")[i % 3],
                outfit="Áo thường ngày",
                uniform="Đồng phục",
                start=480,
                finish=960,
                day_off=i % 7,
                cash=120000 + (i % 5) * 30000,
                wage=150000,
                manager=(i < len(works)),
                extended_shift=ext,
            )
        )
    bonds = []
    for i in range(count):
        partner = (i + 1) % count
        bonds.append(
            Bond(
                actor=f"res_{i:02d}",
                target=f"res_{partner:02d}",
                kind="friend",
                own="mình",
                other="bạn",
            )
        )
        bonds.append(
            Bond(
                actor=f"res_{partner:02d}",
                target=f"res_{i:02d}",
                kind="friend",
                own="mình",
                other="bạn",
            )
        )
    return Package(
        name="Khu Trọ Đa Ngành",
        start_date=date(2026, 12, 1),
        seed=seed,
        meal_price=25000,
        places=places,
        people=people,
        bonds=bonds,
        boards=[],
    )


def test_life_v4_20_seeds_30_days_48_residents_deterministic_replay():
    final_hashes = set()
    for seed in range(20):
        pkg = large_neighborhood(count=48, place_count=16, seed=seed)
        state = initial(pkg, "life_v4")
        checkpoints = []
        for _ in range(30):
            before = deepcopy(state)
            events = Day(pkg, state, "life_v4").run()
            assert replay(before, events) == state
            checkpoints.append(digest(state))
        assert len(checkpoints) == 30
        final_hashes.add(checkpoints[-1])
        # All residents have bounded stress and social needs.
        for r in state["people"].values():
            assert 0 <= r["stress"] <= 100
            assert 0 <= r["social"] <= 100
    assert len(final_hashes) == 20


async def test_life_v4_allows_45_days_while_life_v3_keeps_30_day_cap():
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")

    async def no_inference(*args):
        raise AssertionError("No inference expected for autonomous life runs")

    app = create_app(Settings(""), url, no_inference)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        await client.get("/api/profiles")
        pkg = alley()

        w3_id = str(uuid4())
        r = await client.post(
            "/api/worlds",
            json={"id": w3_id, "package": pkg.model_dump(mode="json")},
        )
        assert r.status_code == 201 and r.json()["engine"] == "life_v3"
        r = await client.post(
            f"/api/worlds/{w3_id}/runs",
            json={"id": str(uuid4()), "expected_revision": 0, "days": 31},
        )
        assert r.status_code == 422 and r.json()["detail"] == "run_limit"

        w4_id = str(uuid4())
        r = await client.post(
            "/api/worlds",
            json={
                "id": w4_id,
                "package": pkg.model_dump(mode="json"),
                "engine": "life_v4",
            },
        )
        assert r.status_code == 201 and r.json()["engine"] == "life_v4"
        r = await client.post(
            f"/api/worlds/{w4_id}/runs",
            json={"id": str(uuid4()), "expected_revision": 0, "days": 45},
        )
        assert r.status_code == 200 and r.json()["days"] == 45
        rep = await client.get(f"/api/worlds/{w4_id}/replay")
        assert rep.status_code == 200
        body = rep.json()
        assert body["end"] == 45
        assert len(body["checkpoints"]) == 46
        assert body["inference_calls"] == 0


async def test_secret_protection_in_public_vs_private_and_needs_tracking():
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    decision_packets = []
    writer_packets = []

    async def fake_gen(route, messages, publish, metrics):
        packet = json.loads(messages[-1]["content"])
        if packet.get("task") == "appraise":
            decision_packets.append(packet)
            return json.dumps({"move": "reply", "reaction": "neutral", "memory": 0})
        writer_packets.append(packet)
        if packet.get("move") == "decline":
            return "Chuyện riêng này chị không muốn nói ở đây đâu."
        return "Ừ, sáng mai chị phỏng vấn ở Đà Nẵng đó."

    pkg = alley()
    spec = PlayStart(
        id=uuid4(),
        package=pkg,
        actor=VY,
        place=pkg.places[0].id,
        minute=725,
        temperaments={MAI: Temperament(discretion=80)},
        goals={
            MAI: [
                ActiveGoal(
                    id="save_goal",
                    kind="save_money",
                    target_value=500000,
                    deadline_day=14,
                    priority=80,
                )
            ]
        },
        secrets=[
            SecretRecord(
                id="interview_secret",
                owner=MAI,
                holders=[MAI, HUY],
                topic_tags=["phỏng vấn"],
                summary="Phỏng vấn xin việc ở Đà Nẵng lúc 9 giờ sáng.",
                stakes="work",
            )
        ],
    )
    app = create_app(Settings("fixture"), url, fake_gen)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        await client.get("/api/profiles")
        v = (await client.post("/api/play", json=spec.model_dump(mode="json"))).json()

        async def send(body, channel="room", target=None):
            nonlocal v
            payload = PlayCommand(
                id=uuid4(),
                expected_revision=v["revision"],
                text=body,
                channel=channel,
                target=target,
            )
            r = await client.post(
                f"/api/play/{v['id']}/commands", json=payload.model_dump(mode="json")
            )
            assert r.status_code == 200
            v = r.json()
            return v

        # Public room question touches protected secret -> forced non-disclosure, summary withheld!
        await send('"Chị Mai ơi, chuyện phỏng vấn tới đâu rồi?"')
        assert decision_packets[-1]["secret_boundary"]["topic_protected"] is True
        assert "Đà Nẵng" not in json.dumps(decision_packets[-1], ensure_ascii=False)
        assert "Đà Nẵng" not in json.dumps(writer_packets[-1], ensure_ascii=False)
        assert v["trace"][0]["considered"][0]["resolution"] == "secret_protected"
        assert "không muốn nói" in v["feed"][-1]["text"]

        # Verify stress and social fields are exposed on PlayerCard and respond to pressure/work.
        mai_card = next(c for c in v["residents"] if c["id"] == MAI)
        assert 0 <= mai_card["stress"] <= 100 and 0 <= mai_card["social"] <= 100
        await send("*Tôi làm việc hết ca.*")
        vy_card = next(c for c in v["residents"] if c["id"] == VY)
        assert vy_card["stress"] > 20
