"""Cash is simulated only between two present residents after an explicit choice."""

from uuid import uuid4

import pytest

from server.life.package import Address, PriorMessage
from server.play.cognition import request_for
from server.play.money import amount, display
from server.scene.seed import HUY, MAI, VY
from tests.test_play import begin, heard_by, interior, path, setup, submit

pytest_plugins = ["tests.test_play"]

CLAIM = '"Chị Mai ơi, hôm qua chị hứa cho em mượn năm triệu mà. Chị quên rồi hả?"'
REQUEST = '"Chị Mai ơi, giờ chị cho em mượn 50 nghìn được không?"'
RECEIVE = "*Tôi nhận khoản vay 50.000 đồng từ chị Mai.*"
BALANCE = '"Chị Mai ơi, em còn nợ chị bao nhiêu?"'
PAY_ALL = "*Tôi trả hết nợ cho chị Mai.*"
DECLINE = "*Tôi từ chối khoản vay từ chị Mai.*"
PRIVATE = {"target": MAI, "channel": "whisper"}
AGREE = {"move": "agree_loan", "memory": 0, "reaction": "neutral"}


def wallets(v):
    residents = {p["id"]: p["cash"] for p in v["residents"]}
    return residents[VY], residents[MAI]


def test_currency_is_unambiguous_and_bounded():
    for text in ("50 ngàn", "năm mươi nghìn", "50.000 đồng", "50k", "50000đ", "50000"):
        assert amount(text) == 50000
    assert amount("hai mươi lăm ngàn") == 25000
    assert amount("5.000.000") == amount("năm triệu") == 5000000
    assert amount("một triệu rưỡi") == 1500000
    assert amount("hai triệu năm mươi ngàn") == 2050000
    for n in (1, 500, 10000, 1000001, 1050000, 1500000, 99001000, 100000000):
        assert amount(display(n)) == n
    for text in (
        "năm",
        "0",
        "-5 triệu",
        "2,5 triệu",
        "2.5 triệu",
        "1.000 triệu",
        "50.00",
        "100000001",
        "hai triệu hay năm triệu",
        "một triệu hai triệu rưỡi",
        "100 triệu rưỡi",
        "1 triệu 1000 ngàn",
    ):
        assert amount(text) is None


@pytest.mark.parametrize(
    ("terms", "author", "n", "evidence"),
    [
        (None, MAI, 5000000, "unverified"),
        ("consider", MAI, 5000000, "consider"),
        ("promise", MAI, 5000000, "promise"),
        ("promise", VY, 5000000, "unverified"),
        ("promise", MAI, 2000000, "unverified"),
    ],
)
async def test_claim_requires_matching_direction_date_and_amount(
    local, terms, author, n, evidence
):
    client, calls = local
    spec = setup()
    if terms:
        spec.package.prior_message = PriorMessage(
            author=author,
            recipient=VY if author == MAI else MAI,
            amount=n,
            minute=761,
            terms=terms,
        )
    v = await begin(client, spec)
    v = await submit(client, v, CLAIM, **PRIVATE)
    assert calls.decisions[-1]["loan"] == {
        "kind": "claim",
        "amount": 5000000,
        "evidence": evidence,
    }
    assert v["trace"][0]["loan"]["transfer"] == 0
    assert v["trace"][0]["loan"]["source"] == VY
    assert not v["loans"] and wallets(v) == (85000, 85000)
    assert ("có hứa" in v["feed"][-1]["text"]) == (evidence == "promise")
    assert not any("triệu" in e["text"] for e in await heard_by(client, v, HUY))
    v = await submit(client, v, RECEIVE + '"Câu chưa được nói."')
    assert v["reason"] == "no_loan" and len(v["remaining"]) == 2 and v["revision"] == 1


