"""Counter encounter with a masked visitor. Keep identity outside retrieval."""

import re

from ..memory import Episode, MemoryIndex
from .contracts import Evidence, Reaction, RecallTrace, Step
from .engine import Blocked
from .planner import action, normalize, tokens
from .reactions import order, queue_reaction
from .scheduler import at_counter, write_line
from .seed import HUY, SAU, initial_state
from .writer import prepare_line

FRIEND, TEAMMATE = "resident_12", "resident_15"
GUESTS = {"reunion": FRIEND, "teammate": TEAMMATE}
NAMES = {FRIEND: "Phúc", TEAMMATE: "Dũng"}
DAY = 86400
TEAM_CUES = {"keeper", "gloves", "kitchen", "school"}

# This small Vietnamese vocabulary is local to the counter fixture. Search
# aliases are not additional events, quotes or witnesses.
INDEX = MemoryIndex(
    [
        Episode(
            "borrowed_gloves",
            HUY,
            "school_match",
            -14 * 365 * DAY,
            frozenset(TEAM_CUES),
            anchors=(
                frozenset({"keeper", "kitchen"}),
                frozenset({"keeper", "gloves"}),
                frozenset({"school", "gloves", "kitchen"}),
            ),
        ),
        Episode(
            "last_wedding",
            HUY,
            "wedding_visit",
            -3 * 365 * DAY,
            frozenset({"wedding", "last_meeting"}),
            contact=FRIEND,
        ),
        Episode(
            "shop_plan",
            HUY,
            "private_message",
            -120 * DAY,
            frozenset({"shop", "message"}),
            contact=FRIEND,
            private=True,
        ),
    ],
    {
        "keeper": (
            "thủ môn",
            "giữ gôn",
            "chụp gôn",
            "bắt gôn",
            "giữ khung thành",
            "chụp banh",
            "đỡ banh",
            "bắt bóng",
            "cản bóng",
            "cú sút",
            "đỡ bóng",
            "trấn giữ khung thành",
            "gác đền",
            "bắt banh",
        ),
        "kitchen": (
            "bếp",
            "rửa chén",
            "rửa bát",
            "rửa tô",
            "bồn rửa",
            "chùi nồi",
            "rửa nồi",
            "chùi xoong",
            "rửa dĩa",
        ),
        "gloves": ("bao tay", "găng", "đồ đeo tay", "đôi cao su"),
        "school": ("hồi đó", "hồi xưa", "hồi đi học", "cấp ba", "cấp 3", "lớp 12"),
        "wedding": ("đám cưới", "tiệc cưới", "ăn cưới", "đám hỏi cưới"),
        "last_meeting": ("lần cuối gặp", "lần chót gặp", "bữa cuối gặp"),
        "message": (
            "bữa tao nhắn",
            "bữa trước tao nhắn",
            "hồi đó tao nhắn",
            "lần trước tao nhắn",
            "chuyện tao nhắn",
            "tin nhắn hồi đó",
            "hồi bữa nhắn",
        ),
        "shop": ("sang tiệm", "sang lại tiệm", "tiệm điện thoại", "chuyện cái tiệm"),
    },
)


def create(variant):
    guest = GUESTS[variant]
    original = initial_state()["residents"]
    staff, customer = original[HUY], original[SAU]
    for resident in (staff, customer):
        for field in ("self_term", "address_term", "trust", "closeness", "friction"):
            resident.pop(field)
    staff.update(relationship="Bạn đá banh hồi cấp ba")
    customer.update(gaze="Túi cơm", relationship="Khách cùng đứng ở quầy")
    visitor = {
        "id": guest,
        "name": NAMES[guest],
        "zone": "counter_customer",
        "outfit": "Áo sơ mi xanh, khẩu trang",
        "posture": "Đứng",
        "activity": "Đứng trước quầy",
        "gaze": "Phía quầy",
        "expression": "Khuất sau khẩu trang",
        "hands": "Tay trống",
        "condition": "Bình thường",
        "relationship": "Bạn đang vào vai " + NAMES[guest],
    }
    return {
        "variant": variant,
        "setting": "Quán cơm · Gặp lại bạn cũ",
        "residents": {guest: visitor, HUY: staff, SAU: customer},
        "elapsed": 0,
        "tension": 1,
        "private_thread": False,
        "pending": [{"kind": "leave", "at": 12}, {"kind": "return", "at": 36}],
        "recognized": None,
        "asked": False,
    }


