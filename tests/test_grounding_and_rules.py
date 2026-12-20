"""Tests for M7 declarative creator rules, affordances, locks, and open action grounding."""

import json
from datetime import date
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config

from server.config import ROOT, Settings, database_url
from server.life.package import (
    Bond,
    Furnishing,
    LifeProfile,
    Package,
    Place,
    Zone,
)
from server.life.rules import AccessRule, Affordance, NormRule, StateDelta
from server.life.state import digest
from server.life.templates import alley
from server.main import create_app
from server.play.contracts import PlayCommand, PlayStart


def test_legacy_package_digests_are_unchanged():
    default_dump = alley().model_dump(mode="json")
    market_dump = alley(True).model_dump(mode="json")
    assert "access_rules" not in default_dump and "norm_rules" not in default_dump
    assert "privacy" not in json.dumps(default_dump)
    assert "affordances" not in json.dumps(default_dump)
    assert digest(default_dump).startswith("606e65939379")
    assert digest(market_dump).startswith("cd9ec60d846b")


def cafe_package(*, access_rules=(), norm_rules=()):
    return Package(
        name="Quán Cà Phê Mây",
        start_date=date(2026, 12, 1),
        seed=42,
        meal_price=30000,
        places=[
            Place(
                id="cafe",
                name="Quán cà phê",
                meals=10,
                walk=2,
                zones=[
                    Zone(
                        id="front",
                        name="Quầy trước",
                        links=["back", "room_a"],
                        access="public",
                        stations=["linh"],
                        objects=[
                            Furnishing(
                                id="espresso",
                                name="máy pha cà phê",
                                description="Máy pha còn nóng.",
                                charges=1,
                                initial_state="ready",
                                affordances=[
                                    Affordance(
                                        id="brew_coffee",
                                        label="pha cà phê",
                                        aliases=["làm một ly cà phê"],
                                        cost=15000,
                                        effect=StateDelta(
                                            energy=10,
                                            stress=-5,
                                            minutes=3,
                                            next_state="warm",
                                            consume_charge=True,
                                        ),
                                        actor_text="pha một ly cà phê nóng.",
                                        witness_text="pha một ly cà phê ở quầy.",
                                    )
                                ],
                            ),
                            Furnishing(
                                id="notebook",
                                name="sổ ghi chú",
                                description="Cuốn sổ bìa vải.",
                                portable=True,
                                readable_text="Mật mã kho: chỉ giao ca lúc 17 giờ.",
                            ),
                            Furnishing(
                                id="jacket",
                                name="áo khoác nâu",
                                description="Áo khoác mỏng.",
                                portable=True,
                                wearable=True,
                            ),
                        ],
                    ),
                    Zone(
                        id="back",
                        name="Kho sau",
                        links=["front"],
                        access="staff",
                        privacy="semi_private",
                    ),
                    Zone(
                        id="room_a",
                        name="Phòng nghỉ",
                        links=["front"],
                        access="public",
                        privacy="private",
                        lockable=True,
                        locked=False,
                        objects=[
                            Furnishing(
                                id="diary",
                                name="nhật ký",
                                description="Cuốn nhật ký nhỏ.",
                                readable_text="Ghi chú riêng.",
                                affordances=[
                                    Affordance(
                                        id="write_note",
                                        label="viết nhật ký",
                                        requires_privacy="private",
                                        visibility="self",
                                        effect=StateDelta(stress=-8, minutes=5),
                                        actor_text="viết vài dòng nhật ký.",
                                    )
                                ],
                            )
                        ],
                    ),
                ],
            ),
            Place(
                id="home_an",
                name="Nhà An",
                meals=5,
                walk=3,
            ),
        ],
        people=[
            LifeProfile(
                id="an",
                name="An",
                age=24,
                home="home_an",
                work="cafe",
                job="Khách quen",
                goal="Nghỉ ngơi",
                pursuit="study",
                outfit="Áo thun trắng",
                uniform="Tạp dề",
                start=480,
                finish=960,
                day_off=6,
                cash=50000,
                wage=150000,
                manager=False,
            ),
            LifeProfile(
                id="linh",
                name="Linh",
                age=26,
                home="home_an",
                work="cafe",
                job="Pha chế",
                goal="Trực quán",
                pursuit="savings",
                outfit="Áo sơ mi",
                uniform="Tạp dề nâu",
                start=480,
                finish=960,
                day_off=5,
                cash=80000,
                wage=180000,
                manager=True,
            ),
        ],
        bonds=[
            Bond(actor="an", target="linh", kind="friend", own="mình", other="bạn"),
            Bond(actor="linh", target="an", kind="friend", own="mình", other="bạn"),
        ],
        boards=[],
        access_rules=list(access_rules),
        norm_rules=list(norm_rules),
    )