async def test_message_time_and_draft_separate_from_read(local):
    client, calls = local
    spec = setup(minute=1400)
    spec.package.prior_message = PriorMessage(
        author=MAI, recipient=VY, amount=5000000, minute=480, terms="promise"
    )
    v = await begin(client, spec)
    v = await submit(client, v, "*Tôi soạn nháp cho chị Mai.*" + CLAIM)
    assert not calls and v["draft"]
    v = await submit(client, v, "*Tôi gửi bản nháp.*")
    assert not calls and not v["loans"]
    v = await submit(client, v, "*Tôi chờ 430 phút.*")
    assert v["trace"][0]["loan"]["at"] == 1400
    assert calls.decisions[-1]["loan"]["evidence"] == "promise"
    assert all("hôm qua" not in line for line in calls[-1]["alternatives"])
    v = await submit(client, v, CLAIM, channel="message", target=MAI)
    assert calls.decisions[-1]["loan"]["evidence"] == "unverified"


async def test_loan_uses_each_direction_of_address_independently(local):
    client, calls = local
    spec = setup()
    pair = next(b for b in spec.package.bonds if b.actor == VY and b.target == MAI)
    pair.own = "mình"
    v = await begin(client, spec)
    calls.planned.append(AGREE)
    v = await submit(client, v, REQUEST.replace("cho em", "cho mình"), **PRIVATE)
    assert calls.decisions[-1]["loan"]["kind"] == "request"
    assert calls[-1]["address"] == {"self_term": "chị", "address_term": "em"}
    assert v["loans"][0]["borrower"] == VY


async def test_remote_loan_uses_message_forms_even_when_nearby(local):
    client, calls = local
    spec = setup()
    for b in spec.package.bonds:
        if b.actor == VY and b.target == MAI:
            b.forms["message"] = Address(own="em", other="chị hai")
        if b.actor == MAI and b.target == VY:
            b.forms["message"] = Address(own="chị", other="út")
    v = await begin(client, spec)
    calls.planned.append(AGREE)
    v = await submit(
        client,
        v,
        '"Giờ chị hai cho em mượn 50 ngàn được không?"',
        target=MAI,
        channel="message",
    )
    assert v["loans"][0]["principal"] == 50000
    assert "cho út mượn" in v["feed"][-1]["text"]
    v = await submit(client, v, RECEIVE)
    v = await submit(client, v, BALANCE, **PRIVATE)
    assert "Em còn nợ chị 50 ngàn." == v["feed"][-1]["text"]


async def test_offer_funding_partial_repayment_and_duplicate_commands(local):
    client, calls = local
    v = await begin(client)
    calls.planned.append(AGREE)
    v = await submit(client, v, REQUEST + " " + RECEIVE, **PRIVATE)
    assert (
        v["reason"] == "loan_pending"
        and v["revision"] == 1
        and len(v["remaining"]) == 1
    )
    assert wallets(v) == (85000, 85000) and v["loans"][0]["outstanding"] == 0
    assert v["loans"][0]["status"] == "offered" and v["loans"][0]["lender"] == MAI
    option = calls.decisions[-1]
    assert option["loan"]["option"] == "lend"
    assert "agree_loan" in request_for("fixture", option).questions["move"].criteria
    assert "cash" not in str(option) and "85000" not in str(calls[-1])
    v = await submit(client, v, RECEIVE.replace("50.000", "60.000"))
    assert v["reason"] == "amount_mismatch"
    v = await submit(client, v, '"Em nhận rồi nha."')
    assert wallets(v) == (85000, 85000)
    v = await submit(client, v, "*Tôi cầm ly nước.*")
    assert v["reason"] == "no_water"
    v = await submit(client, v, RECEIVE)
    assert wallets(v) == (135000, 35000) and v["loans"][0]["outstanding"] == 50000
    old = await client.post(
        path(v) + "/commands",
        json={"id": str(uuid4()), "expected_revision": 1, "text": RECEIVE},
    )
    assert old.status_code == 409
    v = await submit(client, v, RECEIVE)
    assert v["reason"] == "no_offer" and wallets(v) == (135000, 35000)
    v = await submit(client, v, "*Tôi trả chị Mai 20 nghìn.* " + BALANCE, **PRIVATE)
    assert wallets(v) == (115000, 55000) and v["loans"][0]["outstanding"] == 30000
    assert v["trace"][0]["loan"]["before"] == 50000
    assert "30 ngàn" in v["feed"][-1]["text"]
    v = await submit(client, v, '"Em đã trả chị 30 ngàn rồi." ', **PRIVATE)
    assert wallets(v) == (115000, 55000) and v["loans"][0]["outstanding"] == 30000
    v = await submit(client, v, "*Tôi trả chị Mai 31k.*")
    assert v["reason"] == "overpayment" and wallets(v) == (115000, 55000)
    v = await submit(client, v, PAY_ALL)
    assert v["loans"][0]["status"] == "repaid" and wallets(v) == (85000, 85000)
    v = await submit(client, v, PAY_ALL)
    assert v["reason"] == "no_loan"
    events = await heard_by(client, v, HUY)
    seen = [e for e in events if e["kind"] == "cash_seen"]
    assert len(seen) == 3 and all(
        "ngàn" not in e["text"] and "nợ" not in e["text"] for e in seen
    )
    assert all(e["kind"] not in {"funded", "repaid"} for e in events)


