"""Tests for M10 age gate, creator intimacy policy, privacy checks, consent, and withdrawal."""

import json
from datetime import date
from uuid import uuid4

import httpx
from alembic import command
from alembic.config import Config

from server.config import LOCAL, ROOT, Settings, database_url
from server.life.package import Bond, LifeProfile, Package, Place, Zone
from server.main import create_app
from server.play.contracts import (
    DatingRule,
    PlayCommand,
    PlayStart,
    RomanticInterest,
)
from server.play.intimacy import stop_words
from server.routing import RoutePolicy, TaskRouter


def adult_world(*, mode="adult_explicit", family_pair=False):
    return Package(
        name="Khu Trọ Riêng",
        start_date=date(2026, 12, 1),
        seed=9,
        meal_price=25000,
        intimacy_mode=mode,
        places=[
            Place(
                id="rooms",
                name="Dãy trọ",
                meals=10,
                walk=2,
                zones=[
                    Zone(id="hall", name="Hành lang", links=["room_1"], access="public"),
                    Zone(
                        id="room_1",
                        name="Phòng 1",
                        links=["hall"],
                        access="public",
                        privacy="private",
                        lockable=True,
                        locked=False,
                        stations=["linh"],
                    ),
                ],
            ),
            Place(id="shop", name="Quán nước", meals=5, walk=3),
        ],
        people=[
            LifeProfile(
                id="an",
                name="An",
                age=25,
                home="rooms",
                work="shop",
                job="Khách",
                goal="Nghỉ ngơi",
                pursuit="study",
                outfit="Áo thun",
                uniform="Tạp dề",
                start=480,
                finish=960,
                day_off=6,
                cash=100000,
                wage=150000,
                manager=False,
            ),
            LifeProfile(
                id="linh",
                name="Linh",
                age=26,
                home="rooms",
                work="shop",
                job="Thiết kế",
                goal="Làm việc",
                pursuit="craft",
                outfit="Áo sơ mi",
                uniform="Đồng phục",
                start=480,
                finish=960,
                day_off=6,
                cash=120000,
                wage=180000,
                manager=True,
            ),
            LifeProfile(
                id="minh",
                name="Minh",
                age=29,
                home="rooms",
                work="shop",
                job="Hàng xóm",
                goal="Đọc sách",
                pursuit="study",
                outfit="Áo len",
                uniform="Đồng phục",
                start=480,
                finish=960,
                day_off=6,
                cash=90000,
                wage=140000,
                manager=False,
            ),
        ],
        bonds=[
            Bond(
                actor="an",
                target="linh",
                kind="family" if family_pair else "friend",
                own="anh",
                other="em",
            ),
            Bond(
                actor="linh",
                target="an",
                kind="family" if family_pair else "friend",
                own="em",
                other="anh",
            ),
            Bond(actor="an", target="minh", kind="neighbor", own="mình", other="bạn"),
            Bond(actor="minh", target="an", kind="neighbor", own="mình", other="bạn"),
        ],
        boards=[],
    )


def _spec(pkg, *, ceiling="intimate", pref="private_locked", requires_dating=False):
    return PlayStart(
        id=uuid4(),
        package=pkg,
        actor="an",
        place="rooms",
        minute=1200,
        interests=[
            RomanticInterest(
                owner="linh",
                toward="an",
                attraction=80,
                approach="open",
                hand_holding="ask",
                intimacy_ceiling=ceiling,
                privacy_preference=pref,
                requires_dating=requires_dating,
            )
        ],
        dating_rule=DatingRule(
            attraction=50, closeness=20, trust=40, max_friction=10, days_together=1
        ),
    )


