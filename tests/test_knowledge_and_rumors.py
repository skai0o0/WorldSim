"""Tests for M8 episodic memory (35+ day recall), rumor attribution, and 1,000-pair privacy."""

import json
import random
from copy import deepcopy
from uuid import uuid4

import httpx
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from server.config import ROOT, Settings, database_url
from server.context_compiler import (
    DECISION_TOKEN_LIMIT,
    WRITER_TOKEN_LIMIT,
    compress_rumor_episodes,
    enforce_token_budget,
    estimate_tokens,
    order_for_kv_cache,
)
from server.life.psychology import SecretRecord, evaluate_secret_guard
from server.life.templates import alley
from server.main import create_app
from server.play.clock import World, fresh
from server.play.contracts import PlayCommand, PlayStart, Temperament
from server.play.dialogue import build_packet
from server.play.rumors import record_shareable_claim, relay_claim
from server.scene.seed import HUY, MAI, SAU, VY


def _spec(minute=725):
    pkg = alley()
    return PlayStart(
        id=uuid4(),
        package=pkg,
        actor=VY,
        place=pkg.places[0].id,
        minute=minute,
        temperaments={
            MAI: Temperament(discretion=40),
            HUY: Temperament(discretion=40),
            SAU: Temperament(discretion=40),
        },
    )


async def test_35_day_long_horizon_episode_recall_under_budget():
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    captured_decisions = []
    captured_writers = []

    async def fake_gen(route, messages, publish, metrics):
        packet = json.loads(messages[-1]["content"])
        if packet.get("task") == "appraise":
            captured_decisions.append(packet)
            # Choose episode matching the rare Day 1 number if present.
            hit = next(
                (e["id"] for e in packet["episodes"] if "9427" in e["text"]), 0
            )
            return json.dumps({"move": "reply", "reaction": "neutral", "memory": hit})
        captured_writers.append(packet)
        return "Em nhớ phòng 9427."

    app = create_app(Settings("fixture"), url, fake_gen)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        await client.get("/api/profiles")
        spec = _spec(minute=725)
        res = await client.post("/api/play", json=spec.model_dump(mode="json"))
        assert res.status_code == 200
        v = res.json()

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

        # Day 1 memorable private whisper with a unique locker code 9427.
        await send(
            '"Chị Mai ơi, tủ đồ dự phòng số 9427 em để chìa khóa chỗ kệ gỗ."',
            channel="whisper",
            target=MAI,
        )

        # Advance 35 simulated days (35 * 1440 min) and inject >120 intermediate observations
        # directly into play_memories to exceed the old LIMIT 100 short-term window.
        engine = create_engine(url, pool_pre_ping=True)
        with engine.begin() as conn:
            filler = []
            for i in range(130):
                filler.append(
                    {
                        "sid": v["id"],
                        "rev": v["revision"],
                        "n": 1000 + i,
                        "viewer": MAI,
                        "audience": sorted([MAI, VY]),
                        "event": json.dumps(
                            {
                                "at": 1000 + i,
                                "kind": "room",
                                "source": VY,
                                "target": MAI,
                                "place": "rice_shop",
                                "text": f"Chuyện vặt thường ngày số {i}.",
                            },
                            ensure_ascii=False,
                        ),
                    }
                )
            conn.execute(
                text(
                    """INSERT INTO play_memories(session_id, revision, ordinal, viewer, audience, event)
                    VALUES (:sid, :rev, :n, :viewer, :audience, CAST(:event AS jsonb))"""
                ),
                filler,
            )
            ep_count = conn.execute(
                text("SELECT COUNT(*) FROM play_episodes WHERE session_id = :sid AND owner = :o"),
                {"sid": v["id"], "o": MAI},
            ).scalar()
            assert ep_count >= 1
        engine.dispose()

        for _ in range(35):
            await send("*Tôi chờ 1440 phút.*")
        assert v["elapsed"] >= 35 * 1440

        # Ask privately on Day 36 about the locker code 9427.
        await send(
            '"Chị Mai ơi, tủ đồ số 9427 em dặn để chìa ở đâu vậy chị?"',
            channel="whisper",
            target=MAI,
        )
        assert v["status"] == "done"
        assert any("9427" in e["text"] for e in captured_decisions[-1]["episodes"])
        assert v["trace"][0]["compiler"]["long_term_hits"] >= 1
        assert v["trace"][0]["compiler"]["decision"]["estimated_tokens"] <= DECISION_TOKEN_LIMIT
        assert v["trace"][0]["compiler"]["writer"]["estimated_tokens"] <= WRITER_TOKEN_LIMIT
        assert captured_writers[-1]["recalled"] is not None
        assert "9427" in captured_writers[-1]["recalled"]["text"]
        # Verify KV-cache stable prefix ordering.
        assert list(captured_decisions[-1].keys())[:3] == ["task", "resident", "listener"]
        assert list(captured_writers[-1].keys())[:4] == ["resident", "age", "occupation", "voice"]


