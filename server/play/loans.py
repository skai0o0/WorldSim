"""Private offers, participant-controlled handoffs and the resulting cash balances."""

import re

from ..scene.planner import normalize
from ..store import run
from . import money, space
from .contracts import Loan
from .plan import lookup

DAY = 1440
AGREEMENT = "Agree to the exact present loan or repayment proposal. No money moves yet."
COUNTER = "Offer only the smaller counter_amount as a new loan. No money moves yet."


def options(loan):
    choices = {}
    if loan.get("option"):
        choices["agree_loan"] = AGREEMENT
    if loan.get("counter_amount"):
        choices["counter_loan"] = COUNTER
    if choices:
        if len(choices) < 2:
            choices["reply"] = "Postpone the decision without agreeing."
        choices["clarify"] = "Ask a necessary question before deciding."
        choices["decline"] = "Refuse this proposal."
        choices["quiet"] = "Remain silent."
    return choices


def book(world):
    return world.state.get("loans", {})


def expire(world):
    now = world.state["at"]
    for entry in book(world).values():
        if entry["expires_at"] is not None and now >= entry["expires_at"]:
            entry.update(
                status="expired", updated_at=entry["expires_at"], expires_at=None
            )
        if entry["tender_until"] is not None and now >= entry["tender_until"]:
            entry.update(tender=0, tender_until=None)


def willing(world, other):
    r = world.residents[other]
    tie = r["ties"].get(world.actor)
    return bool(
        tie
        and tie["trust"] > tie["friction"]
        and world.disposition(other, world.actor)[0] not in ("guarded", "upset")
        and r["energy"] >= 10
        and r["hunger"] < 85
        and r["activity"] in ("work", "rest")
    )


def needs_cash(world, other):
    resident = world.residents[other]
    return resident["cash"] < world.package.meal_price and resident["hunger"] >= 30


def proposal(world, other, kind, n):
    """Bound the options by the deciding resident's own resources and obligations."""
    r = world.residents[other]
    entry = book(world).get(other)
    if not willing(world, other):
        return None
    if kind == "collect":
        if (
            entry
            and entry["status"] == "active"
            and entry["borrower"] == other
            and not entry["tender"]
            and n <= entry["outstanding"]
            and r["cash"] >= n
        ):
            return "return_cash"
        return None
    if entry and entry["status"] in ("offered", "active"):
        return None
    if kind == "request" and r["cash"] >= n + world.package.meal_price:
        return "lend"
    if kind == "offer" and needs_cash(world, other):
        return "borrow"
    return None


def prior(world, choice, n):
    record = world.package.prior_message
    # Yesterday refers to the utterance, even if attention was delayed overnight.
    if (
        record
        and choice.get("said_at", world.state["at"]) < DAY
        and record.author == choice["speaker"]
        and record.recipient == world.actor
        and record.amount == n
    ):
        return record.terms
    return "unverified"


def cash_sighting(conn, sid, world, choice, text, remote):
    """Answer a recent witness question from the observer's own receipts only."""
    witness = choice["speaker"]
    terms = world.terms(world.actor, witness, remote)
    own = re.escape(normalize(terms["self_term"]))
    peer = re.escape(normalize(terms["address_term"]))
    question = re.fullmatch(
        rf"(?:(?:hồi |lúc |khi )?nãy )?(?:{peer} )?(?:có )?(?:nhìn )?thấy "
        rf"(?P<source>[\w ]{{1,60}}?) (?:vừa |mới )?đưa (?:tiền )?(?:cho )?"
        rf"(?P<target>[\w ]{{1,60}}?)"
        rf"(?: (?:bao nhiêu|nhiêu|mấy) (?:tiền|đồng|triệu|ngàn))?"
        rf"(?: không| hông| vậy| hả| chưa| không vậy| vậy anh| vậy chị)?",
        text,
    )
    if not question:
        return None
    unknown = {"kind": "cash_unknown"}
    if (
        not choice["addressed"]
        or choice.get("public")
        or set(choice["audience"]) != {witness, world.actor}
    ):
        return unknown
    source, target = (
        world.actor
        if re.fullmatch(own, part)
        else lookup(world.people.values(), part, person=True)
        for part in question.groups()
    )
    if (
        not source
        or not target
        or source == target
        or world.actor not in (source, target)
    ):
        return unknown
    tie = world.residents[witness]["ties"].get(world.actor)
    if not tie or tie["trust"] <= tie["friction"] or witness in (source, target):
        return unknown
    at = choice.get("said_at", world.state["at"])
    seen = run(
        conn,
        """SELECT CAST(event->>'at' AS INTEGER) FROM play_memories
           WHERE session_id=:sid AND viewer=:witness AND event->>'kind'='cash_seen'
           AND event->>'source'=:source AND event->>'target'=:target
           AND CAST(event->>'at' AS INTEGER) BETWEEN :since AND :at
           ORDER BY revision DESC,ordinal DESC LIMIT 1""",
        sid=sid,
        witness=witness,
        source=source,
        target=target,
        since=at - 15,
        at=at,
    ).scalar()
    return {"kind": "cash_seen", "seen_at": seen} if seen is not None else unknown


