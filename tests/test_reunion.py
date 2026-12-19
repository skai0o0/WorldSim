"""Fictional counter drills. No provider or production database required."""

import json
from dataclasses import replace
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config

from server.config import ROOT, Settings, database_url
from server.inference import StreamError
from server.main import create_app
from server.memory import Episode, MemoryIndex
from server.scene.reunion import FRIEND, TEAMMATE, create, execute, plan
from server.scene.seed import HUY, SAU

HINT = '"Hồi đó mày làm thủ môn mà xài đồ nhà bếp, nhớ hông?"'
SHOW = "*Tôi tháo khẩu trang.*"
ASK = '"Còn nhớ chuyện bữa tao nhắn hông?"'
WAIT = "*Tôi đợi 3 giây.*"


def local(packet):
    return packet["lines"][0], {"model": "test"}


def play(state, command, writer=local):
    events, choices = [], []
    for step in plan(command):
        heard, trace, pause = execute(state, step, writer)
        assert not pause
        events.extend(heard)
        choices.extend(trace)
    return events, choices


def test_personal_time_partition_and_bounded_recall():
    base = Episode("older", HUY, "heard", -50, frozenset({"keeper"}))
    candidates = [
        base,
        replace(base, key="recent", observed_at=-2),
        replace(base, key="exact", cues=frozenset({"keeper", "gloves"})),
        replace(base, key="oldest", observed_at=-100),
        replace(base, key="future", observed_at=10),
        replace(base, key="private", contact=FRIEND, private=True, observed_at=0),
    ]
    dictionary = {"keeper": ["chụp gôn"], "gloves": ["bao tay"]}
    speech = "Bao tay chụp gôn!"
    for hidden in ("never_seen", "different"):
        outsiders = [replace(base, owner=SAU, key=hidden, observed_at=0)]
        index = MemoryIndex(outsiders + candidates, dictionary)
        assert index.retrieve(HUY, 0, speech).keys == ["exact", "recent", "older"]
        assert index.retrieve(HUY, 0, speech, recognized=FRIEND).keys == [
            "exact",
            "private",
            "recent",
        ]
        assert index.retrieve(SAU, 0, speech).keys == [hidden]
        assert not index.retrieve(TEAMMATE, 0, speech).matches


@pytest.mark.parametrize(
    "words",
    [
        HINT,
        '"Bữa đó tao phải lục đồ dưới bồn rửa cho mày đỡ cú sút đó."',
        '"Còn lấy bao tay rửa chén chụp gôn hông mày?"',
        "“Hồi cấp ba mày mượn đôi găng rửa bát, nhớ hông?”",
        '"Nhớ lần mày gác đền bằng đồ trong bếp không?"',
    ],
)
def test_identity_is_not_a_retrieval_key_until_seen(words):
    packets = []
    for variant, answer in (
        ("reunion", "recall_gloves"),
        ("teammate", "correct_guess"),
    ):
        state = create(variant)
        events, trace = play(state, words + WAIT)
        bid = trace[-1]
        assert bid.recall.recognition == "tentative"
        assert bid.choice == "ask_friend"
        assert bid.recall.memories == ["borrowed_gloves"]
        assert state["recognized"] is None
        for viewers, event in events:
            if HUY in viewers or SAU in viewers:
                assert not {FRIEND, TEAMMATE}.intersection({event.actor, event.target})
        packets.append(bid.writer["packet"])
        _, trace = play(state, SHOW + WAIT)
        assert trace[-1].choice == answer
        assert trace[-1].writer["packet"]["self_term"] == "tao"
    assert packets[0] == packets[1]
    assert packets[0]["address_term"] is None


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ('"Huy ơi!"', "answer_guest"),
        ('"Nhớ vụ đó hông?"', "ask_clue"),
        ('"Má tao tới giờ vẫn còn nhắc cái vụ hai thằng mình hồi đó đó."', "ask_clue"),
        ('"Lấy bao tay rửa chén trong bếp đi."', "continue"),
        ('"Hôm nay có ai chụp gôn không?"', "continue"),
        ('"Huy ơi, tao là Phúc. Mày còn nhớ chuyện bữa tao nhắn hông?"', "ask_clue"),
    ],
)
def test_sparse_or_ordinary_words_do_not_identify_a_face(text, intent):
    _, trace = play(create("reunion"), text + WAIT)
    assert trace[-1].choice == intent
    assert trace[-1].recall.recognition == "unknown"
    assert trace[-1].recall.memories == []


def test_changed_audience_is_checked_before_writing():
    state = create("reunion")
    play(state, SHOW + "*Tôi đợi 11 giây.*")
    events, trace = play(state, ASK + WAIT)
    assert trace[-1].choice == "ask_about_shop"
    assert "tính sang tiệm" in trace[-1].words
    assert all(SAU not in viewers for viewers, _ in events)
    # A customer enters at exactly +36, tied with the reply to a cue at +34.
    events, trace = play(state, "*Tôi đợi 19 giây.*" + ASK + WAIT)
    assert trace[0].choice == "ask_about_shop"
    assert trace[-1].choice == "defer_personal"
    assert trace[-1].recall.rechecked
    assert "sang tiệm" not in str(trace[-1].writer)
    assert "sang tiệm" not in str(events)
    assert all(FRIEND not in str(e) for viewers, e in events if SAU in viewers)