async def test_age_gate_privacy_progression_routing_and_withdrawal():
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    seen_packets = []

    async def fake_gen(route, messages, publish, metrics):
        pkt = json.loads(messages[-1]["content"])
        seen_packets.append((route.id, pkt))
        if pkt.get("task") == "personal":
            return pkt["alternatives"][0]
        return json.dumps({"move": "quiet", "reaction": "neutral", "memory": 0})

    owner_route = Settings("secret-owner", base=LOCAL, id="owner_self", allow_adult=True)
    app = create_app(owner_route, url, fake_gen)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        await client.get("/api/profiles")
        # 1. Age gate blocks adult_explicit before confirmation.
        spec = _spec(adult_world(mode="adult_explicit"))
        denied = await client.post("/api/play", json=spec.model_dump(mode="json"))
        assert denied.status_code == 403 and denied.json()["detail"] == "age_verification_required"

        bad_confirm = await client.post("/api/sessions/verify-age", json={"confirmed_adult": False})
        assert bad_confirm.status_code == 422
        ok_confirm = await client.post("/api/sessions/verify-age", json={"confirmed_adult": True})
        assert ok_confirm.status_code == 200 and ok_confirm.json()["age_verified"] is True

        v = (await client.post("/api/play", json=spec.model_dump(mode="json"))).json()
        assert v["age_verified"] is True and v["intimacy_mode"] == "adult_explicit"

        async def send(text, channel="room", target=None):
            nonlocal v
            payload = PlayCommand(
                id=uuid4(),
                expected_revision=v["revision"],
                text=text,
                channel=channel,
                target=target,
            )
            r = await client.post(
                f"/api/play/{v['id']}/commands", json=payload.model_dump(mode="json")
            )
            assert r.status_code == 200
            v = r.json()
            return v

        # 2. In public/unlocked room before locking -> suggests private/locked room, does not advance stage.
        await send("*Tôi đi vào Phòng 1.*")
        await send("*Tôi âu yếm Linh.*")
        assert v["intimacy"] is None
        assert any("phòng riêng" in e["text"] or "kín đáo" in e["text"] for e in v["feed"])

        # 3. Lock the private room; jumping straight to explicit intimacy without close/kiss asks to slow down!
        await send("*Tôi khóa cửa.*")
        await send("*Tôi gần gũi thân mật với Linh.*")
        assert v["intimacy"] is None

        # 4. Step-by-step mutual progression: kiss -> intimate_touch -> explicit_intimacy!
        await send("*Tôi ôm Linh.*")
        assert v["intimacy"] and v["intimacy"]["stage"] == "embrace_kiss"
        await send("*Tôi âu yếm Linh.*")
        assert v["intimacy"] and v["intimacy"]["stage"] == "intimate_touch"
        assert seen_packets[-1][1].get("sensitivity") == "adult_private"
        assert seen_packets[-1][1].get("intimacy_mode") == "adult_explicit"
        await send("*Tôi gần gũi thân mật với Linh.*")
        assert v["intimacy"] and v["intimacy"]["stage"] == "afterglow"

        # Third-party bystander Minh has zero observation of the private room intimacy.
        minh_obs = (await client.get(f"/api/play/{v['id']}/memories/minh")).json()
        assert all("ở lại với" not in e["text"].lower() and "khóa cửa" not in e["text"].lower() for e in minh_obs)
        assert all(e["kind"] != "whisper" for e in minh_obs)

        # 5. Live toggle to romantic_fade works seamlessly.
        r = await client.post(
            f"/api/play/{v['id']}/intimacy-mode", json={"mode": "romantic_fade"}
        )
        assert r.status_code == 200 and r.json()["intimacy_mode"] == "romantic_fade"
        v = r.json()

        # 6. Instant withdrawal clears active intimacy immediately.
        await send("*Tôi dừng lại.*")
        assert v["intimacy"] is None

        # 7. Family pair is always blocked.
        fam_spec = _spec(adult_world(mode="romantic_fade", family_pair=True))
        fam_spec.interests = []
        v_fam = (await client.post("/api/play", json=fam_spec.model_dump(mode="json"))).json()
        r = await client.post(
            f"/api/play/{v_fam['id']}/commands",
            json=PlayCommand(
                id=uuid4(),
                expected_revision=v_fam["revision"],
                text="*Tôi đi vào Phòng 1.* *Tôi ôm Linh.*",
            ).model_dump(mode="json"),
        )
        assert r.json()["reason"] == "family"


async def test_adult_explicit_blocks_non_adult_hosted_route(monkeypatch):
    monkeypatch.setenv("WORLDSIM_ENABLE_HOSTED", "1")
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")

    async def guard_gen(route, messages, publish, metrics):
        pkt = json.loads(messages[-1]["content"])
        if pkt.get("sensitivity") == "adult_private":
            raise AssertionError("Must never dispatch adult_private to non-adult route")
        if pkt.get("task") == "personal":
            return pkt["alternatives"][0]
        return json.dumps({"move": "quiet", "reaction": "neutral", "memory": 0})

    non_adult = Settings(
        "hosted-key",
        base="https://openrouter.ai/api/v1",
        endpoint="openrouter",
        codec="openrouter",
        id="hosted_non_adult",
        allow_adult=False,
    )
    router = TaskRouter(
        non_adult,
        chat_routes={"hosted_non_adult": non_adult},
        policy=RoutePolicy(
            writer_profile="hosted_non_adult",
            logic_profile="hosted_non_adult",
            adult_decision_profile="hosted_non_adult",
        ),
    )
    app = create_app(non_adult, url, guard_gen, task_router=router)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        await client.get("/api/profiles")
        await client.post("/api/sessions/verify-age", json={"confirmed_adult": True})
        spec = _spec(adult_world(mode="adult_explicit"), pref="any_quiet")
        v = (await client.post("/api/play", json=spec.model_dump(mode="json"))).json()
        for cmd in ("*Tôi đi vào Phòng 1.*", "*Tôi khóa cửa.*", "*Tôi ôm Linh.*"):
            r = await client.post(
                f"/api/play/{v['id']}/commands",
                json=PlayCommand(
                    id=uuid4(), expected_revision=v["revision"], text=cmd
                ).model_dump(mode="json"),
            )
            v = r.json()
        r = await client.post(
            f"/api/play/{v['id']}/commands",
            json=PlayCommand(
                id=uuid4(), expected_revision=v["revision"], text="*Tôi âu yếm Linh.*"
            ).model_dump(mode="json"),
        )
        assert r.json()["reason"] == "adult_route_unavailable"


def test_intimacy_stop_words():
    for phrase in (
        "Dừng lại đi",
        "Khoan đã anh ơi, dừng lại",
        "Em chưa sẵn sàng đâu",
        "Thôi đừng hôn nữa",
        "Anh ơi, buông tay em ra nha",
    ):
        assert stop_words(phrase) is True
    assert stop_words("Mình đi ăn cơm nha?") is False