def topic(conn, sid, world, choice):
    """A matching speech act can open a choice. Nobody can name a balance into being."""
    if choice["initiative"] or choice["listener"] != world.actor:
        return None
    other = choice["speaker"]
    text = money.text_without_vocative(choice["text"], world.people[other])
    remote = choice["channel"] in ("message", "call")
    if (
        "thấy " in text
        and "đưa " in text
        and re.search(r"\b(?:tiền|đồng|triệu|ngàn)\b", text)
        and (sighting := cash_sighting(conn, sid, world, choice, text, remote))
    ):
        return sighting
    if not re.search(r"\b(?:vay|mượn|nợ|trả)\b", text):
        return None
    if not re.search(
        r"\b(?:tiền|đồng|triệu|ngàn|nghìn|nợ)\b|[0-9] *(?:k|đ)\b|[0-9]{4,}|[0-9]\.[0-9]{3}",
        text,
    ):
        return None
    # Interpret the participant's words in their direction. The reply uses its own forms.
    address = world.terms(world.actor, other, remote)
    own, peer = (
        re.escape(normalize(address[k])) for k in ("address_term", "self_term")
    )
    text = re.sub(rf"^{own} ơi[, ]+", "", text)
    text = re.sub(r"^(?:dạ|ừ)[, ]+", "", text)
    private = (
        choice["addressed"]
        and not choice.get("public", False)
        and set(choice["audience"]) == {other, world.actor}
    )
    request = r"(?:(?:bây giờ|giờ|hôm nay|bữa nay)[, ]+)?"
    end = r"(?: trước)?(?: được (?:không|hông|hổng)| nha| nhé| đi| với| được chứ| được không ạ)?"
    patterns = (
        (
            "claim",
            rf"hôm qua {own}(?: {re.escape(normalize(world.people[other].name))})? (?:đã )?hứa cho {peer} (?:mượn|vay) (.+?)(?: mà)?(?:[., ]+{own} quên rồi (?:hả|sao))?",
        ),
        (
            "request",
            rf"{request}(?:{own} )?(?:có thể )?cho {peer} (?:mượn|vay) (.+?){end}",
        ),
        ("request", rf"{request}{peer} (?:xin )?(?:mượn|vay) {own} (.+?){end}"),
        ("offer", rf"{request}{peer} cho {own} (?:mượn|vay) (.+?){end}"),
        (
            "collect",
            rf"{request}{own} (?:có thể )?trả (?:nợ )?(?:cho )?{peer} (.+?){end}",
        ),
    )
    for kind, pattern in patterns:
        match = re.fullmatch(pattern, text)
        if not match or not (n := money.amount(match[1])):
            continue
        if not private:
            return {"kind": "public", "reported": kind == "claim"}
        data = {"kind": kind, "amount": n}
        if kind == "claim":
            data["evidence"] = prior(world, choice, n)
            if (
                choice.get("said_at", world.state["at"]) // DAY
                != world.state["at"] // DAY
            ):
                data["delayed"] = True
        elif option := proposal(world, other, kind, n):
            data["option"] = option
        if kind == "request":
            spare = world.residents[other]["cash"] - world.package.meal_price
            # Leave room for other needs. Do not offer an exact wallet balance.
            if spare > 0 and n * 2 > spare:
                smaller = min(n, spare) // 20_000 * 10_000
                if smaller and proposal(world, other, kind, smaller) == "lend":
                    data["counter_amount"] = smaller
        return data
    if not private:
        return {"kind": "public"}
    for first, second, borrower in ((peer, own, world.actor), (own, peer, other)):
        if re.fullmatch(
            rf"(?:(?:giờ|vậy|hiện tại)[, ]+)?{first} (?:còn )?nợ {second} (?:bao nhiêu|nhiêu)(?: tiền)?(?: vậy| vậy ạ| rồi)?",
            text,
        ):
            entry = book(world).get(other)
            if (
                entry
                and entry["borrower"] == borrower
                and entry["status"] in ("active", "repaid")
            ):
                return {
                    "kind": "balance",
                    "amount": entry["outstanding"],
                    "own_debt": borrower == other,
                }
            return {"kind": "unknown_balance"}
    return {"kind": "unclear"}


