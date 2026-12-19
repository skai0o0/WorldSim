"""A form of address belongs to a direction, context and audience."""

import pytest

from server.play import addressing
from server.play.clock import World, fresh
from server.scene.seed import HUY, MAI, VY
from tests.test_play import begin, decision, heard_by, setup, submit

pytest_plugins = ["tests.test_play"]

REQUEST = '"Anh Huy ơi, từ giờ anh gọi em là Út nha."'
ASK = '"Anh Huy ơi, giờ anh gọi em là gì?"'
STOP = '"Anh Huy ơi, đừng gọi em là Út nữa nha."'


def card(view, speaker=HUY):
    return next(p for p in view["residents"] if p["id"] == speaker)


def address(view, speaker=HUY):
    return card(view, speaker)["address"]


@pytest.mark.parametrize(
    "text",
    [
        "Hôm qua anh gọi em là Út.",
        "Chị Mai nói anh cứ gọi em là Út.",
        "Anh gọi em lại sau nha.",
        "Anh gọi điện cho em nha.",
        "Nếu anh gọi em là Út thì sao?",
        "Anh ơi, anh gọi em dậy nha.",
        "Anh đừng gọi em nữa.",
        "Anh gọi em là Út, em sẽ cho mượn tiền.",
    ],
)
def test_reports_conditions_and_phone_instructions_are_not_corrections(text):
    assert addressing.parse(text) is None


async def test_usage_changes_one_direction_after_an_accepted_line(local):
    client, calls = local
    v = await begin(client)
    package = v["package"]
    original = card(v, VY)["connections"]
    v = await submit(client, v, REQUEST)
    assert v["trace"][0]["form"]["result"] == "accepted"
    assert address(v)["address_term"] == "Út"
    assert card(v)["relationship"]["other"] == "Út"
    assert v["feed"][-2]["text"] == REQUEST[1:-1] and "Út" in v["feed"][-1]["text"]
    assert address(v, MAI)["address_term"] == "em"
    assert card(v, VY)["connections"] == original and v["package"] == package
    assert (
        next(p for p in card(v)["connections"] if p["target"] == VY)["address_term"]
        == "Út"
    )
    assert calls[-1]["task"] == "address_form" and calls.decisions[-1]["episodes"] == []
    v = await submit(client, v, ASK)
    assert v["feed"][-1]["text"] == "Anh gọi là Út."
    v = await submit(client, v, '"Bữa nay anh mấy giờ tan ca?"')
    assert (
        calls[-1]["task"] == "shift_time"
        and calls[-1]["address"]["address_term"] == "Út"
    )
    assert all("em ơi" not in line for line in calls[-1]["alternatives"])
    v = await submit(client, v, '"Chị Mai ơi, chị gọi em là gì?"')
    assert (
        "Út" not in v["feed"][-1]["text"]
        and calls[-1]["address"]["address_term"] == "em"
    )
    v = await submit(client, v, STOP)
    assert (
        address(v)["address_term"] == "em"
        and v["trace"][0]["form"]["result"] == "withdrawn"
    )
    v = await submit(client, v, ASK)
    assert "Út" not in v["feed"][-1]["text"]


@pytest.mark.parametrize(
    ("move", "lines", "result"),
    [
        ("decline", [], "decline"),
        ("quiet", [], "silent"),
        ("clarify", [], "clarify"),
        ("reply", ["SILENCE"], "silent"),
        ("reply", [None], "failed"),
        ("reply", ["Anh gọi là Bé.", "Anh gọi là Bé."], "failed"),
    ],
)
async def test_no_accepted_line_no_new_usage(local, move, lines, result):
    client, calls = local
    calls.planned = [decision(move)]
    calls.discussion_lines = lines.copy()
    v = await submit(client, await begin(client), REQUEST)
    assert v["trace"][0]["form"]["result"] == result
    assert not address(v)["rules"] and address(v)["address_term"] == "em"


