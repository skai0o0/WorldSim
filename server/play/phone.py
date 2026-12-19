"""A line connects two residents. Nearby people perceive only their end of it."""

from .relationships import together

CONTROLS = {
    "discard_unsaid",
    "dial",
    "pick_up",
    "dismiss",
    "speaker_on",
    "speaker_off",
    "hang_up",
    "call",
}
PASSIVE = {
    "wait",
    "look",
    "thought",
    "gesture",
    "sit",
    "stand",
    "smile",
    "nod",
    "shake",
    "wave",
    "face",
}


def current(world):
    return world.state.get("phone_call")


def unspoken(world):
    line = current(world)
    if line and line["phase"] == "connected":
        return world.state.get("unsaid", {}).get(line["target"])


def retain(world, step):
    # Retain the next literal utterance only, never a future action or condition.
    if step["kind"] == "call" and step.get("target") in world.people:
        world.state.setdefault("unsaid", {})[step["target"]] = step["raw"]


def blocked(world, kind):
    line = current(world)
    if not line or kind in CONTROLS or kind in PASSIVE:
        return False
    return kind not in ("invalid", "unknown", "ambiguous")


def willing(world, other):
    r = world.residents[other]
    return (
        world.disposition(other, world.actor)[0] != "guarded"
        and r["ties"].get(world.actor, {}).get("friction", 0) < 20
    )


def free(world, other):
    r = world.residents[other]
    return bool(
        r["place"]
        and r["activity"] in ("rest", "work")
        and r["energy"] >= 10
        and r["hunger"] < 85
    )


def notify(world, kind, source, target, text, *, both=False):
    world.emit(
        kind, source, text, target, audience=[source, target] if both else [source]
    )


def missed(world, receiver, caller):
    # A call log belongs to its device until the owner attends to it.
    pending = world.state.setdefault("missed_calls", {})
    pending[receiver] = {"caller": caller, "at": world.state["at"]}
    attention(world)


def attention(world):
    pending = world.state.get("missed_calls", {})
    for receiver, item in list(pending.items()):
        if not world.available(receiver) or (
            current(world) and current(world)["target"] == receiver
        ):
            continue
        caller = item["caller"]
        hour, minute = divmod(item["at"] % 1440, 60)
        notify(
            world,
            "missed",
            receiver,
            caller,
            f"thấy cuộc gọi nhỡ từ {world.people[caller].name} lúc {hour:02}:{minute:02}.",
        )
        del pending[receiver]


def connect(world, other, phase):
    now = world.state["at"]
    lifetime = min(2 if phase == "ringing" else 15, 1439 - world.minute)
    world.state["phone_call"] = {
        "phase": phase,
        "target": other,
        "speaker": False,
        "started_at": now,
        "expires_at": now + lifetime,
    }
    world.schedule(world.minute + lifetime, 6, "", world.line_timeout, now, phase)
    world.state.setdefault("callbacks", {}).pop(other, None)


def end(world, reason):
    line = world.state.pop("phone_call")
    a, b = world.actor, line["target"]
    if line["phase"] == "ringing":
        if reason == "dismiss":
            notify(world, "dismiss", a, b, "từ chối cuộc gọi.")
        else:
            notify(world, "missed", a, b, f"có cuộc gọi nhỡ từ {world.people[b].name}.")
        notify(world, "unanswered", b, a, "không kết nối được.")
    elif reason == "hang_up":
        notify(world, "hang_up", a, b, "cúp máy.", both=True)
    else:
        notify(world, "line_ended", b, a, "đã ngắt kết nối.", both=True)
    world.line_pause = "call_ended"


def check(world):
    line = current(world)
    if line and (not free(world, line["target"]) or not willing(world, line["target"])):
        end(world, "unavailable")


def expire(world, started_at, phase):
    line = current(world)
    if line and (line["started_at"], line["phase"]) == (started_at, phase):
        end(world, "timeout")


def queue_callback(world, other, missed_at):
    # Bounded reconsideration of an actual missed call. Repeated attempts coalesce.
    if world.minute + 5 >= 1439 or world.state["at"] - missed_at >= 60:
        world.state.get("callbacks", {}).pop(other, None)
        return
    world.state.setdefault("callbacks", {})[other] = missed_at
    world.schedule(world.minute + 5, 6, "", world.reconsider_call, other, missed_at)