def wording(packet, topic, move):
    own = packet["address"]["self_term"]
    first = own[0].upper() + own[1:]
    other = packet["address"]["address_term"]
    peer = other[0].upper() + other[1:]
    amount = money.display(topic.get("amount", 0))
    kind = topic["kind"]
    if move == "decline":
        lines = ["Thôi, chuyện đó để khi khác nha.", f"{first} không tiện đâu."]
    elif kind == "public":
        lines = ["Chuyện này để nói riêng nha.", "Lát nói riêng nghen."]
    elif kind == "cash_seen":
        lines = [
            f"{first} chỉ thấy đưa tiền thôi, bao nhiêu thì {own} không biết.",
            f"Có thấy đưa tiền, mà {own} đâu có thấy rõ bao nhiêu.",
        ]
    elif kind == "cash_unknown":
        lines = [f"{first} không rõ nữa.", f"Chuyện đó {own} không biết."]
    elif move == "counter_loan":
        smaller = money.display(topic["counter_amount"])
        lines = [
            f"{first} cho {other} mượn {smaller} trước nghen?",
            f"Giờ {own} cho {other} mượn {smaller} trước được không?",
        ]
    elif move == "agree_loan":
        lines = {
            "lend": [
                f"{first} cho {other} mượn {amount} được.",
                f"Ừ, {own} cho {other} mượn {amount} nha.",
            ],
            "borrow": [
                f"Vậy cho {own} mượn {amount} nha.",
                f"Ừ, {own} mượn {other} {amount} nha.",
            ],
            "return_cash": [
                f"Để {own} trả {other} {amount} nha.",
                f"Ừ, {own} trả {other} {amount} được.",
            ],
        }[topic["option"]]
    elif move == "clarify":
        lines = ["Ý là sao vậy?", f"{peer} nói rõ hơn chút được không?"]
    elif kind == "claim":
        if topic["evidence"] == "promise":
            when = "" if topic.get("delayed") else "hôm qua "
            lines = [
                f"Ừ, {when}{own} có hứa cho {other} mượn {amount}.",
                f"{first} có nhắn là sẽ cho {other} mượn {amount}.",
            ]
        elif topic["evidence"] == "consider":
            lines = [
                f"{first} nhắn là để {own} coi có xoay được không mà.",
                f"Trong tin nhắn, {own} mới nói để {own} tính thử thôi.",
            ]
        else:
            lines = [
                f"{peer} nhắc lại coi, lúc đó {own} nói sao?",
                f"{peer} cần tiền lúc nào?",
            ]
    elif kind == "balance":
        if not topic["amount"]:
            lines = ["Khoản đó trả hết rồi.", "Khoản đó xong rồi nha."]
        else:
            a, b = (first, other) if topic["own_debt"] else (peer, own)
            lines = [f"{a} còn nợ {b} {amount}.", f"Còn {amount} nữa."]
    elif kind in ("request", "offer", "collect"):
        lines = [f"Để {own} tính lại đã nha.", f"Giờ {own} chưa dám hứa đâu."]
    else:
        lines = [f"{peer} nói khoản nào vậy?", "Khoản nào vậy?"]
    return {
        **{
            k: packet[k]
            for k in ("resident", "listener", "voice", "address", "channel", "heard")
        },
        "task": "loan",
        "observations": [],
        "alternatives": lines,
    }