@pytest.mark.parametrize("outcome", ["quiet", "unavailable"])
async def test_removal_survives_silence_or_an_outage(local, outcome):
    client, calls = local
    v = await submit(client, await begin(client), REQUEST)
    if outcome == "quiet":
        calls.planned = [decision("quiet")]
    else:
        calls.discussion_lines = [None]
    v = await submit(client, v, STOP)
    assert v["trace"][0]["form"]["result"] == "withdrawn"
    assert address(v)["address_term"] == "em"
    v = await submit(client, v, ASK)
    assert "Út" not in v["feed"][-1]["text"]


async def test_whisper_changes_private_usage_only_and_does_not_leak_into_public_packets(
    local,
):
    client, calls = local
    public = []
    for secret in ("Út", "Hạt Dẻ"):
        ask = REQUEST.replace("Út", secret)
        v = await submit(
            client, await begin(client), ask, channel="whisper", target=HUY
        )
        assert address(v)["rules"][0]["scope"] == "private"
        assert address(v)["address_term"] == "em"
        assert secret not in str(await heard_by(client, v, MAI))
        v = await submit(client, v, ASK, channel="message", target=HUY)
        assert secret in v["feed"][-1]["text"]
        v = await submit(client, v, '"Anh Huy ơi, dạo này anh tính làm gì?"')
        assert calls[-1]["address"] == {"self_term": "anh", "address_term": "em"}
        public.append((calls.decisions[-1], calls[-1]))
        assert secret not in str(public[-1])
    assert public[0] == public[1]


async def test_draft_then_unread_message_then_choice_at_wake(local):
    client, calls = local
    v = await begin(client, setup(minute=360))
    text = '"Chị Mai ơi, từ nay chị kêu em bằng Út nghen."'
    v = await submit(client, v, "*Tôi soạn nháp cho chị Mai.* " + text)
    assert not address(v, MAI)["rules"] and not calls
    v = await submit(client, v, "*Tôi gửi bản nháp.*")
    assert not address(v, MAI)["rules"] and not calls
    v = await submit(client, v, "*Tôi chờ 31 phút.*")
    assert address(v, MAI)["address_term"] == "Út"
    assert v["trace"][0]["form"]["at"] == 390
    assert address(v, MAI)["rules"][0]["at"] == v["elapsed"] == 392
    assert v["trace"][0]["form"]["result"] == "accepted"
    assert not any(e["kind"] == "read" for e in v["feed"])


async def test_correction_at_one_site_never_changes_messages_or_other_sites(local):
    client, calls = local
    v = await begin(client)
    v = await submit(client, v, '"Anh Huy ơi, ở quán anh cứ gọi em là Vy nha."')
    assert address(v)["address_term"] == "Vy"
    assert address(v)["rules"][0]["site"] == "rice_shop"
    v = await submit(client, v, ASK, channel="message", target=HUY)
    assert calls[-1]["address"]["address_term"] == "em"
    v = await submit(client, v, "*Tôi về Dãy trọ.*")
    v = await submit(client, v, "*Tôi chờ 240 phút.*")
    assert card(v)["place"] == card(v, VY)["place"]
    assert address(v)["address_term"] == "em"


async def test_self_term_is_independent_and_cannot_rename_someone_else(local):
    client, calls = local
    v = await submit(
        client, await begin(client), '"Anh Huy ơi, từ giờ anh xưng tui nha."'
    )
    assert address(v)["self_term"] == "tui" and address(v)["address_term"] == "em"
    v = await submit(client, v, '"Anh Huy ơi, gọi em là Mai nha."')
    assert v["trace"][0]["form"]["result"] == "clarify"
    assert address(v)["address_term"] == "em"
    assert calls[-1]["move"] == "clarify"
    v = await submit(client, v, '"Anh Huy ơi, giờ anh xưng gì?"')
    assert "tui" in v["feed"][-1]["text"]


