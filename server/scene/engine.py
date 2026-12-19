"""Execute one previously planned act and return observations to distribute."""

import re

from . import calls
from .contracts import Evidence
from .loans import record_loan
from .reactions import consider
from .scheduler import advance, at_counter, show_inbox
from .seed import COUNTER, HUY, MAI, SAU, VY, words

SELF_TERMS = {SAU: ("con", "cháu"), HUY: ("em", "tôi")}
PHONE_ACTIONS = {"draft", "discard_draft", "send", "dial", "call_speech"}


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
    if step.kind in ("remove_apron", "wear_apron"):
        if here != "counter_staff":
            raise Blocked("no_hook")
        if state["phone"]:
            raise Blocked("hands_busy")
        if (step.kind == "wear_apron") != state.get("apron_on_hook", False):
            raise Blocked("apron_state")
    if step.kind == "set_address" and (
        here not in COUNTER or step.body not in SELF_TERMS.get(step.target, ())
    ):
        raise Blocked("unsupported_action")
    if step.kind == "say" and step.target not in room:
        raise Blocked("out_of_range")
    if calls.connected(state) and step.kind in {
        "dial",
        "put_away",
        "phone",
        "draft",
        "discard_draft",
        "send",
        "say",
        "set_address",
    }:
        raise Blocked("call_active")
    if step.kind in {
        "speaker_on",
        "speaker_off",
        "call_speech",
        "hang_up",
    } and not calls.connected(state):
        raise Blocked("no_call")
    if step.kind in PHONE_ACTIONS and not state["phone"]:
        raise Blocked("phone_unavailable")
    if step.kind in PHONE_ACTIONS and not state.get("powered", True):
        raise Blocked("power_loss")
    from_draft = step.kind == "send" and step.basis == "saved_draft"
    if (from_draft or step.kind == "discard_draft") and not state.get("draft_text"):
        raise Blocked("no_draft")
    if step.kind == "move" and step.zone == here:
        raise Blocked("already_there")
    events, history = [], []
    if step.kind == "dial":
        calls.dial(state, events)
    if step.kind == "move" and here in COUNTER:
        for observer in room:
            state.get("follow_up", {}).get(observer, {}).pop("recent_reply", None)
        events.append(
            (
                [p for p in room if p != VY],
                Evidence(kind="left", actor=VY, elapsed=state["elapsed"], zone=here),
            )
        )
        # Vy leaves earshot before completing the walk.
        vy["zone"] = step.zone
    if pause := advance(state, step, events, history, writer):
        if pause == "typing_paused":
            vy.update(activity="Dừng gõ tin nhắn", gaze="Phía cô Sáu")
        elif pause == "speech_paused":
            vy.update(activity="Ngừng nói", gaze="Phía Huy")
        else:
            vy.update(activity="Điện thoại đã tắt", gaze="Màn hình tắt")
        return events, history, pause
    at = state["elapsed"]
    if here in COUNTER:
        room = at_counter(state)
    if step.kind == "dial":
        return events, history, calls.answer(state, events, history)
    if step.kind == "call_speech":
        cue = calls.audio(state, events, VY, step.body)
        record_loan(state, cue)
        consider(state, [MAI], cue, history)
    elif step.kind in {"speaker_on", "speaker_off"}:
        state["call_mode"] = "speaker" if step.kind == "speaker_on" else "handset"
        events.append(([VY], Evidence(kind=step.kind, actor=VY, elapsed=at)))
    elif step.kind == "hang_up":
        calls.end_call(state, events, history)
        show_inbox(state, events)
    elif step.kind == "say":
        # The words are a report. They cannot move a character or settle a fact.
        state["private_thread"] = False
        state["last_listener"] = step.target
        vy.update(gaze=people[step.target]["name"], activity="Trực quầy")
        cue = words("speech", at, VY, step.target, step.body, here)
        cue.outfit = vy["outfit"]
        # A private preference never supplies a word the listener did not hear.
        # Record an overt use only in a direct first-person opening.
        match = re.match(
            r"^(?:dạ[ ,]+)?(?:(?:cô sáu|anh huy)(?: ơi)?[ ,]+)?(con|cháu|tôi|em)\b",
            step.body,
            re.IGNORECASE,
        )
        if match and match[1].casefold() in SELF_TERMS.get(step.target, ()):
            cue.self_term = match[1].casefold()
        else:
            cue.self_term = None
        events.append((room, cue))
        consider(state, room, cue, history)
    elif step.kind == "set_address":
        state["private_thread"] = False
        vy.setdefault("speech_terms", {})[step.target] = step.body
        state["last_listener"] = step.target
        events.append(
            (
                [VY],
                Evidence(
                    kind="set_address",
                    elapsed=at,
                    actor=VY,
                    target=step.target,
                    self_term=step.body,
                    zone=here,
                ),
            )
        )
    elif step.kind in ("remove_apron", "wear_apron"):
        state["apron_on_hook"] = step.kind == "remove_apron"
        vy.update(
            outfit="Áo thun kem"
            if state["apron_on_hook"]
            else "Áo thun kem, tạp dề xanh rêu",
            gaze="Móc treo sau quầy",
            hands="Tay trống",
            activity="Đứng tại quầy",
        )
        events.append(
            (
                room,
                Evidence(
                    kind=step.kind, actor=VY, elapsed=at, zone=here, outfit=vy["outfit"]
                ),
            )
        )
    elif step.kind == "draft":
        # Draft text stays in the participant's branch. Even the private
        # timeline gets only a marker until Vy explicitly sends the message.
        state["draft_text"] = step.body
        state["private_thread"] = True
        state["last_listener"] = None
        vy.update(activity="Đã soạn tin, chưa gửi", gaze="Màn hình")
        events.append(([VY], Evidence(kind="draft", actor=VY, elapsed=at)))
    elif step.kind == "discard_draft":
        del state["draft_text"]
        vy.update(activity="Dùng điện thoại", gaze="Màn hình")
        events.append(([VY], Evidence(kind="discard_draft", actor=VY, elapsed=at)))
    elif step.kind == "send":
        state["private_thread"] = True
        body = state.pop("draft_text") if from_draft else step.body
        sent = words("sent", at, VY, MAI, body)
        record_loan(state, sent)
        events.append(([VY], sent))
        state["pending"].extend(
            [
                {"at": at + 1, "kind": "alert"},
                {"at": at + 16, "kind": "read", "body": body, "sent_at": at},
            ]
        )
        vy.update(activity="Vừa gửi tin nhắn", gaze="Màn hình")
        state["last_listener"] = None
    elif step.kind in {"phone", "put_away"}:
        state["phone"] = step.kind == "phone"
        if step.target == MAI:
            state["private_thread"] = True
            state["last_listener"] = None
        elif not state["phone"]:
            state["private_thread"] = False
        if state["phone"]:
            vy.update(
                hands="Cầm điện thoại",
                activity="Dùng điện thoại"
                if state.get("powered", True)
                else "Cầm điện thoại đã tắt",
                gaze="Màn hình",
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
            (
                viewers,
                Evidence(
                    kind="move",
                    actor=VY,
                    elapsed=at,
                    zone=step.zone,
                    outfit=vy["outfit"],
                ),
            )
        )
    elif step.kind == "thought":
        events.append(([VY], Evidence(kind="thought", actor=VY, elapsed=at)))
    else:
        raise Blocked("unsupported_action")
    if calls.connected(state):
        vy["activity"] = (
            "Đang gọi qua loa ngoài"
            if state["call_mode"] == "speaker"
            else "Đang nghe điện thoại"
        )
    return events, history, None