def plan(value):
    steps = []
    for kind, body in tokens(value):
        text = normalize(body)
        step = Step(kind="unsupported", source=body)
        if kind == "words":
            if re.search(r"\bcô sáu\b", text) and not re.search(r"\bhuy\b", text):
                step.basis = "other_listener"
            else:
                step = Step(kind="say", target=HUY, source=body, body=body)
        elif kind == "malformed":
            step.basis = "malformed_markers"
        elif kind == "action":
            if text.startswith(("tôi nghĩ ", "mình nghĩ ", "tôi tự nhủ ")):
                step = Step(kind="thought", source=body)
            elif re.fullmatch(
                r"(?:(?:tôi|mình) )?(?:kéo|hạ|tháo|gỡ|bỏ|cởi) (?:cái )?khẩu trang(?: xuống| ra)?",
                text,
            ):
                step = Step(kind="unmask", source=body, seconds=1)
            elif (parsed := action(body)).kind == "wait":
                step = parsed
        steps.append(step)
    return steps or [Step(kind="unsupported", source=value)]


def observe(state, guest, event, events):
    """The owner sees their own identity. A sighting grants no name to a stranger."""
    events.append(([guest], event))
    staff_cue = None
    for viewer in at_counter(state):
        if viewer == guest:
            continue
        known = viewer == HUY and state["recognized"] == guest
        redacted = (
            event
            if known
            else event.model_copy(
                update={
                    "actor": None if event.actor == guest else event.actor,
                    "target": None if event.target == guest else event.target,
                }
            )
        )
        events.append(([viewer], redacted))
        if viewer == HUY:
            staff_cue = redacted
    return staff_cue


def remember(state, cue):
    """Only observed speech, recognition and recent recollection enter this lookup."""
    known = state["recognized"]
    now = cue.elapsed
    last = state.get("recall_context")
    body = cue.words or ""
    text = normalize(body)
    # Carry only a recent, linked cue from this same counter exchange. A
    # reference does not refresh its own expiry or reclassify an unknown sender.
    context = ()
    reference = re.fullmatch(
        r"(?:còn )?nhớ (?:cái )?(?:vụ|chuyện) đó (?:không|hông)", text
    )
    if last and now - last["at"] <= 30:
        if reference:
            context = last["cues"]
        elif cue.kind == "unmask" or re.match(
            r"(?:rồi |còn |bữa đó |lúc đó |cái vụ |vụ |chuyện )", text
        ):
            # Never join separate fragments into a private message.
            context = set(last["cues"]) & TEAM_CUES
    recall = INDEX.retrieve(HUY, now, body, recognized=known, context=context)
    if cue.kind == "speech" and not reference:
        state.pop("recall_context", None)
        allowed = (
            list(recall.signals)
            if known
            else [c for c in recall.signals if c in TEAM_CUES]
        )
        if allowed and not re.search(r"\b(?:đừng|khỏi)\b", text):
            state["recall_context"] = {
                "at": last["at"] if context else now,
                "cues": allowed,
            }
    recognition = "unknown"
    if known:
        recognition = (
            "corrected" if state["asked"] and known == TEAMMATE else "recognized"
        )
    elif "borrowed_gloves" in recall.keys:
        recognition = "tentative"
    return RecallTrace(
        recognition=recognition,
        cues=list(recall.signals),
        context_at=last["at"] if context else None,
        memories=recall.keys,
        audience=sorted(p for p in at_counter(state) if p != HUY),
    )


def choose(state, cue, recall):
    body = normalize(cue.words or "")
    if re.search(r"\b(?:đừng|khỏi|không cần) (?:nói|trả lời|hỏi|nhắc)\b", body):
        return "withhold", "space_requested"
    if (
        re.search(r"\b(?:không|hông|đâu) (?:có )?(?:phải )?(?:là )?phúc\b", body)
        and not state["recognized"]
    ):
        return "ask_clue", "insufficient_cue"
    if recall.recognition == "tentative":
        return "ask_friend", "shared_match"
    if recall.recognition == "unknown":
        if re.search(r"\b(?:nhớ|hồi đó|vụ đó|chuyện đó)\b", body):
            return "ask_clue", "insufficient_cue"
        if re.search(r"\b(?:huy|ê|chào|a lô)\b", body):
            return "answer_guest", "masked_guest"
        return "continue", "no_clear_answer"
    if recall.recognition == "corrected":
        return "correct_guess", "face_corrected"
    if "shop_plan" in recall.memories and "last_wedding" in recall.memories:
        return "ask_clue", "insufficient_cue"
    if "shop_plan" in recall.memories:
        if any(
            e.key == "shop_plan" and e.disclosable(set(recall.audience))
            for e in INDEX.by_owner[HUY]
        ):
            return "ask_about_shop", "private_recall"
        return "defer_personal", "privacy"
    if "last_wedding" in recall.memories:
        return "recall_wedding", "past_meeting"
    if "borrowed_gloves" in recall.memories and state["recognized"] == FRIEND:
        return "recall_gloves", "shared_match"
    if cue.kind == "unmask" or not state.get("greeted"):
        if state["recognized"] == FRIEND:
            return "recognize_friend", "familiar_face"
        return "recognize_teammate", "familiar_face"
    if "nhớ" in body:
        return "ask_clue", "insufficient_cue"
    return "continue", "no_clear_answer"