def test_rule_conflict_detection():
    with pytest.raises(ValueError, match="conflicting_access_rules"):
        cafe_package(
            access_rules=[
                AccessRule(
                    id="r1",
                    name="Open",
                    priority=10,
                    site="cafe",
                    zone="back",
                    access="public",
                    hours=(480, 720),
                ),
                AccessRule(
                    id="r2",
                    name="Closed",
                    priority=10,
                    site="cafe",
                    zone="back",
                    access="closed",
                    hours=(600, 900),
                ),
            ]
        )

    with pytest.raises(ValueError, match="conflicting_norm_rules"):
        cafe_package(
            norm_rules=[
                NormRule(
                    id="n1",
                    name="No lock",
                    priority=5,
                    site="cafe",
                    forbid=["toggle_lock"],
                    reason="no_lock",
                ),
                NormRule(
                    id="n2",
                    name="No lock manager",
                    priority=5,
                    site="cafe",
                    forbid=["toggle_lock"],
                    exempt_role="manager",
                    reason="staff_only",
                ),
            ]
        )

    with pytest.raises(ValueError, match="invalid_zone_lock"):
        Place(
            id="p",
            name="P",
            meals=1,
            walk=1,
            zones=[
                Zone(id="entry", name="Sảnh", links=["inner"]),
                Zone(id="inner", name="Trong", links=["entry"], lockable=False, locked=True),
            ],
        ).validate_layout({}, set())


async def test_affordances_locks_read_wear_give_and_grounding():
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")

    planner_replies = []

    async def fake_gen(route, messages, publish, metrics):
        packet = json.loads(messages[-1]["content"])
        if packet.get("task") == "interpret":
            return json.dumps({"actions": planner_replies.pop(0)})
        return json.dumps({"move": "quiet", "reaction": "neutral", "memory": 0})

    pkg = cafe_package(
        norm_rules=[
            NormRule(
                id="no_wear_front",
                name="Giữ đồng phục",
                priority=10,
                site="cafe",
                zone="front",
                forbid=["wear_item"],
                exempt_role="manager",
                reason="dress_code",
            )
        ]
    )
    # Remove an's work at cafe so norm rule applies to a non-staff visitor? Actually an works there;
    # set exempt_role="manager" so non-manager An is blocked in front zone.
    app = create_app(Settings("fixture"), url, fake_gen)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        await client.get("/api/profiles")
        start = PlayStart(
            id=uuid4(), package=pkg, actor="an", place="cafe", minute=600
        )
        res = await client.post("/api/play", json=start.model_dump(mode="json"))
        assert res.status_code == 200
        v = res.json()

        async def cmd(text):
            nonlocal v
            payload = PlayCommand(
                id=uuid4(), expected_revision=v["revision"], text=text
            )
            r = await client.post(
                f"/api/play/{v['id']}/commands", json=payload.model_dump(mode="json")
            )
            assert r.status_code == 200
            v = r.json()
            return v

        # 1. Ground custom affordance + strip third-party assertion.
        planner_replies.append(["aff_espresso_brew_coffee"])
        await cmd("*Tôi nhẹ nhàng pha cà phê rồi Linh cười tươi.*")
        assert v["status"] == "done"
        assert v["trace"][0]["calls"][0]["stripped_third_party"] is True
        assert v["residents"][0]["cash"] == 35000
        assert v["elapsed"] == 603
        # Second use blocked by depleted charges.
        await cmd("*Tôi pha cà phê.*")
        assert v["reason"] == "depleted"

        # 2. Private read stays private to actor.
        await cmd("*Tôi đọc sổ ghi chú.*")
        assert any("Mật mã kho" in e["text"] for e in v["feed"])
        linh_obs = (await client.get(f"/api/play/{v['id']}/memories/linh")).json()
        assert all("Mật mã kho" not in e["text"] for e in linh_obs)

        # 3. NormRule blocks wear_item for non-manager An.
        await cmd("*Tôi mặc áo khoác nâu.*")
        assert v["reason"] == "dress_code"

        # 4. Expressive free-form posture/gesture grounds safely via logic route.
        planner_replies.append(["expressive_act"])
        await cmd("*Tôi dựa lưng vào quầy khẽ thở.*")
        assert v["status"] == "done"
        assert any("dựa lưng" in e["text"] for e in v["feed"])

        # 5. Lockable room + private affordance.
        await cmd("*Tôi đi vào Phòng nghỉ.*")
        assert v["residents"][0]["zone"] == "room_a"
        await cmd("*Tôi khóa cửa.*")
        assert v["status"] == "done"
        await cmd("*Tôi khóa cửa.*")
        assert v["reason"] == "already_locked"
        await cmd("*Tôi viết nhật ký.*")
        assert v["status"] == "done"
        assert v["elapsed"] == 609
        await cmd("*Tôi mở khóa cửa.*")
        assert v["status"] == "done"

        # 6. Pick up and give portable notebook to Linh.
        await cmd("*Tôi đi vào Quầy trước.*")
        await cmd("*Tôi cầm sổ ghi chú.*")
        assert v["table"]["held"]["id"] == "notebook"
        await cmd("*Tôi đưa sổ ghi chú cho Linh.*")
        assert v["status"] == "done"
        assert v["table"]["held"] is None
        assert any("đưa sổ ghi chú cho Linh" in e["text"] for e in v["feed"])