def agree(world, choice, topic, trace, move):
    """Called only after the complete NPC line passes the writer checks."""
    other = choice["speaker"]
    option, n = (
        ("lend", topic["counter_amount"])
        if move == "counter_loan"
        else (topic["option"], topic["amount"])
    )
    if proposal(world, other, topic["kind"], n) != option:
        return False
    now = world.state["at"]
    if option == "return_cash":
        book(world)[other].update(tender=n, tender_until=now + DAY, updated_at=now)
    else:
        record = Loan(
            lender=other if option == "lend" else world.actor,
            borrower=world.actor if option == "lend" else other,
            status="offered",
            principal=n,
            outstanding=0,
            offered_at=now,
            expires_at=now + DAY,
            updated_at=now,
            channel=choice["channel"],
        )
        world.state.setdefault("loans", {})[other] = record.model_dump()
    trace["loan"].update(agreement=option, agreed_amount=n, expires_at=now + DAY)
    return True


def handoff(world, step, trace, halt):
    other = step["target"]
    actor = world.actor
    kind = step["kind"]
    record = book(world).get(other)
    now = world.state["at"]
    if not record:
        raise halt("no_loan")
    if kind == "decline_loan":
        if record["status"] != "offered":
            raise halt("no_offer")
        record.update(status="declined", updated_at=now, expires_at=None)
        world.emit(
            "loan_closed",
            actor,
            "khép lại đề nghị vay tiền.",
            other,
            audience=[actor, other],
        )
        trace["loan"] = {"kind": "cancel", "transfer": 0}
        return
    if world.state["glass"] or space.held(world):
        raise halt("hands")
    if world.state.get("hand_request"):
        raise halt("release_first")
    if world.residents[other]["activity"] not in ("rest", "work"):
        raise halt("busy")
    funding = kind in ("receive_loan", "fund_loan")
    payer, recipient = record["lender"], record["borrower"]
    if not funding:
        payer, recipient = recipient, payer
    if (payer == actor) != (kind in ("fund_loan", "repay", "repay_all")):
        raise halt("wrong_party")
    n = record["outstanding"] if kind == "repay_all" else step["amount"]
    if funding:
        if record["status"] != "offered":
            raise halt("no_offer")
        if not willing(world, other):
            raise halt("changed_conditions")
        if recipient == other and not needs_cash(world, other):
            raise halt("changed_conditions")
        if n != record["principal"]:
            raise halt("amount_mismatch")
        if (
            payer == other
            and world.residents[payer]["cash"] < n + world.package.meal_price
        ):
            raise halt("changed_conditions")
    else:
        if record["status"] != "active":
            raise halt("no_loan")
        if n > record["outstanding"]:
            raise halt("overpayment")
        if payer == other and record["tender"] != n:
            raise halt("no_tender")
    a, b = world.residents[payer], world.residents[recipient]
    if a["cash"] < n:
        raise halt("no_funds" if payer == actor else "changed_conditions")
    before = record["outstanding"]
    a["cash"] -= n
    b["cash"] += n
    remaining = n if funding else before - n
    record.update(
        status="active" if remaining else "repaid",
        outstanding=remaining,
        updated_at=now,
        expires_at=None,
        tender=0,
        tender_until=None,
    )
    # The terms belong to the pair. Observers can see cash change hands.
    parties = sorted((actor, other))
    observers = sorted(set(world.present(world.me["place"])) - set(parties))
    action = "cho" if funding else "trả"
    target = world.people[recipient].name
    detail = (
        f"{action} {target} " + ("mượn " if funding else "") + money.display(n) + "."
    )
    world.emit(
        "funded" if funding else "repaid", payer, detail, recipient, audience=parties
    )
    if observers:
        world.emit(
            "cash_seen", payer, f"đưa tiền cho {target}.", recipient, audience=observers
        )
    trace["checks"] = [
        "owner",
        "revision",
        "presence",
        "hands",
        "agreement",
        "amount",
        "funds",
    ]
    trace["loan"] = {
        "kind": "funded" if funding else "repaid",
        "transfer": n,
        "from": payer,
        "to": recipient,
        "before": before,
        "outstanding": remaining,
        "observers": observers,
    }
