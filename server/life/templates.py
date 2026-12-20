"""Fictional starting conditions. The same editor and engine handle all three packages."""

from ..scene.seed import HUY, MAI, SAU, VY
from .package import Package

MANAGER, TAILOR = "resident_04", "resident_05"
HOMES = ["rooms", "courtyard", "apartment"]

# Display data only. The engine never dispatches on an actor name or a template ID.
NEIGHBORS = [
    ("Thảo", 26, "Sửa áo", "Dành tiền mua máy vắt sổ"),
    ("Chú Bình", 52, "Nhập vải", "Học ghi sổ trên máy"),
    ("Sơn", 35, "Cắt rập", "May áo dài cho mẹ"),
    ("Hạnh", 28, "Giao bánh", "Đổi chiếc xe cũ"),
    ("Phúc", 33, "Coi lò", "Học làm bánh mì men tự nhiên"),
    ("Cô Nga", 56, "Trông tiệm", "Thử mẻ bánh mới"),
    ("Khánh", 23, "Bán sách", "Để dành tiền học phí"),
    ("Thu", 29, "Nhận đơn", "Ôn thi tiếng Nhật"),
    ("Dũng", 40, "Đóng sách", "Đóng lại bộ truyện cũ"),
    ("Chị Trinh", 42, "Bán rau", "Góp tiền sửa mái nhà"),
    ("Lợi", 21, "Phụ sạp", "Học lái xe"),
    ("Hà", 34, "Gói hàng", "Đan giỏ đi chợ"),
    ("Tuấn", 30, "Sơ chế", "Để dành mua tủ mát"),
    ("Diệp", 24, "Thu ngân", "Ôn thi kế toán"),
    ("Cô Lý", 55, "Nấu cơm", "May rèm cửa bếp"),
    ("Duy", 32, "Cắt vải", "Góp tiền mua xe máy"),
    ("Oanh", 28, "Soạn hàng", "Học thêm tiếng Anh"),
    ("Ngọc", 27, "Thêu tay", "Thêu khăn cho bà"),
]