async def test_witness_remembers_only_direction_and_visible_exchange(local):
    client, calls = local
    ask = '"Anh Huy ơi, nãy anh thấy chị Mai đưa em bao nhiêu tiền không?"'
    receipts = []
    for n in ("20000", "50000"):
        calls.planned.append(AGREE)
        v = await begin(client)
        v = await submit(client, v, REQUEST.replace("50 nghìn", n), **PRIVATE)
        v = await submit(client, v, RECEIVE.replace("50.000", n))
        v = await submit(client, v, ask, target=HUY, channel="whisper")
        assert v["trace"][0]["loan"]["kind"] == "cash_seen"
        assert v["trace"][0]["considered"][0]["recalled"]["channel"] == "sighting"
        assert "chỉ thấy đưa tiền" in v["feed"][-1]["text"]
        receipts.append((calls.decisions[-1], calls[-1]))
        reverse = ask.replace("chị Mai đưa em", "em đưa chị Mai")
        v = await submit(client, v, reverse, target=HUY, channel="whisper")
        assert v["trace"][0]["loan"]["kind"] == "cash_unknown"
        v = await submit(client, v, ask, target=HUY, channel="room")
        assert v["trace"][0]["loan"]["kind"] == "cash_unknown"
        v = await submit(client, v, "*Tôi chờ 16 phút.*")
        v = await submit(client, v, ask, target=HUY, channel="whisper")
        assert v["trace"][0]["loan"]["kind"] == "cash_unknown"
    assert receipts[0] == receipts[1]
    spec = interior()
    spec.package.places[0].zones[1].stations = []
    spec.package.places[0].zones[0].stations = [MAI]
    calls.planned.append(AGREE)
    v = await begin(client, spec)
    v = await submit(client, v, REQUEST, **PRIVATE)
    v = await submit(client, v, RECEIVE)
    assert v["loans"][0]["status"] == "active"
    v = await submit(client, v, ask, target=HUY, channel="message")
    assert v["trace"][0]["loan"]["kind"] == "cash_unknown"
    assert not calls.decisions[-1]["episodes"]


