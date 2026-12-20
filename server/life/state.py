"""A world journal contains accepted effects. A resident only sees personal receipts."""

import hashlib
import json

from .access import gate_news
from .package import Package

ENGINE = "life_v3"
SUPPORTED = {"life_v1", "life_v2", ENGINE, "life_v4"}


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def initial(package: Package, engine: str = ENGINE):
    state = {
        "day": 0,
        "people": {},
        "meals": {},
        "exchange": "none",
        "slot": None,
        "report": None,
        "board": None,
    }
    for profile in package.effective_people().values():
        entry = {
            "place": profile.home,
            "destination": None,
            "activity": "sleep",
            "outfit": profile.outfit,
            "energy": 52,
            "hunger": 15,
            "cash": profile.cash,
            "progress": 0,
            "ties": {},
            "memory": [],
            "belief": None,
            "commitment": None,
            "observations": 0,
            "worked": 0,
            "message": None,
        }
        if engine == "life_v4":
            entry["stress"] = 20
            entry["social"] = 55
        state["people"][profile.id] = entry
    for bond in package.bonds:
        state["people"][bond.actor]["ties"][bond.target] = {
            "kind": bond.kind,
            "own": bond.own,
            "other": bond.other,
            "trust": 60,
            "closeness": 70 if bond.kind == "family" else 40,
            "friction": 0,
            "attraction": None,
            "source": None,
        }
    if m := package.prior_message:
        state["prior_message"] = m.model_dump()
        for actor in (m.author, m.recipient):
            person = state["people"][actor]
            receipt = {
                "number": 1,
                "day": 0,
                "minute": m.minute,
                "kind": m.terms,
                "source": m.author,
                "target": m.recipient,
                "amount": m.amount,
                "channel": "sent" if actor == m.author else "read",
            }
            person["observations"] = 1
            person["memory"] = [receipt]
            if m.terms == "promise":
                person["loan_terms"] = receipt
    return state


def reduce_event(state, event):
    """Same reducer for live execution, viewing an instant and offline recovery."""
    state.update(event["world"])
    for key, fields in event["changes"].items():
        state["people"][key].update(fields)
    for observer, receipt in event["seen"].items():
        person = state["people"][observer]
        if receipt["number"] != person["observations"] + 1:
            raise ValueError("observation_order")
        person["observations"] += 1
        # Episodic recall is bounded. Outstanding terms and beliefs retain their sources.
        memory = person["memory"] + [receipt]
        person["memory"] = [r for r in memory if event["day"] - r["day"] < 5][-14:]


def replay(snapshot, events, until=1440):
    from copy import deepcopy

    state = deepcopy(snapshot)
    last = -1
    for seq, event in enumerate(events, 1):
        if (
            event["day"] != snapshot["day"] + 1
            or event["seq"] != seq
            or event["minute"] < last
        ):
            raise ValueError("journal_order")
        if event["minute"] > until:
            break
        last = event["minute"]
        reduce_event(state, event)
    return state


def packet(package, state, actor, minute):
    """No branch IDs, world sequence numbers, hidden causes or future work."""
    profile = package.effective_people()[actor]
    person = state["people"][actor]
    news = gate_news(person, state["day"])
    return {
        **({"gate_news": news} if news else {}),
        "day": state["day"],
        "minute": minute,
        "actor": actor,
        "goal": profile.goal,
        "job": profile.job,
        "home": profile.home,
        "work": profile.work,
        "body": {
            k: person[k]
            for k in (
                "place",
                "destination",
                "activity",
                "outfit",
                "energy",
                "hunger",
                "cash",
                "progress",
            )
        },
        "belief": person["belief"],
        "commitment": person["commitment"],
        "loan_terms": person.get("loan_terms"),
        "memory": person["memory"],
        "ties": person["ties"],
    }


def assess_report(state):
    # Pure audit projection. Never infer payment, agreement to borrow, default or deception.
    report = state["report"]
    if report is None:
        return None
    prior = state.get("prior_message")
    match = prior and (prior["author"], prior["recipient"], prior["amount"]) == (
        report["target"],
        report["source"],
        report["amount"],
    )
    supported = match and prior["terms"] == "promise"
    return {
        **report,
        "status": "supported" if supported else "unresolved",
        "effect": "promise_only" if supported else "withheld",
        "reason": prior["terms"] if match else "report_only",
        "transfer": 0,
    }


def describe(person):
    activity = person["activity"]
    posture, gaze, hands = {
        "sleep": ("Nằm", "Nhắm mắt", "Để tay bên người"),
        "walk": ("Đang đi bộ", "Nhìn đường", "Để trống"),
        "water_break": ("Đứng", "Chỗ uống nước", "Để trống"),
        "waiting": ("Đứng", "Nhìn cửa", "Để trống"),
        "work": ("Đứng", "Chỗ làm", "Đang làm việc"),
        "meal": ("Ngồi", "Phần ăn", "Cầm đũa"),
        "study": ("Ngồi", "Trang sách", "Cầm bút"),
        "craft": ("Ngồi", "Việc đang làm", "Đang làm việc"),
        "savings": ("Ngồi", "Sổ chi tiêu", "Cầm bút"),
        "rest": ("Ngồi", "Chưa rõ", "Để trống"),
        "appointment": ("Ngồi", "Chưa rõ", "Chưa rõ"),
    }[activity]
    return {
        "posture": posture,
        "gaze": gaze,
        "hands": hands,
        "expression": "Chưa rõ",
        "condition": "Mệt"
        if person["energy"] < 30
        else "Đói"
        if person["hunger"] >= 65
        else "Bình thường",
    }
