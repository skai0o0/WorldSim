"""Execute one previously planned act and return observations to distribute."""

from .contracts import Evidence
from .reactions import consider
from .scheduler import advance, show_inbox
from .seed import COUNTER, MAI, VY, words


class Blocked(Exception):
    pass


def execute(state, step, writer=None):
    people = state["residents"]
    vy = people[VY]
    here = vy["zone"]
    room = (
        [pid for pid, r in people.items() if r["zone"] in COUNTER]
        if here in COUNTER
        else [VY]
    )
    if step.kind == "clarify":
        raise Blocked("ambiguous_target")
    if step.kind == "unsupported":
        raise Blocked("unsupported_action")
    if step.kind == "take_key":
        raise Blocked("missing_key")
    if step.kind == "say" and step.target not in room:
        raise Blocked("out_of_range")
    if step.kind == "send" and not state["phone"]:
        raise Blocked("phone_unavailable")
    if step.kind == "move" and step.zone == here:
        raise Blocked("already_there")
    events, history = [], []
    if step.kind == "move" and here in COUNTER:
        events.append(
            (
                [p for p in room if p != VY],
                Evidence(kind="left", actor=VY, elapsed=state["elapsed"], zone=here),
            )
        )
        # Vy leaves earshot before completing the walk.
        vy["zone"] = step.zone
    if advance(state, step, events, history, writer):
        vy.update(activity="Dừng gõ tin nhắn", gaze="Phía cô Sáu")
        return events, history, "typing_paused"
    at = state["elapsed"]
    if step.kind == "say":
        # The words are a report. They cannot move a character or settle a fact.
        state["last_listener"] = step.target
        vy.update(gaze=people[step.target]["name"], activity="Trực quầy")
        cue = words("speech", at, VY, step.target, step.body, here)
        events.append((room, cue))
        consider(state, room, cue, history)
    elif step.kind == "send":
        events.append(([VY], words("sent", at, VY, MAI, step.body)))
        state["pending"].extend(
            [
                {"at": at + 1, "kind": "alert"},
                {"at": at + 16, "kind": "read", "body": step.body},
            ]
        )
        vy.update(activity="Vừa gửi tin nhắn", gaze="Màn hình")
        state["last_listener"] = None
    elif step.kind in {"phone", "put_away"}:
        state["phone"] = step.kind == "phone"
        if state["phone"]:
            vy.update(
                hands="Cầm điện thoại", activity="Dùng điện thoại", gaze="Màn hình"
            )
        else:
            vy.update(hands="Tay trống", activity="Đứng tại chỗ", gaze="Phía trước")
        # No recipient or message body is visible from the counter.
        events.append((room, Evidence(kind=step.kind, elapsed=at, actor=VY, zone=here)))
        show_inbox(state, events)
    elif step.kind == "wait":
        vy.update(activity="Đứng tại chỗ")
        events.append(
            (
                [VY],
                Evidence(
                    kind="wait", elapsed=at, actor=VY, duration=step.seconds, zone=here
                ),
            )
        )
    elif step.kind == "move":
        vy.update(zone=step.zone, activity="Đứng tại chỗ", gaze="Phía trước")
        state["last_listener"] = None
        viewers = (
            [VY]
            if step.zone not in COUNTER
            else [p for p, r in people.items() if r["zone"] in COUNTER]
        )
        events.append(
            (viewers, Evidence(kind="move", actor=VY, elapsed=at, zone=step.zone))
        )
    elif step.kind == "thought":
        events.append(([VY], Evidence(kind="thought", actor=VY, elapsed=at)))
    else:
        raise Blocked("unsupported_action")
    return events, history, None