def reconsider(world, other, missed_at):
    pending = world.state.get("callbacks", {})
    if pending.get(other) != missed_at:
        return
    tie = world.residents[other]["ties"].get(world.actor)
    if not tie or tie["closeness"] < 40 or not willing(world, other):
        pending.pop(other)
        return
    if (
        not free(world, other)
        or current(world)
        or world.dialing
        or other in world.state.get("missed_calls", {})
    ):
        queue_callback(world, other, missed_at)
        return
    pending.pop(other)
    if together(world, world.actor, other):
        return
    notify(
        world,
        "callback",
        other,
        world.actor,
        f"gọi lại cho {world.people[world.actor].name}.",
    )
    if world.me["activity"] != "rest" or world.state.get("hand_request"):
        missed(world, world.actor, other)
        notify(world, "unanswered", other, world.actor, "không kết nối được.")
        return
    connect(world, other, "ringing")
    notify(
        world,
        "ringing",
        world.actor,
        other,
        f"nhận cuộc gọi đến từ {world.people[other].name}.",
    )
    world.line_pause = "incoming_call"


def dial(world, other, trace):
    a = world.actor
    notify(world, "dial", a, other, f"gọi cho {world.people[other].name}.")
    callers = [i for i in world.present(world.me["place"]) if i not in (a, other)]
    if callers:
        world.emit("using_phone", a, "áp điện thoại vào tai.", audience=callers)
    world.state.setdefault("callbacks", {}).pop(other, None)
    world.dialing = True
    world.advance(1)
    world.dialing = False
    if not willing(world, other) or not free(world, other) or world.minute >= 1439:
        notify(world, "unanswered", a, other, "không kết nối được.")
        missed(world, other, a)
        queue_callback(world, other, world.state["at"])
        trace["connection"] = "unanswered"
        return "unanswered"
    connect(world, other, "connected")
    notify(world, "connected", other, a, "bắt máy.", both=True)
    trace["connection"] = "connected"


def control(world, step, trace, halt):
    kind = step["kind"]
    line = current(world)
    if kind == "dial":
        other = step.get("target")
        if line:
            raise halt("line_busy")
        if other not in world.people or other == world.actor:
            raise halt("recipient")
        if world.minute >= 1438:
            raise halt("busy")
        if world.state.get("hand_request"):
            raise halt("release_first")
        return dial(world, other, trace)
    if not line:
        raise halt("no_call")
    a, b = world.actor, line["target"]
    if step.get("target") and step["target"] != b:
        raise halt("wrong_line")
    if kind in ("pick_up", "dismiss"):
        if line["phase"] != "ringing":
            raise halt("not_ringing")
        if kind == "dismiss":
            end(world, kind)
        else:
            connect(world, b, "connected")
            notify(world, "connected", a, b, "bắt máy.", both=True)
        return
    if line["phase"] != "connected":
        raise halt("not_connected")
    if kind == "hang_up":
        end(world, kind)
    elif kind == "discard_unsaid":
        if not world.state.get("unsaid", {}).pop(b, None):
            raise halt("no_unsaid")
    elif kind in ("speaker_on", "speaker_off"):
        line["speaker"] = kind == "speaker_on"
        notify(
            world, kind, a, b, "bật loa ngoài." if line["speaker"] else "tắt loa ngoài."
        )
    else:
        raise halt("unsupported")


def listeners(world, speaker):
    """Separate direct hearing from playback. Nobody hears one line twice."""
    line = current(world)
    pair = {world.actor, line["target"]}
    local = set(world.present(world.residents[speaker]["place"], speaker)) - pair
    playback = set()
    if line["speaker"] and speaker != world.actor:
        playback = set(world.present(world.me["place"])) - pair - local
    return sorted(local), sorted(playback)


def say(world, speaker, text, trace):
    line = current(world)
    a, b = world.actor, line["target"]
    other = b if speaker == a else a
    if speaker == a and unspoken(world) == text:
        del world.state["unsaid"][b]
    local, playback = listeners(world, speaker)
    world.emit("call", speaker, text, other, audience=[a, b])
    if local:
        world.emit("phone_side", speaker, text, audience=local)
    if playback:
        # Empty source means an unidentified voice. It cannot collide with a resident key.
        world.emit(
            "speaker_voice", "", text, audience=playback, place=world.me["place"]
        )
    trace.setdefault("hearing", []).append(
        {
            "speaker": speaker,
            "listener": other,
            "nearby": local,
            "playback": playback,
            "speakerphone": line["speaker"],
        }
    )


def scope(world, choice):
    local, playback = listeners(world, choice["speaker"])
    choice["public"] = bool(local or playback or current(world)["speaker"])
    choice["audience"] = sorted(set(choice["audience"]) | set(local) | set(playback))
    # The resident knows who is nearby, not who stands beside the other phone.
    choice["known_audience"] = sorted([world.actor, choice["speaker"], *local])