def test_private_episodes_never_cross_contacts_or_repeat_a_guess():
    state = create("teammate")
    play(state, SHOW + "*Tôi đợi 15 giây.*")
    _, trace = play(state, ASK + WAIT)
    assert trace[-1].choice == "ask_clue"
    assert "shop_plan" not in str(trace)
    assert "sang tiệm" not in str(trace)


def test_private_thoughts_missing_evidence_and_interrupted_guesses():
    state = create("reunion")
    events, trace = play(state, '*Tôi nghĩ "Lấy bao tay ra chụp gôn."*')
    assert not trace and len(events) == 1 and events[0][0] == [FRIEND]
    assert "bao tay" not in str(events)
    _, trace = play(state, HINT + SHOW + WAIT)
    assert trace[1].status == "cancelled" and trace[1].writer is None
    assert trace[-1].choice == "recall_gloves"
    _, trace = play(state, '"Nhớ vụ đó hông?"' + WAIT)
    assert trace[-1].choice == "recall_gloves"
    _, trace = play(state, '*Tôi đợi 31 giây.* "Nhớ vụ đó hông?"' + WAIT)
    assert trace[-1].choice == "ask_clue"
    _, trace = play(state, '"Đừng nhắc lại chuyện bữa tao nhắn."' + WAIT)
    assert trace[-1].status == "quiet"


def test_invalid_draft_isolated_and_service_outage_does_not_publish():
    state = create("reunion")
    _, trace = play(state, HINT + WAIT, lambda _: ("Mày sang tiệm chưa?", {}))
    assert trace[-1].writer["source"] == "approved_line"
    assert "tiệm" not in str(trace)

    def outage(packet):
        raise StreamError("timeout")

    events, trace = play(state, SHOW + WAIT, outage)
    assert trace[-1].status == "failed"
    assert not any(e.words for _, e in events)


def test_two_linked_fragments_and_stale_or_unrelated_turns():
    first = '"Hồi đi học mày làm thủ môn nhớ hông?"'
    next_line = '"Bữa đó tao phải lục đồ trong bếp cho mày đó."'
    for gap, expected in (
        (WAIT, True),
        ("*Tôi đợi 31 giây.*", False),
        ('"Cho một phần cơm." ' + WAIT, False),
    ):
        state = create("reunion")
        play(state, first + gap)
        _, trace = play(state, next_line + WAIT)
        assert (trace[-1].choice == "ask_friend") == expected
        assert (trace[-1].recall.context_at == 0) == expected


def test_future_messages_are_not_evidence_about_the_shop():
    state = create("reunion")
    play(state, SHOW + "*Tôi đợi 12 giây.*")
    _, trace = play(state, '"Tối nay tao nhắn mày sau nghen."' + WAIT)
    assert "shop_plan" not in str(trace)
    _, trace = play(state, '"Còn nhớ tin nhắn hồi đó về đám cưới hông?"' + WAIT)
    assert trace[-1].choice == "ask_clue"
    assert "sang tiệm" not in str(trace[-1].writer)


async def test_branch_replay_ownership_and_private_history():
    config = Config(str(ROOT / "alembic.ini"))
    url = config.attributes["database_url"] = database_url(test=True)
    command.upgrade(config, "head")
    calls = []

    async def generate(route, messages, publish, metrics):
        packet = json.loads(messages[1]["content"])
        calls.append(packet)
        return packet["lines"][0]

    app = create_app(Settings("fixture"), url, generate)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        await client.get("/api/profiles")
        branch = (
            (await client.post("/api/scenes?variant=reunion")).raise_for_status().json()
        )
        assert branch["actor"] == FRIEND
        path = "/api/scenes/" + branch["id"]
        command_body = {
            "id": str(uuid4()),
            "expected_revision": 0,
            "text": HINT + WAIT + SHOW + WAIT,
        }
        data = (
            (await client.post(path + "/turns", json=command_body))
            .raise_for_status()
            .json()
        )
        assert data["revision"] == 4
        assert (await client.post(path + "/turns", json=command_body)).json() == data
        assert (await client.get(path)).json() == data
        assert len(calls) == 2
        assert (
            await client.post(path + "/turns", json={**command_body, "actor": TEAMMATE})
        ).status_code == 422
        assert (
            await client.post(
                path + "/turns", json={**command_body, "id": str(uuid4())}
            )
        ).status_code == 409
        blocked = {
            "id": str(uuid4()),
            "expected_revision": 4,
            "text": WAIT + SHOW + ASK,
        }
        saved = (
            (await client.post(path + "/turns", json=blocked)).raise_for_status().json()
        )
        assert saved["revision"] == 5
        assert saved["turns"][-1]["reason"] == "already_unmasked"
        assert len(calls) == 2
        assert (await client.get(path + "/observations/" + SAU)).status_code == 200
        client.cookies.clear()
        await client.get("/api/profiles")
        assert (await client.get(path)).status_code == 404
        assert (await client.get(path + "/observations/" + HUY)).status_code == 404
