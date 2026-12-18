"""One close microphone and an optional loudspeaker. Audio never shares the screen."""

import re

from .contracts import Evidence, Reaction
from .seed import COUNTER, MAI, VY, words


def connected(state):
    return state.get("call_mode", "off") != "off"


def nearby(state):
    people = state["residents"]
    if people[VY]["zone"] not in COUNTER:
        return []
    return [i for i, p in people.items() if p["zone"] in COUNTER and i != VY]


def dial(state, events):
    now = state["elapsed"]
    state["last_listener"] = None
    state["private_thread"] = False
    events.append(([VY], Evidence(kind="dial", elapsed=now, actor=VY, target=MAI)))
    if others := nearby(state):
        events.append((others, Evidence(kind="phone", elapsed=now, actor=VY)))


def answer(state, events, history):
    now = state["elapsed"]
    people = state["residents"]
    unavailable = state.get("unavailable")
    # The caller cannot tell work, sleep or unwillingness apart from a timeout.
    if unavailable != "sleeping":
        ring = Evidence(kind="ring", actor=VY, target=MAI, elapsed=now)
        events.append(([MAI], ring))
        state["next_reaction"] = rid = state.get("next_reaction", 0) + 1
        history.append(
            Reaction(
                id=rid,
                actor=MAI,
                target=VY,
                cue=ring,
                options=["pick_up", "miss"],
                choice="miss" if unavailable else "pick_up",
                reason="occupied" if unavailable else "available",
                status="quiet" if unavailable else "done",
                resolved_at=now,
            )
        )
    if unavailable:
        state.setdefault("missed", []).append(now)
        events.append(
            ([VY], Evidence(kind="no_answer", actor=VY, target=MAI, elapsed=now))
        )
        people[VY].update(activity="Vừa gọi điện", gaze="Màn hình")
        return "no_answer"
    state["call_mode"] = "handset"
    for pid in (VY, MAI):
        people[pid].update(
            activity="Đang nghe điện thoại", hands="Cầm điện thoại", gaze="Phía trước"
        )
    events.append(
        ([VY, MAI], Evidence(kind="connected", actor=MAI, target=VY, elapsed=now))
    )
    return None


def cancel_voice(state, history):
    for item in list(state["pending"]):
        if (
            item["kind"] != "reaction"
            or item["reaction"]["cue"]["kind"] != "call_speech"
        ):
            continue
        r = Reaction.model_validate(item["reaction"])
        r.status, r.outcome, r.resolved_at = (
            "cancelled",
            "disconnected",
            state["elapsed"],
        )
        history.append(r)
        state["pending"].remove(item)


def end_call(state, events, history, *, lost=False):
    now = state["elapsed"]
    state["call_mode"] = "off"
    state["last_listener"] = None
    cancel_voice(state, history)
    for pid in (VY, MAI):
        state["residents"][pid].update(
            activity="Vừa kết thúc cuộc gọi", gaze="Màn hình"
        )
    events.append(
        (
            [VY, MAI],
            Evidence(
                kind="connection_lost" if lost else "hang_up",
                actor=VY,
                target=MAI,
                elapsed=now,
            ),
        )
    )
    release_inbox(state)


def release_inbox(state):
    # Resume only reads that were already due. Receipts stay on Mai's device.
    now = state["elapsed"]
    for index, item in enumerate(state.pop("deferred_reads", [])):
        state["pending"].append({**item, "at": now + 1 + index})


def audio(state, events, actor, body):
    now = state["elapsed"]
    cue = words("call_speech", now, actor, MAI if actor == VY else VY, body)
    events.append(([VY, MAI], cue))
    # A person at the counter sees the handset holder. Do not identify the
    # remote party or distribute the call packet to an accidental listener.
    others = nearby(state)
    if others and (actor == VY or state["call_mode"] == "speaker"):
        heard = body
        if state.get("variant") == "noisy_counter":
            fragment = re.search(r"\bđặt cọc\b", body, re.IGNORECASE)
            heard = fragment[0] if fragment else None
        if heard:
            events.append(
                (
                    others,
                    Evidence(
                        kind="overheard" if actor == VY else "speaker_audio",
                        actor=VY if actor == VY else None,
                        device_owner=VY,
                        elapsed=now,
                        words=heard,
                    ),
                )
            )
    return cue