async def test_cannot_invent_terms_on_invalid_or_missing_line(local):
    client, calls = local
    for lines in ([None], ["Đưa em 5 triệu.", "Cho mượn năm triệu luôn."], ["SILENCE"]):
        v = await begin(client)
        calls.planned.append(AGREE)
        calls.loan_lines.extend(lines)
        v = await submit(client, v, REQUEST, **PRIVATE)
        assert v["trace"][0]["decision"] == (
            "silence" if lines == ["SILENCE"] else "failure"
        )
        assert not v["loans"] and wallets(v) == (85000, 85000)
        assert not any(e["source"] == MAI and e["kind"] == "whisper" for e in v["feed"])
    for move in ("decline", "quiet", "reply", "clarify"):
        calls.planned.append({**AGREE, "move": move})
        v = await submit(client, v, REQUEST.replace("50 nghìn", "10 nghìn"), **PRIVATE)
        assert v["status"] == "done" and not v["loans"] and wallets(v) == (85000, 85000)
    for q in (
        CLAIM,
        '"Chị Mai ơi, chị không cho em mượn 50 nghìn."',
        '"Chị Mai ơi, chị cho em mượn 5 triệu được không?"',
    ):
        calls.planned.extend([AGREE, AGREE])
        v = await submit(client, v, q, **PRIVATE)
        assert v["reason"] == "decision_invalid" and not v["loans"]
        assert (
            "agree_loan"
            not in request_for("fixture", calls.decisions[-1])
            .questions["move"]
            .criteria
        )


async def test_offers_require_current_reach_funds_and_availability(local):
    client, calls = local
    spec = interior()
    v = await begin(client, spec)
    calls.planned.append(AGREE)
    v = await submit(client, v, REQUEST, channel="message", target=MAI)
    assert v["loans"][0]["channel"] == "message"
    v = await submit(client, v, RECEIVE)
    assert v["reason"] == "out_of_range"
    v = await submit(client, v, "*Tôi nghỉ 24 giờ.*")
    assert v["loans"][0]["status"] == "expired" and not v["loans"][0]["outstanding"]
    spec = setup()
    spec.water = {"rice_shop": 1}
    calls.planned.append(AGREE)
    v = await begin(client, spec)
    v = await submit(client, v, REQUEST, **PRIVATE)
    v = await submit(client, v, "*Tôi cầm ly nước.*" + RECEIVE)
    assert v["reason"] == "hands" and wallets(v) == (85000, 85000)
    v = await submit(client, v, "*Tôi đặt ly xuống.*" + DECLINE)
    assert v["loans"][0]["status"] == "declined"
    v = await submit(client, v, RECEIVE)
    assert v["reason"] == "no_offer"
    spec = setup(minute=757)
    spec.package.places[0].meals = 8
    v = await begin(client, spec)
    calls.planned.append(AGREE)
    v = await submit(client, v, REQUEST, **PRIVATE)
    v = await submit(client, v, "*Tôi nghỉ 3 phút.*" + RECEIVE)
    assert v["reason"] == "busy"
    v = await submit(client, v, "*Tôi nghỉ 16 phút.*" + RECEIVE)
    assert v["reason"] == "changed_conditions" and v["loans"][0]["outstanding"] == 0


async def test_bidirectional_loan_requires_the_borrowers_own_choice(local):
    client, calls = local
    spec = setup()
    spec.package.people[0].cash = 0
    v = await begin(client, spec)
    calls.planned.append(AGREE)
    v = await submit(
        client, v, '"Chị Mai ơi, em cho chị mượn hai mươi lăm ngàn nha?"', **PRIVATE
    )
    assert calls.decisions[-1]["loan"]["option"] == "borrow"
    assert v["loans"][0]["lender"] == VY
    v = await submit(client, v, "*Tôi đưa chị Mai 25k tiền vay.*")
    assert wallets(v) == (60000, 25000)
    v = await submit(client, v, "*Tôi nhận 25k tiền trả nợ từ chị Mai.*")
    assert v["reason"] == "no_tender" and wallets(v) == (60000, 25000)
    calls.planned.append(AGREE)
    v = await submit(
        client, v, '"Chị Mai ơi, chị trả em 25 ngàn được không?"', **PRIVATE
    )
    assert calls.decisions[-1]["loan"]["option"] == "return_cash"
    v = await submit(client, v, "*Tôi nhận 25k tiền trả nợ từ chị Mai.*")
    assert v["loans"][0]["status"] == "repaid" and wallets(v) == (85000, 0)