def alley(large=False):
    data = [
        ("rice_shop", "Quán cơm", 2, 5),
        ("rooms", "Dãy trọ", 6, 7),
        ("market", "Chợ đầu hẻm", 1, 4),
    ]
    if large:
        data += [
            ("tailor", "Tiệm may", 3, 4),
            ("bakery", "Lò bánh", 2, 7),
            ("bookshop", "Hiệu sách", 2, 6),
            ("courtyard", "Nhà sân chung", 8, 3),
            ("apartment", "Chung cư cũ", 8, 9),
        ]
    people, bonds = [], []

    def add(
        pid,
        name,
        age,
        work,
        job,
        goal,
        pursuit,
        start,
        finish,
        day_off,
        outfit,
        uniform,
        home="rooms",
        manager=False,
    ):
        people.append(
            {
                "id": pid,
                "name": name,
                "age": age,
                "home": home,
                "work": work,
                "job": job,
                "goal": goal,
                "pursuit": pursuit,
                "start": start * 60,
                "finish": finish * 60,
                "day_off": day_off,
                "cash": 85000,
                "wage": 190000 if manager else 135000,
                "manager": manager,
                "outfit": outfit,
                "uniform": uniform,
            }
        )

    add(
        MAI,
        "Mai",
        30,
        "rice_shop",
        "Đứng quầy",
        "Tìm việc giờ hành chính",
        "study",
        12,
        19,
        6,
        "Áo sơ mi trắng",
        "Tạp dề nâu",
    )
    add(
        VY,
        "Vy",
        26,
        "rice_shop",
        "Tính tiền",
        "Để dành tiền cọc nhà",
        "savings",
        9,
        18,
        5,
        "Áo thun kem",
        "Tạp dề xanh rêu",
    )
    add(
        HUY,
        "Huy",
        32,
        "rice_shop",
        "Soạn cơm",
        "Đóng kệ gỗ cho căn bếp",
        "craft",
        8,
        15,
        1,
        "Áo thun trắng",
        "Tạp dề xanh đậm",
    )
    add(
        SAU,
        "Cô Sáu",
        53,
        "market",
        "Bán trái cây",
        "Để dành tiền sửa sạp",
        "savings",
        8,
        16,
        0,
        "Áo hoa nâu",
        "Túi đeo chéo",
    )
    add(
        MANAGER,
        "Chị Lan",
        39,
        "rice_shop",
        "Quản lý quán",
        "Học kế toán buổi tối",
        "study",
        8,
        20,
        6,
        "Áo sơ mi xanh",
        "Tạp dề đen",
        manager=True,
    )
    add(
        TAILOR,
        "Minh",
        28,
        "market",
        "Giao hàng",
        "Sửa lại chiếc xe đạp",
        "craft",
        9,
        17,
        3,
        "Áo thun xám",
        "Áo khoác mỏng",
    )

    def pair(a, b, kind, own, other, back=None):
        for first, second, x, y in [
            (a, b, own, other),
            (b, a, *(back or (other, own))),
        ]:
            bonds.append(
                {"actor": first, "target": second, "kind": kind, "own": x, "other": y}
            )

    pair(MAI, VY, "family", "chị", "em")
    pair(MAI, HUY, "colleague", "em", "anh")
    pair(VY, HUY, "colleague", "em", "anh")
    pair(HUY, SAU, "neighbor", "con", "cô")
    pair(MANAGER, HUY, "colleague", "chị", "em")
    pair(MANAGER, SAU, "friend", "em", "chị")
    pair(HUY, TAILOR, "friend", "anh", "em")
    if large:
        for i, (name, age, job, goal) in enumerate(NEIGHBORS):
            number = f"resident_{i + 6:02}"
            add(
                number,
                name,
                age,
                ["tailor", "bakery", "bookshop", "market", "rice_shop", "tailor"][
                    i // 3
                ],
                job,
                goal,
                ["savings", "study", "craft"][i % 3],
                8 + i % 4,
                16 + i % 4,
                i % 7,
                ["Áo thun xanh", "Sơ mi kẻ", "Áo nâu"][i % 3],
                "Thẻ tên",
                HOMES[(i // 2) % 3],
                manager=i % 3 == 1 and i < 12,
            )
            # Explicit local usage for each pair, independent of age and display name.
            kind, own, other = [
                ("friend", "mình", "bạn"),
                ("family", "ba", "con"),
                ("colleague", "em", "anh"),
                ("friend", "tui", "ông"),
                ("family", "anh", "em"),
                ("colleague", "cô", "con"),
                ("neighbor", "con", "cô"),
                ("family", "chị", "em"),
                ("colleague", "anh", "em"),
                ("friend", "tui", "ông"),
                ("family", "con", "mẹ"),
                ("colleague", "chị", "em"),
                ("friend", "tui", "bà"),
                ("family", "em", "anh"),
                ("colleague", "cô", "con"),
                ("neighbor", "con", "cô"),
                ("family", "em", "anh"),
                ("colleague", "em", "chị"),
            ][i]
            pair(
                number,
                people[-2]["id"],
                kind,
                own,
                other,
                ("tui", "ông" if i == 12 else "bà") if own == "tui" else None,
            )

    return Package(
        name="Hẻm Bông Giấy" if not large else "Xóm Chợ Cũ",
        seed=17,
        start_date="2026-07-06",
        meal_price=25000,
        people=people,
        bonds=bonds,
        places=[{"id": i, "name": n, "meals": m, "walk": w} for i, n, m, w in data],
        boards=[{"site": "rice_shop", "audience": "staff", "priority": 20}],
        exchange={
            "worker": MAI,
            "cover": HUY,
            "manager": MANAGER,
            "day": 2,
            "reason": "Có hẹn phỏng vấn trực tuyến ở Đà Nẵng",
        },
        report={"speaker": VY, "listener": MAI, "amount": 5000000},
    )


def studio():
    # A different institution, calendar, workday, family network and board policy.
    cast = [
        ("singer", "Linh", 24, "Tập hát", "Học ký âm", "study", "stage", 10, 18, 6),
        (
            "musician",
            "Bảo",
            30,
            "Đệm đàn",
            "Đóng hộp đựng đàn",
            "craft",
            "stage",
            10,
            18,
            4,
        ),
        (
            "director",
            "Chị Yến",
            44,
            "Quản lý phòng tập",
            "Mua thêm micro",
            "savings",
            "stage",
            9,
            19,
            0,
        ),
        (
            "sibling",
            "Tú",
            22,
            "Chỉnh âm",
            "Để dành tiền học",
            "savings",
            "stage",
            9,
            17,
            0,
        ),
        (
            "maker",
            "Quân",
            32,
            "Làm đạo cụ",
            "Sơn lại phông nền",
            "craft",
            "workshop",
            8,
            16,
            1,
        ),
        (
            "student",
            "An",
            25,
            "May trang phục",
            "Học thiết kế",
            "study",
            "workshop",
            9,
            17,
            3,
        ),
    ]
    bonds = [
        ("singer", "musician", "colleague", "em", "anh"),
        ("musician", "singer", "colleague", "anh", "em"),
        ("singer", "sibling", "family", "chị", "em"),
        ("sibling", "singer", "family", "em", "chị"),
        ("musician", "maker", "friend", "tui", "ông"),
        ("director", "musician", "colleague", "chị", "em"),
    ]
    return Package(
        name="Gánh hát ven sông",
        start_date="2026-09-03",
        seed=32,
        meal_price=20000,
        places=[
            {"id": i, "name": n, "meals": m, "walk": w}
            for i, n, m, w in [
                ("stage", "Phòng tập", 4, 9),
                ("workshop", "Xưởng đạo cụ", 2, 3),
                ("house", "Nhà tập thể", 6, 12),
            ]
        ],
        people=[
            {
                "id": i,
                "name": n,
                "age": a,
                "job": j,
                "goal": g,
                "pursuit": p,
                "work": w,
                "home": "house",
                "start": s * 60,
                "finish": e * 60,
                "day_off": d,
                "cash": 60000,
                "wage": 155000,
                "manager": i == "director",
                "outfit": "Áo sơ mi trắng",
                "uniform": "Thẻ đoàn",
            }
            for i, n, a, j, g, p, w, s, e, d in cast
        ],
        bonds=[
            {"actor": i, "target": t, "kind": k, "own": x, "other": y}
            for i, t, k, x, y in bonds
        ],
        boards=[{"site": "stage", "audience": "managers", "priority": 10}],
        exchange={
            "worker": "singer",
            "cover": "musician",
            "manager": "director",
            "day": 2,
            "reason": "Đưa mẹ đi khám mắt",
        },
    )


def _community_roster(count, homes, works, *, shift_pattern="mixed"):
    names = [
        "Mai", "Vy", "Huy", "Lan", "Minh", "Trang", "Nam", "Ngọc", "Thảo", "Khoa",
        "Tú", "Phương", "Đức", "Hạnh", "Bình", "Linh", "Phúc", "Duy", "Hà", "Sơn",
        "Oanh", "Khánh", "Thu", "Dũng", "Trinh", "Lợi", "Tuấn", "Diệp", "Lý", "Nga",
        "Quân", "Hương", "Bảo", "Nhung", "Tài", "Nhi", "Hiếu", "Yến", "Tâm", "Châu",
        "Khang", "Đạt", "Thư", "Hải", "Vân", "Kiên", "My", "An",
    ]
    pursuits = ("savings", "study", "craft")
    people = []
    for i in range(count):
        home = homes[i % len(homes)]
        work = works[i % len(works)]
        if shift_pattern == "mixed":
            ext = (330, 690) if i % 5 == 1 else (1020, 1380) if i % 5 == 2 else None
        else:
            ext = (960, 1320) if i % 4 == 3 else None
        people.append(
            {
                "id": f"resident_{i + 1:02d}",
                "name": names[i % len(names)] + ("" if i < len(names) else f" {i + 1}"),
                "age": 20 + (i * 3) % 34,
                "home": home,
                "work": work,
                "job": "Ca sáng sớm" if ext and ext[0] < 400 else "Ca tối" if ext else "Nhân viên",
                "goal": "Tự lập và giữ cuộc sống ổn định",
                "pursuit": pursuits[i % 3],
                "outfit": "Áo thun thường ngày",
                "uniform": "Đồng phục làm việc",
                "start": 480 + (i % 4) * 60,
                "finish": 960 + (i % 4) * 60,
                "day_off": i % 7,
                "cash": 95000 + (i % 5) * 40000,
                "wage": 195000 if i < len(works) else 145000,
                "manager": i < len(works),
                **({"extended_shift": list(ext)} if ext else {}),
            }
        )
    bonds = []
    for i in range(count):
        nxt = (i + 1) % count
        prev = (i + 2) % count
        for target, kind in ((nxt, "friend"), (prev, "colleague")):
            if target == i:
                continue
            bonds.append(
                {
                    "actor": f"resident_{i + 1:02d}",
                    "target": f"resident_{target + 1:02d}",
                    "kind": kind,
                    "own": "mình",
                    "other": "bạn",
                }
            )
            bonds.append(
                {
                    "actor": f"resident_{target + 1:02d}",
                    "target": f"resident_{i + 1:02d}",
                    "kind": kind,
                    "own": "mình",
                    "other": "bạn",
                }
            )
    return people, bonds


def extended_alley():
    """30-resident Hẻm Bông Giấy with café affordances, lockable rooms, and night shifts."""
    from .rules import AccessRule, Affordance, NormRule, StateDelta

    places = [
        {
            "id": "cafe",
            "name": "Quán cà phê đầu hẻm",
            "meals": 12,
            "walk": 4,
            "zones": [
                {
                    "id": "front",
                    "name": "Quầy trước",
                    "links": ["patio"],
                    "access": "public",
                    "objects": [
                        {
                            "id": "coffee_bar",
                            "name": "máy pha cà phê",
                            "description": "Máy pha nhỏ còn nóng ấm.",
                            "charges": 30,
                            "affordances": [
                                Affordance(
                                    id="brew_coffee",
                                    label="pha cà phê",
                                    cost=20000,
                                    effect=StateDelta(
                                        energy=12, stress=-4, minutes=3, consume_charge=True
                                    ),
                                    actor_text="pha một ly cà phê sữa đá.",
                                ).model_dump(mode="json")
                            ],
                        }
                    ],
                },
                {"id": "patio", "name": "Hàng hiên", "links": ["front"], "access": "public"},
            ],
        },
        {
            "id": "rooms",
            "name": "Dãy trọ Bông Giấy",
            "meals": 10,
            "walk": 6,
            "zones": [
                {"id": "hall", "name": "Hành lang trọ", "links": ["room_101", "room_102"], "access": "public"},
                {
                    "id": "room_101",
                    "name": "Phòng trọ 101",
                    "links": ["hall"],
                    "access": "public",
                    "privacy": "private",
                    "lockable": True,
                },
                {
                    "id": "room_102",
                    "name": "Phòng trọ 102",
                    "links": ["hall"],
                    "access": "public",
                    "privacy": "private",
                    "lockable": True,
                },
            ],
        },
        {"id": "rice_shop", "name": "Quán cơm", "meals": 14, "walk": 5},
        {"id": "night_mart", "name": "Cửa hàng tiện lợi", "meals": 12, "walk": 5},
        {"id": "bakery", "name": "Lò bánh sớm", "meals": 10, "walk": 6},
        {"id": "market", "name": "Chợ đầu hẻm", "meals": 8, "walk": 4},
        {"id": "courtyard", "name": "Nhà sân chung", "meals": 10, "walk": 3},
        {"id": "apartment", "name": "Chung cư cũ", "meals": 10, "walk": 8},
        {"id": "park", "name": "Công viên nhỏ", "meals": 4, "walk": 7},
    ]
    homes = ["rooms", "courtyard", "apartment"]
    works = ["cafe", "rice_shop", "night_mart", "bakery", "market", "park"]
    people, bonds = _community_roster(30, homes, works, shift_pattern="mixed")
    return Package(
        name="Hẻm Bông Giấy Mở Rộng",
        start_date="2026-12-01",
        seed=21,
        meal_price=28000,
        intimacy_mode="romantic_fade",
        places=places,
        people=people,
        bonds=bonds,
        boards=[{"site": "rice_shop", "audience": "staff", "priority": 10}],
        access_rules=[
            AccessRule(
                id="patio_night",
                name="Giờ yên tĩnh hàng hiên",
                priority=10,
                site="cafe",
                zone="patio",
                access="closed",
                hours=(1380, 1440),
            )
        ],
        norm_rules=[
            NormRule(
                id="quiet_hall",
                name="Giữ yên tĩnh hành lang",
                priority=10,
                site="rooms",
                zone="hall",
                forbid=["toggle_lock"],
                reason="not_lockable",
            )
        ],
    )


def garment_workshop():
    """28-resident workshop & dormitory world with staff-only warehouse rules."""
    places = [
        {"id": "dorm_a", "name": "Khu tập thể A", "meals": 10, "walk": 5},
        {"id": "dorm_b", "name": "Khu tập thể B", "meals": 10, "walk": 6},
        {
            "id": "factory",
            "name": "Xưởng may",
            "meals": 16,
            "walk": 4,
            "zones": [
                {"id": "gate", "name": "Cổng xưởng", "links": ["floor", "office"], "access": "public"},
                {"id": "floor", "name": "Chuyền may", "links": ["gate"], "access": "staff"},
                {
                    "id": "office",
                    "name": "Phòng nghỉ riêng",
                    "links": ["gate"],
                    "access": "public",
                    "privacy": "private",
                    "lockable": True,
                },
            ],
        },
        {"id": "canteen", "name": "Bếp chung", "meals": 20, "walk": 3},
        {"id": "warehouse", "name": "Kho vải", "meals": 4, "walk": 5},
        {"id": "tea_shop", "name": "Quán nước mía", "meals": 8, "walk": 4},
        {"id": "laundry", "name": "Tiệm giặt ủi", "meals": 4, "walk": 6},
        {"id": "bus_stop", "name": "Trạm xe buýt", "meals": 2, "walk": 7},
    ]
    homes = ["dorm_a", "dorm_b"]
    works = ["factory", "canteen", "warehouse", "tea_shop", "laundry", "bus_stop"]
    people, bonds = _community_roster(28, homes, works, shift_pattern="workshop")
    return Package(
        name="Xưởng May & Khu Tập Thể",
        start_date="2026-12-01",
        seed=33,
        meal_price=24000,
        intimacy_mode="romantic_fade",
        places=places,
        people=people,
        bonds=bonds,
        boards=[{"site": "factory", "audience": "staff", "priority": 10}],
    )


def boarding_quarter():
    """48-resident multi-shift neighborhood stress-test world for 30+ day play."""
    places = [
        {"id": f"block_{i}", "name": f"Dãy trọ {i + 1}", "meals": 12, "walk": 3 + (i % 4)}
        for i in range(6)
    ] + [
        {"id": f"shop_{i}", "name": f"Cửa tiệm {i + 1}", "meals": 14, "walk": 2 + (i % 5)}
        for i in range(8)
    ]
    homes = [p["id"] for p in places[:6]]
    works = [p["id"] for p in places[6:]]
    people, bonds = _community_roster(48, homes, works, shift_pattern="mixed")
    return Package(
        name="Khu Trọ Đa Ngành",
        start_date="2026-12-01",
        seed=48,
        meal_price=26000,
        intimacy_mode="romantic_fade",
        places=places,
        people=people,
        bonds=bonds,
        boards=[{"site": "shop_0", "audience": "staff", "priority": 10}],
    )