def test_multi_hop_rumor_attribution_and_deduplication():
    world = fresh(_spec(minute=725))
    claim = "Cửa kho bị kẹt chốt từ sáng sớm."
    record_shareable_claim(
        world,
        SAU,
        "gate_jam",
        claim,
        immediate_speaker=SAU,
        original_source=SAU,
    )
    # SAU tells both MAI and HUY (citing SAU).
    relay_claim(world, SAU, MAI, "gate_jam", attribute=True)
    relay_claim(world, SAU, HUY, "gate_jam", attribute=True)
    # Both MAI and HUY relay to VY citing SAU -> still ONLY 1 independent origin!
    relay_claim(world, MAI, VY, "gate_jam", attribute=True)
    relay_claim(world, HUY, VY, "gate_jam", attribute=True)

    vy_belief = world.state["beliefs"][VY]["rumor:gate_jam"]
    assert vy_belief["payload"]["independent_origins"] == 1
    assert vy_belief["payload"]["known_origins"] == [SAU]
    assert set(vy_belief["payload"]["immediate_speakers"]) == {MAI, HUY}

    # Unnamed relay adds 0 independent origins.
    record_shareable_claim(
        world,
        SAU,
        "unnamed_tip",
        "Trưa nay nghỉ sớm.",
        immediate_speaker=SAU,
        original_source=SAU,
    )
    relay_claim(world, SAU, VY, "unnamed_tip", attribute=False)
    unnamed = world.state["beliefs"][VY]["rumor:unnamed_tip"]
    assert unnamed["payload"]["independent_origins"] == 0
    assert unnamed["payload"]["unknown_origin_count"] == 1

    compressed, count = compress_rumor_episodes(
        [
            {"channel": "reported_claim", "original_source": "Cô Sáu", "text": claim},
            {"channel": "reported_claim", "original_source": "Cô Sáu", "text": claim},
            {"channel": "reported_claim", "original_source": None, "text": "Khác."},
        ]
    )
    assert count == 1 and len(compressed) == 2
    assert compressed[0]["corroboration"] == "single_origin"
    assert compressed[0]["report_count"] == 2
    assert compressed[1]["corroboration"] == "unverified_unknown_origin"


def test_thousand_pair_counterfactual_privacy_invariant():
    rng = random.Random(202612)
    base_spec = _spec(minute=725)
    base_world = fresh(base_spec)
    choice_c = {
        "speaker": HUY,
        "listener": VY,
        "addressed": True,
        "channel": "room",
        "audience": sorted([HUY, MAI, VY]),
        "initiative": False,
        "text": "Hôm nay bán sao rồi anh?",
    }
    choice_private = {
        "speaker": MAI,
        "listener": VY,
        "addressed": True,
        "channel": "whisper",
        "audience": sorted([MAI, VY]),
        "public": False,
        "initiative": False,
        "text": "Chị nói em nghe chuyện phỏng vấn nha.",
    }
    from server.play.cognition import Appraisal, prepare

    for idx in range(1000):
        secret_a = f"Lý do bí mật A-{idx}-{rng.randint(1000, 9999)}"
        secret_b = f"Lý do bí mật B-{idx}-{rng.randint(1000, 9999)}"
        spec_a = base_spec.model_copy(
            update={
                "secrets": [
                    SecretRecord(
                        id="move_secret",
                        owner=MAI,
                        holders=[MAI, VY],
                        topic_tags=["phỏng vấn"],
                        summary=secret_a,
                    )
                ]
            }
        )
        spec_b = base_spec.model_copy(
            update={
                "secrets": [
                    SecretRecord(
                        id="move_secret",
                        owner=MAI,
                        holders=[MAI, VY],
                        topic_tags=["phỏng vấn"],
                        summary=secret_b,
                    )
                ]
            }
        )
        state_a = deepcopy(base_world.state)
        state_b = deepcopy(base_world.state)
        state_a.setdefault("rumor_pool", {})[MAI] = {
            "priv": {"text": secret_a, "known_origins": [MAI], "immediate_speakers": [MAI]}
        }
        state_b.setdefault("rumor_pool", {})[MAI] = {
            "priv": {"text": secret_b, "known_origins": [MAI], "immediate_speakers": [MAI]}
        }
        world_a = World(spec_a, state_a)
        world_b = World(spec_b, state_b)

        # Uninformed resident HUY sees ZERO difference in decision or writer packet.
        dec_a = order_for_kv_cache(prepare(world_a, choice_c, []), stage="decision")
        dec_b = order_for_kv_cache(prepare(world_b, choice_c, []), stage="decision")
        assert json.dumps(dec_a, ensure_ascii=False) == json.dumps(dec_b, ensure_ascii=False)

        dummy_dec = type("D", (), {"move": "reply", "reaction": "neutral", "memory": 0})()
        wr_a = order_for_kv_cache(build_packet(world_a, choice_c, [], dummy_dec, None), stage="writer")
        wr_b = order_for_kv_cache(build_packet(world_b, choice_c, [], dummy_dec, None), stage="writer")
        assert json.dumps(wr_a, ensure_ascii=False) == json.dumps(wr_b, ensure_ascii=False)
        assert "bí mật" not in json.dumps(wr_a, ensure_ascii=False)

        # Positive control: authorized private holder MAI DOES get the secret summary.
        if idx < 10:
            ga = evaluate_secret_guard(world_a, choice_private)
            gb = evaluate_secret_guard(world_b, choice_private)
            assert ga["summary"] != gb["summary"]
            assert not ga["protected"]

    # Token budget trimmer preserves essential keys while dropping oldest non-essential items.
    big = {
        "task": "appraise",
        "resident": "Huy",
        "address": {"self_term": "anh", "address_term": "em"},
        "episodes": [
            {"id": i, "text": "Nội dung dài " * 25} for i in range(1, 10)
        ],
        "heard": "Anh có nhớ không?",
    }
    trimmed, meta = enforce_token_budget(big, limit=DECISION_TOKEN_LIMIT, list_key="episodes")
    assert meta["dropped_items"] > 0
    assert estimate_tokens(trimmed) <= DECISION_TOKEN_LIMIT
    assert trimmed["heard"] == "Anh có nhớ không?"
    assert trimmed["address"] == {"self_term": "anh", "address_term": "em"}
    assert Appraisal.__name__ == "Appraisal"
