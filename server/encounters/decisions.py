"""Replay a participant's explicit decisions on the same queue as the other residents."""

from fastapi import HTTPException

from ..life.engine import Day
from ..life.package import Package
from ..life.state import digest
from ..scene.planner import normalize, tokens
from .dialogue import parse, room_frame
from .shifts import SHIFT_ACTIONS, SHIFT_OPTIONS, ShiftDecisions

LUNCH = 760
MEAL_EVENTS = {"buy", "no_meal", "offer", "shared", "decline", "withhold"}
OPTIONS = {
    **SHIFT_OPTIONS,
    "order": ("buy", "skip"),
    "offer": ("share", "keep"),
    "receive": ("accept", "decline"),
}
ACTIONS = {
    **SHIFT_ACTIONS,
    "buy": "Tôi mua một phần cơm.",
    "skip": "Tôi không mua cơm.",
    "share": "Tôi mời chia cơm.",
    "keep": "Tôi không chia cơm.",
    "accept": "Tôi nhận phần cơm.",
    "decline": "Tôi từ chối phần cơm.",
    "resume": "Tiếp tục phần còn lại.",
    "discard": "Bỏ phần còn lại.",
}


def ledger(state):
    # Branches created before phone decisions stored only the lunch prefix.
    return state.get("branch", state.get("meal", {}))


def choices(state):
    question = ledger(state).get("question")
    if question:
        return OPTIONS[question["kind"]]
    if state.get("remainder"):
        return ("resume", "discard")
    return ()


def bind_plan(state, text):
    allowed = choices(state)
    if not allowed:
        return parse(text)
    match list(tokens(text)):
        case [("action", raw)]:
            for option in allowed:
                if normalize(raw) == normalize(ACTIONS[option]):
                    if option == "resume":
                        return state["remainder"]
                    return [{"kind": "decision", "option": option}]
    raise HTTPException(409, "choice_required")


class Pending(Exception):
    def __init__(self, question):
        self.question = question


class BranchDay(ShiftDecisions, Day):
    """Take control only after the end of the selected minute."""

    def __init__(self, world, previous, origin, answers):
        super().__init__(
            Package.model_validate(world["package"]), previous, world["engine"]
        )
        self.actor = origin.actor
        self.start_minute = origin.minute
        self.authorized = set()
        self.reply = None
        self.order = None
        self.answers = answers
        self.cursor = 0
        self.question = None

    def controls(self, actor):
        return actor == self.actor and self.minute > self.start_minute

    def ask(self, kind, other=None, **details):
        question = {"kind": kind, "other": other, **details}
        if self.cursor == len(self.answers):
            raise Pending(question)
        answer = self.answers[self.cursor]
        if answer["question"] != question or answer["option"] not in OPTIONS[kind]:
            raise HTTPException(409, "decision_changed")
        self.cursor += 1
        return answer["option"]

    def collect_orders(self, diners):
        if self.controls(self.actor) and any(
            self.actor in group for group in diners.values()
        ):
            self.order = self.ask("order")

    def buy(self, actor, place):
        if self.controls(actor) and self.order == "skip":
            self.miss_meal(actor, place, "skipped")
            return
        super().buy(actor, place)

    def willing_to_share(self, helper, actor):
        if self.controls(helper):
            return self.ask("offer", actor) == "share"
        return super().willing_to_share(helper, actor)

    def willing_to_accept(self, actor, helper):
        if self.controls(actor):
            return self.ask("receive", helper) == "accept"
        return super().willing_to_accept(actor, helper)

    def record(self, kind, actor=None, **kwargs):
        if self.controls(actor) and kind == "decline":
            kwargs["seen"][actor] = self.observe(
                actor, "decline", actor, target=kwargs["target"]
            )
        if self.controls(actor) and kind in {
            "buy",
            "offer",
            "withhold",
            "shared",
            "decline",
        }:
            # Only the selected action is known. Never infer the participant's motives.
            kwargs["basis"] = "participant"
        super().record(kind, actor, **kwargs)


def branch_day(world, previous, events, origin, saved, until):
    """Verify the original prefix and every previously committed branch event."""
    answers = saved.get("answers", [])
    day = BranchDay(world, previous, origin, answers)
    try:
        day.run(until=until)
    except Pending as pending:
        day.question = pending.question
    index = saved.get("index", sum(e["minute"] <= origin.minute for e in events))
    prefix = events[:index] + saved.get("events", [])
    if day.cursor != len(answers) or digest(day.events[: len(prefix)]) != digest(
        prefix
    ):
        raise HTTPException(409, "decision_changed")
    return day


def snapshot(day, saved, index):
    result = {
        **saved,
        "index": index,
        "answers": day.answers,
        "events": day.events[index:],
        "question": day.question,
        "minute": day.minute,
    }
    if day.order or (day.question and day.question["kind"] == "order"):
        result.update(
            price=day.package.meal_price, cash=day.residents[day.actor]["cash"]
        )
    return result


def decide(world, previous, events, origin, state, option):
    if option not in choices(state):
        raise HTTPException(409, "choice_required")
    event = {"elapsed": state["elapsed"], "status": "decision", "option": option}
    if option == "discard":
        state.pop("remainder")
        return event
    saved = ledger(state)
    actor = origin.actor
    answer = {"question": saved["question"], "option": option}
    saved["answers"].append(answer)
    day = branch_day(world, previous, events, origin, saved, saved.get("minute", LUNCH))
    start = saved["index"] + len(saved["events"])
    event["outcomes"] = observations(day.events[start:], actor)
    if "cash" in saved:
        event["cash_change"] = day.residents[actor]["cash"] - saved["cash"]
    state["branch"] = snapshot(day, saved, saved["index"])
    state.pop("meal", None)
    frame = room_frame(world, day.state, origin)
    if frame["body"] != state["current"]["body"]:
        state.pop("last", None)
        state.pop("topic", None)
    state["current"] = frame
    return event


def observations(events, person):
    """Filter by observer before selecting fields. Never copy the order or reasons."""
    result = []
    for event in events:
        receipt = event["seen"].get(person)
        if not receipt or event["kind"] not in MEAL_EVENTS:
            continue
        kind = receipt["kind"]
        other = None
        if event["kind"] in {"offer", "shared", "decline", "withhold"}:
            initiator = event["actor"] == person
            other = event["target"] if initiator else event["actor"]
            kind = {
                "offer": ("offered", "invited"),
                "shared": ("received", "gave"),
                "decline": ("declined", "refused"),
                "withhold": ("kept", ""),
            }[event["kind"]][int(not initiator)]
        result.append(
            {
                "kind": kind,
                "other": other,
                "minute": receipt["minute"],
                "source": receipt["source"],
                "channel": receipt["channel"],
                "number": receipt["number"],
                "amount": receipt.get("amount"),
            }
        )
    return result