async def test_open_correction_must_resolve_listener_before_speech(local):
    client, calls = local
    v = await submit(client, await begin(client), '"Từ giờ gọi em là Út nha."')
    assert v["reason"] == "listener_needed" and not calls and v["revision"] == 0
    assert HUY in v["listener_choices"] and MAI in v["listener_choices"]
    v = await submit(
        client,
        v,
        '"Từ giờ gọi em là Út nha."',
        target=HUY,
        continue_from=v["command_id"],
    )
    assert address(v)["address_term"] == "Út" and not address(v, MAI)["rules"]


async def test_private_phone_uses_the_form_only_out_of_earshot(local):
    client, calls = local
    v = await submit(
        client, await begin(client), REQUEST, channel="whisper", target=HUY
    )
    v = await submit(client, v, "*Tôi gọi điện cho anh Huy.* " + ASK)
    assert calls[-1]["address"]["address_term"] == "em"
    assert "Út" not in v["feed"][-1]["text"]
    v = await submit(client, v, "*Tôi bật loa ngoài.* " + ASK)
    assert calls[-1]["address"]["address_term"] == "em"
    assert "Út" not in str(await heard_by(client, v, MAI))


def test_no_leak_to_automatic_contacts_or_other_saves():
    spec = setup()
    world = fresh(spec)
    item = addressing.notice(world, HUY, REQUEST[1:-1], "whisper")
    addressing.remember(world, HUY, item)
    restored = World(spec, world.snapshot())
    assert restored.terms(HUY, VY, True)["address_term"] == "Út"
    assert restored.terms(HUY, MAI, True)["address_term"] != "Út"
    assert fresh(spec).terms(HUY, VY, True)["address_term"] == "em"


async def test_text_only_name_does_not_escape_to_whisper_or_regular_reply(local):
    client, calls = local
    v = await submit(
        client,
        await begin(client),
        '"Anh Huy ơi, khi nhắn tin, cứ gọi em là Út nha."',
        target=HUY,
        channel="message",
    )
    assert address(v)["rules"][0]["scope"] == "message"
    v = await submit(client, v, ASK, channel="message", target=HUY)
    assert "Út" in v["feed"][-1]["text"]
    v = await submit(client, v, ASK, channel="whisper", target=HUY)
    assert "Út" not in v["feed"][-1]["text"]
    v = await submit(client, v, '"Anh ăn cơm chưa?"', channel="whisper", target=HUY)
    assert "Út" not in str((calls.decisions[-1], calls[-1]))
    calls.discussion_lines = ["Út ơi, ăn cơm chưa?", "Ăn rồi."]
    v = await submit(client, v, '"Anh Huy ơi, anh ăn cơm chưa?"')
    assert v["feed"][-1]["text"] == "Ăn rồi."
    assert [c["result"] for c in v["trace"][0]["calls"]][-2:] == ["rejected", "line"]
    assert "Út" not in str(await heard_by(client, v, MAI))


async def test_reply_cannot_revert_to_the_old_vocative(local):
    client, calls = local
    v = await submit(client, await begin(client), REQUEST)
    calls.discussion_lines = ["Em ơi, chưa đâu.", "Út ơi, chưa đâu."]
    v = await submit(client, v, '"Anh Huy ơi, anh ăn cơm chưa?"')
    assert v["feed"][-1]["text"] == "Út ơi, chưa đâu."
    assert calls[-1]["address"]["address_term"] == "Út"


async def test_stop_default_uses_name_without_changing_bond(local):
    client, _ = local
    v = await submit(
        client, await begin(client), '"Anh Huy ơi, đừng gọi em là em nữa nha."'
    )
    assert address(v)["address_term"] == "Vy"
    assert card(v)["relationship"]["kind"] == "colleague"
    v = await submit(client, v, ASK)
    assert "Vy" in v["feed"][-1]["text"]


def test_later_withdrawal_supersedes_an_earlier_unanswered_message():
    world = fresh(setup())
    world.due[HUY] = {
        "text": REQUEST[1:-1],
        "form": addressing.notice(world, HUY, REQUEST[1:-1], "message"),
    }
    addressing.notice(world, HUY, STOP[1:-1], "room")
    assert world.due[HUY]["form"]["kind"] == "unclear"
    assert world.terms(HUY, VY, True)["address_term"] == "em"
