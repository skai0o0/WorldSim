from datetime import datetime

from .contracts import Evidence

MAI, VY, HUY, SAU = "resident_01", "resident_02", "resident_03", "customer_01"
START = datetime.fromisoformat("2026-07-08T16:06:00+07:00")
COUNTER = {"counter_staff", "counter_customer"}
TERMS = {
    (VY, MAI): ("em", "chị"),
    (MAI, VY): ("chị", "em"),
    (VY, SAU): ("con", "cô"),
    (SAU, VY): ("cô", "con"),
    (VY, HUY): ("em", "anh"),
    (HUY, VY): ("anh", "em"),
    (SAU, HUY): ("cô", "con"),
    (HUY, SAU): ("con", "cô"),
}


def initial_state(variant="standard"):
    residents = [
        {
            "id": VY,
            "name": "Vy",
            "zone": "counter_staff",
            "outfit": "Áo thun kem, tạp dề xanh rêu",
            "posture": "Đứng",
            "activity": "Trực quầy",
            "gaze": "Phía cô Sáu",
            "expression": "Bình thản",
            "hands": "Cầm điện thoại",
            "condition": "Bình thường",
            "relationship": "Bạn đang vào vai Vy",
        },
        {
            "id": SAU,
            "name": "Cô Sáu",
            "zone": "counter_customer",
            "outfit": "Áo hoa nâu, quần đen",
            "posture": "Đứng",
            "activity": "Đứng trước quầy",
            "gaze": "Phía Vy",
            "expression": "Thân thiện",
            "hands": "Cầm túi cơm",
            "condition": "Bình thường",
            "relationship": "Khách quen của quán",
            "closeness": 46,
            "trust": 63,
            "friction": 2,
        },
        {
            "id": HUY,
            "name": "Huy",
            "zone": "counter_staff",
            "outfit": "Áo trắng, tạp dề xanh đậm, quần tối màu",
            "posture": "Đứng",
            "activity": "Xếp hộp cơm",
            "gaze": "Chồng hộp",
            "expression": "Thư thả",
            "hands": "Tay trái giữ hộp, tay phải cầm nắp",
            "condition": "Bình thường",
            "relationship": "Đồng nghiệp cùng đứng quầy",
            "closeness": 62,
            "trust": 78,
            "friction": 6,
        },
        {
            "id": MAI,
            "name": "Mai",
            "zone": "remote",
            "outfit": "Chưa rõ",
            "posture": "Chưa rõ",
            "activity": "Vừa nhắn cho Vy",
            "gaze": "Chưa rõ",
            "expression": "Chưa rõ",
            "hands": "Chưa rõ",
            "condition": "Chưa rõ",
            "relationship": "Chị gái của Vy",
            "closeness": 84,
            "trust": 82,
            "friction": 9,
        },
    ]
    for person in residents[1:]:
        person["self_term"], person["address_term"] = TERMS[person["id"], VY]
    state = {
        "variant": variant,
        "residents": {r["id"]: r for r in residents},
        "elapsed": 0,
        "phone": True,
        "private_thread": False,
        "pending": [],
        "setting": "Quán cơm · Giờ bán hàng",
        "tension": 1,
        "last_listener": None,
    }
    if variant in ("entry", "obscured_entry"):
        state["residents"][HUY].update(
            zone="kitchen", activity="Lấy hộp trong bếp", gaze="Chồng hộp"
        )
        state["pending"].append({"kind": "entry", "at": 1})
    elif variant == "battery":
        state["pending"].append({"kind": "power_loss", "at": 24})
    elif variant in ("sleeping", "overtime"):
        # The invitation in the opening predates the current interruption.
        asleep = variant == "sleeping"
        state["residents"][MAI].update(
            activity="Đang ngủ" if asleep else "Làm thêm giờ",
            posture="Nằm" if asleep else "Đứng",
            gaze="Nhắm mắt" if asleep else "Chỗ làm",
            hands="Tay trống" if asleep else "Đang bận",
        )
        state["unavailable"] = variant
        state["pending"].append({"kind": "available", "at": 120})
    elif variant == "assistance":
        # A personal resource and a willingness to help today, never history.
        state["follow_up"] = {MAI: {"available_to_lend": 2_000_000}}
    return state


def words(kind, at, actor, target, body, zone=None):
    own, other = TERMS[actor, target]
    return Evidence(
        kind=kind,
        elapsed=at,
        actor=actor,
        target=target,
        words=body,
        self_term=own,
        address_term=other,
        zone=zone,
    )


def opening(variant="standard"):
    room = [VY, HUY, SAU]
    yield (
        room,
        words(
            "speech",
            0,
            SAU,
            HUY,
            "Huy ơi, chiều mai con Mai có ra đây không con? Cô đem trả nó cái cà mèn.",
            "counter_customer",
        ),
    )
    yield (
        room,
        words(
            "speech",
            0,
            HUY,
            SAU,
            "Dạ, chiều mai con đứng thay. Cô cứ đem qua, con đưa lại cho.",
            "counter_staff",
        ),
    )
    yield (
        [MAI, VY],
        words(
            "message", 0, MAI, VY, "Khoan chuyển cọc nha em. Giờ chị gọi được không?"
        ),
    )
    yield (
        room,
        words(
            "speech",
            0,
            SAU,
            VY,
            "Vy, vậy sáng mai chị con có ở đây không?",
            "counter_customer",
        ),
    )
    if variant in ("entry", "obscured_entry"):
        yield room, Evidence(kind="left", actor=HUY, elapsed=0, zone="counter_staff")