def consider(state, guest, cue, changes):
    for item in list(state["pending"]):
        if item["kind"] == "reaction":
            earlier = Reaction.model_validate(item["reaction"])
            earlier.status, earlier.outcome = "cancelled", "newer_cue"
            earlier.resolved_at = cue.elapsed
            changes.append(earlier)
            state["pending"].remove(item)
    recall = remember(state, cue)
    choice, reason = choose(state, cue, recall)
    silence = choice in {"continue", "withhold"}
    state["next_reaction"] = rid = state.get("next_reaction", 0) + 1
    reaction = Reaction(
        id=rid,
        actor=HUY,
        target=guest,
        cue=cue,
        choice=choice,
        reason=reason,
        options=[choice] if silence else [choice, "continue"],
        status="quiet" if silence else "scheduled",
        recall=recall,
        due=None if silence else cue.elapsed + 2,
    )
    changes.append(reaction)
    if not silence:
        queue_reaction(state, reaction)


def perform(state, guest, item, events, changes, writer):
    reaction = Reaction.model_validate(item["reaction"])
    changes.append(reaction)
    now = reaction.resolved_at = state["elapsed"]
    known = state["recognized"]
    listener = NAMES[known] if known else "Khách trước quầy"
    terms = ("tao", "mày") if known else (None, None)
    audience = sorted(p for p in at_counter(state) if p != HUY)
    if guest not in audience or HUY not in at_counter(state):
        reaction.status, reaction.outcome = "cancelled", "out_of_range"
        return
    if audience != reaction.recall.audience:
        reaction.recall.rechecked = True
        reaction.recall.audience = audience
        # A newly private room never upgrades a previously public intention.
        if reaction.choice == "ask_about_shop":
            reaction.choice, reaction.reason = choose(
                state, reaction.cue, reaction.recall
            )
            reaction.options = [reaction.choice, "continue"]
    person = state["residents"][HUY]
    reaction.writer = prepare_line(
        person, reaction.choice, reaction.cue, now, listener, terms
    )
    if not (body := write_line(reaction, writer)):
        return
    reaction.outcome = "speech"
    state["asked"] = reaction.choice == "ask_friend"
    if known:
        state["greeted"] = True
    observe(
        state,
        guest,
        Evidence(
            kind="speech",
            actor=HUY,
            target=guest,
            words=body,
            elapsed=now,
            zone=person["zone"],
            self_term=terms[0],
            address_term=terms[1],
        ),
        events,
    )


def execute(state, step, writer):
    guest = GUESTS[state["variant"]]
    if step.kind not in {"unmask", "say", "wait", "thought"}:
        raise Blocked("unsupported_action")
    if step.kind == "unmask" and state["recognized"]:
        raise Blocked("already_unmasked")
    events, changes = [], []
    end = state["elapsed"] + step.seconds
    queue = state["pending"]
    while queue:
        queue.sort(key=order)
        if queue[0]["at"] > end:
            break
        item = queue.pop(0)
        now = state["elapsed"] = item["at"]
        if item["kind"] == "reaction":
            perform(state, guest, item, events, changes, writer)
        else:
            leaving = item["kind"] == "leave"
            zone = "outside" if leaving else "counter_customer"
            state["residents"][SAU].update(
                zone=zone, activity="Ra ngoài lấy xe" if leaving else "Quay lại quầy"
            )
            events.append(
                (
                    [guest, HUY, SAU],
                    Evidence(
                        kind="left" if leaving else "return",
                        actor=SAU,
                        elapsed=now,
                        zone=zone,
                    ),
                )
            )
    state["elapsed"] = end
    if step.kind in {"wait", "thought"}:
        events.append(
            (
                [guest],
                Evidence(
                    kind=step.kind, actor=guest, elapsed=end, duration=step.seconds
                ),
            )
        )
        return events, changes, None
    if step.kind == "unmask":
        state["recognized"] = guest
        state["residents"][guest].update(
            outfit="Áo sơ mi xanh", hands="Cầm khẩu trang", expression="Chưa rõ"
        )
        state["residents"][HUY].update(self_term="tao", address_term="mày")
    state["residents"][HUY]["gaze"] = "Khách trước quầy"
    event = Evidence(
        kind="speech" if step.kind == "say" else "unmask",
        actor=guest,
        target=HUY,
        words=step.body,
        elapsed=end,
        zone="counter_customer",
    )
    heard = observe(state, guest, event, events)
    consider(state, guest, heard, changes)
    return events, changes, None
