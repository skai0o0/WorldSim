"""Participant decisions within the same scarce lunch service as an autonomous day."""

from fastapi import HTTPException

from ..life.engine import Day
from ..life.package import Package
from ..life.state import digest
from ..scene.planner import normalize, tokens
from .dialogue import parse, room_frame

LUNCH = 760
MEAL_EVENTS = {"buy", "no_meal", "offer", "shared", "decline", "withhold"}
OPTIONS = {
    "order": ("buy", "skip"),
    "offer": ("share", "keep"),
    "receive": ("accept", "decline"),
}
ACTIONS = {
    "buy": "Tôi mua một phần cơm.",
    "skip": "Tôi không mua cơm.",
    "share": "Tôi mời chia cơm.",
    "keep": "Tôi không chia cơm.",
    "accept": "Tôi nhận phần cơm.",
    "decline": "Tôi từ chối phần cơm.",
    "resume": "Tiếp tục phần còn lại.",
    "discard": "Bỏ phần còn lại.",
}


def choices(state):
    question = state.get("meal", {}).get("question")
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


def first_order(world, state, actor, index):
    return {
        "question": {"kind": "order", "other": None},
        "price": world["package"]["meal_price"],
        "cash": state["people"][actor]["cash"],
        "index": index,
        "answers": [],
        "events": [],
    }


class Pending(Exception):
    def __init__(self, question):
        self.question = question


class MealDay(Day):
    """Use the normal engine for everyone except the one explicitly selected diner."""

    def __init__(self, world, previous, actor, answers):
        super().__init__(
            Package.model_validate(world["package"]), previous, world["engine"]
        )
        self.actor = actor
        self.answers = answers
        self.cursor = 0
        self.question = None

    def ask(self, kind, other=None):
        question = {"kind": kind, "other": other}
        if self.cursor == len(self.answers):
            raise Pending(question)
        answer = self.answers[self.cursor]
        if answer["question"] != question or answer["option"] not in OPTIONS[kind]:
            raise HTTPException(409, "meal_changed")
        self.cursor += 1
        return answer["option"]

    def buy(self, actor, place):
        if actor == self.actor and self.ask("order") == "skip":
            self.miss_meal(actor, place, "skipped")
            return
        super().buy(actor, place)

    def willing_to_share(self, helper, actor):
        if helper == self.actor:
            return self.ask("offer", actor) == "share"
        return super().willing_to_share(helper, actor)

    def willing_to_accept(self, actor, helper):
        if actor == self.actor:
            return self.ask("receive", helper) == "accept"
        return super().willing_to_accept(actor, helper)

    def record(self, kind, actor=None, **kwargs):
        if actor == self.actor and kind == "decline":
            kwargs["seen"][actor] = self.observe(
                actor, "decline", actor, target=kwargs["target"]
            )
        if actor == self.actor and kind in {
            "buy",
            "offer",
            "withhold",
            "shared",
            "decline",
        }:
            # Only the selected action is known. Never infer the participant's motives.
            kwargs["basis"] = "participant"
        super().record(kind, actor, **kwargs)


def branch_day(world, previous, events, actor, meal, until):
    """Verify the original prefix and every previously committed branch event."""
    day = MealDay(world, previous, actor, meal["answers"])
    try:
        day.run(until=until)
    except Pending as pending:
        day.question = pending.question
    index = meal["index"]
    prefix = events[:index] + meal["events"]
    if day.cursor != len(meal["answers"]) or digest(
        day.events[: len(prefix)]
    ) != digest(prefix):
        raise HTTPException(409, "meal_changed")
    return day


def decide(world, previous, events, origin, state, option):
    if option not in choices(state):
        raise HTTPException(409, "choice_required")
    event = {"elapsed": state["elapsed"], "status": "decision", "option": option}
    if option == "discard":
        state.pop("remainder")
        return event
    meal = state["meal"]
    actor = origin.actor
    answer = {"question": meal["question"], "option": option}
    meal["answers"].append(answer)
    day = branch_day(world, previous, events, actor, meal, LUNCH)
    start = meal["index"] + len(meal["events"])
    event["outcomes"] = observations(day.events[start:], actor)
    event["cash_change"] = day.residents[actor]["cash"] - meal["cash"]
    meal.update(
        question=day.question,
        cash=day.residents[actor]["cash"],
        events=day.events[meal["index"] :],
    )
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