async def test_resident_who_already_ate_does_not_borrow_for_the_same_meal(local):
    client, calls = local
    spec = setup()
    spec.package.people[0].cash = 0
    v = await begin(client, spec)
    calls.planned.append(AGREE)
    v = await submit(client, v, '"Giờ em cho chị mượn 25 ngàn nha?"', **PRIVATE)
    assert v["loans"][0]["status"] == "offered"
    v = await submit(client, v, "*Tôi mời chị Mai ăn cơm.* *Tôi nghỉ 16 phút.*")
    assert wallets(v) == (60000, 0)
    v = await submit(client, v, "*Tôi đưa chị Mai 25k tiền vay.*")
    assert v["reason"] == "changed_conditions" and wallets(v) == (60000, 0)
    assert v["loans"][0]["outstanding"] == 0


async def test_counteroffer_cannot_be_interpreted_as_the_requested_amount(local):
    client, calls = local
    spec = setup()
    spec.package.people[0].cash = 2100000
    v = await begin(client, spec)
    calls.planned.append({**AGREE, "move": "counter_loan"})
    v = await submit(client, v, REQUEST.replace("50 nghìn", "hai triệu"), **PRIVATE)
    assert v["loans"][0]["principal"] == 1000000 and wallets(v) == (85000, 2100000)
    assert "1 triệu" in v["feed"][-1]["text"]
    assert v["trace"][0]["loan"]["amount"] == 2000000
    assert v["trace"][0]["loan"]["agreed_amount"] == 1000000
    choices = request_for("fixture", calls.decisions[-1]).questions["move"].criteria
    assert set(choices) == {"agree_loan", "counter_loan", "quiet", "decline", "clarify"}
    v = await submit(client, v, RECEIVE.replace("50.000", "2 triệu"))
    assert v["reason"] == "amount_mismatch" and wallets(v) == (85000, 2100000)
    v = await submit(client, v, RECEIVE.replace("50.000", "1 triệu"))
    assert wallets(v) == (1085000, 1100000)
    v = await submit(client, v, REQUEST, **PRIVATE)
    assert calls.decisions[-1]["loan"] == {"kind": "request", "amount": 50000}
    assert v["loans"][0]["principal"] == 1000000


async def test_public_and_speakerphone_responses_hide_private_evidence(local):
    client, calls = local
    packets = []
    for terms in ("consider", "promise"):
        spec = interior()
        spec.package.prior_message = PriorMessage(
            author=MAI, recipient=VY, amount=5000000, minute=480, terms=terms
        )
        v = await begin(client, spec)
        v = await submit(client, v, "*Tôi gọi cho chị Mai.*" + CLAIM)
        assert calls.decisions[-1]["loan"]["evidence"] == terms
        v = await submit(client, v, "*Tôi bật loa ngoài.*" + CLAIM)
        assert calls.decisions[-1]["loan"]["kind"] == "public"
        assert "evidence" not in calls.decisions[-1]["loan"]
        packets.append((calls.decisions[-1], calls[-1]))
        v = await submit(client, v, REQUEST, channel="call", target=MAI)
        assert "option" not in calls.decisions[-1]["loan"] and not v["loans"]
    assert packets[0] == packets[1]


async def test_spending_cash_before_repayment_preserves_unpaid_balance(local):
    client, calls = local
    spec = setup()
    spec.package.people[1].cash = 0
    v = await begin(client, spec)
    calls.planned.append(AGREE)
    v = await submit(client, v, REQUEST, **PRIVATE)
    v = await submit(client, v, RECEIVE + "*Tôi ăn cơm.*" + PAY_ALL)
    assert v["reason"] == "no_funds" and wallets(v) == (25000, 35000)
    assert v["loans"][0]["outstanding"] == 50000
    v = await submit(client, v, "*Tôi trả chị Mai 25.*")
    assert v["reason"] == "unclear_cash" and wallets(v) == (25000, 35000)
    v = await submit(client, v, "*Tôi trả chị Mai 25 nghìn.*")
    assert v["loans"][0]["outstanding"] == 25000 and wallets(v) == (0, 60000)
