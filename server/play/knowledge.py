"""Per-resident episodic memory, polarity tagging, and deterministic belief consolidation."""

import re

from psycopg.types.json import Jsonb
from sqlalchemy import text

from ..memory import terms
from ..store import run

SKIP_KINDS = frozenset(
    {
        "enter",
        "time",
        "leave_zone",
        "enter_zone",
        "look",
        "wait",
        "rest",
        "sleep",
        "draft",
        "thought",
    }
)
PAIR_KINDS = frozenset({"whisper", "read", "sent", "call", "personal", "rumor"})

STOP_WORDS = frozenset(
    {
        "của",
        "cho",
        "với",
        "này",
        "kia",
        "đó",
        "đây",
        "rồi",
        "nha",
        "nhé",
        "thì",
        "mà",
        "là",
        "cái",
        "con",
        "anh",
        "chị",
        "em",
        "bạn",
        "tôi",
        "mình",
        "cô",
        "chú",
        "bác",
        "ơi",
        "và",
        "hay",
        "hoặc",
        "đang",
        "vẫn",
        "cũng",
        "lúc",
        "khi",
        "nơi",
        "từ",
        "đến",
        "lên",
        "xuống",
        "ra",
        "vào",
    }
)

TOPIC_GROUPS = (
    ("sports", ("chụp gôn", "thủ môn", "gác đền", "đá banh", "bóng đá")),
    ("gear", ("găng", "bao tay", "giày", "áo khoác")),
    ("money", ("mượn", "nợ", "vay", "trả tiền", "tiền mặt", "lương", "triệu", "nghìn")),
    ("shift", ("thay ca", "đổi ca", "làm giùm", "vào ca", "tan ca", "lịch trực", "tăng ca")),
    ("job", ("công việc", "đi làm", "tìm việc", "xin việc", "phỏng vấn")),
    ("housing", ("chuyển trọ", "cọc nhà", "dọn nhà", "tiền nhà", "phòng trọ")),
    ("meal", ("ăn trưa", "ăn cơm", "đói bụng", "phần cơm")),
    ("drink", ("cà phê", "uống trà", "nước uống", "rót nước", "ly nước")),
    ("secret", ("bí mật", "giữ kín", "đừng nói", "riêng tư")),
    ("romance", ("hẹn hò", "nắm tay", "yêu", "thích", "hôn", "ôm", "thân mật")),
    ("conflict", ("xin lỗi", "cãi nhau", "áp lực", "đừng ép", "quá lời", "giận")),
    ("health", ("mệt", "căng thẳng", "đau", "ngủ", "nghỉ ngơi", "ốm")),
    ("family", ("ba mẹ", "gia đình", "chị em", "anh em", "về quê")),
    ("schedule", ("mấy giờ", "ngày mai", "hôm qua", "tuần sau", "cuối tuần")),
    ("space", ("khóa cửa", "mở khóa", "phòng nghỉ", "sổ ghi chú", "nhật ký")),
    ("rumor", ("nghe nói", "nghe kể", "tin đồn", "kể lại")),
)

REFUSAL_RE = re.compile(
    r"\b(?:xin phép từ chối|từ chối|không muốn|hông muốn|hổng muốn|đừng|thôi đừng)\b",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(r"\b(?:chưa|không|hông|hổng|chẳng)\b", re.IGNORECASE)
UNCERTAIN_RE = re.compile(r"\b(?:hình như|có lẽ|chắc là|nghe nói|nghe kể)\b", re.IGNORECASE)
COMMIT_RE = re.compile(
    r"\b(?:hứa|đồng ý|nhận lời|chắc chắn sẽ|tôi sẽ|em sẽ|anh sẽ|chị sẽ)\b",
    re.IGNORECASE,
)
REPORT_RE = re.compile(
    r"\b(?:nghe\s+\w+(?:\s+\w+)?\s+nói|nghe kể|hôm qua.{0,45}hứa)\b",
    re.IGNORECASE,
)


def extract_tags(content: str, actors=()) -> list[str]:
    norm = terms(content)
    tags = {
        w for w in norm.split() if len(w) > 2 and w not in STOP_WORDS
    }
    for group, aliases in TOPIC_GROUPS:
        if any(terms(alias) in norm for alias in aliases):
            tags.add(f"topic:{group}")
    for actor in actors:
        if actor:
            tags.add(f"actor:{actor}")
    return sorted(tags)[:32]


def classify_utterance(kind: str, content: str, event: dict) -> tuple[str, str, int]:
    if kind == "decline" or REFUSAL_RE.search(content):
        polarity = "refusal"
    elif COMMIT_RE.search(content) and not NEGATION_RE.search(content):
        polarity = "commitment"
    elif UNCERTAIN_RE.search(content):
        polarity = "uncertain"
    elif NEGATION_RE.search(content):
        polarity = "negated"
    else:
        polarity = "fact"

    if kind == "rumor" or event.get("claim_id") or REPORT_RE.search(content):
        source_kind = "reported_claim"
    elif kind in ("room", "whisper", "read", "sent", "call", "speaker_voice", "personal"):
        source_kind = "firsthand_speech"
    else:
        source_kind = "direct_witness"

    salience = 50
    if kind in ("friendship", "personal", "contact", "loan", "give_item", "rumor"):
        salience += 25
    if polarity in ("commitment", "refusal", "negated") or re.search(r"\d+", content):
        salience += 15
    if kind in ("whisper", "read", "call", "read_object"):
        salience += 10
    return polarity, source_kind, min(95, max(35, salience))


def _privacy_scope(kind: str, listeners: list[str]) -> str:
    if len(listeners) == 1:
        return "self"
    if len(listeners) == 2 and kind in PAIR_KINDS:
        return "pair"
    return "open"


def record_episodes(conn, sid, revision: int, world) -> None:
    """Persist high-signal episodes strictly per perceiving viewer inside the commit tx."""
    rows = []
    for ordinal, (event, audience) in enumerate(world.receipts):
        kind = event["kind"]
        if kind in SKIP_KINDS:
            continue
        summary = (event.get("text") or "").strip()
        if not summary:
            continue
        known_source = world.actor if kind == "speaker_voice" else event.get("source")
        listeners = sorted(set(audience) | ({known_source} if known_source else set()))
        scope = _privacy_scope(kind, listeners)
        actors = sorted(
            {
                a
                for a in (event.get("source"), event.get("target"))
                if a
            }
        )
        polarity, source_kind, salience = classify_utterance(kind, summary, event)
        tags = extract_tags(summary, actors)
        digits = sorted(set(re.findall(r"\d+", summary)))[:12]
        at_minute = int(event["at"])
        day = at_minute // 1440 + 1
        immediate_speaker = None if kind == "speaker_voice" else event.get("source")
        if event.get("unattributed") or kind == "speaker_voice":
            original_source = None
        else:
            original_source = event.get("original_source", immediate_speaker)
        episode_id = revision * 10000 + ordinal
        for viewer in audience:
            rows.append(
                {
                    "sid": sid,
                    "owner": viewer,
                    "episode_id": episode_id,
                    "rev": revision,
                    "day": day,
                    "at_minute": at_minute,
                    "salience": salience,
                    "scope": scope,
                    "allowed": listeners,
                    "actors": actors,
                    "place": event.get("place"),
                    "tags": tags,
                    "source_kind": source_kind,
                    "immediate": immediate_speaker,
                    "origin": original_source,
                    "polarity": polarity,
                    "digits": digits,
                    "summary": summary[:600],
                }
            )
    if rows:
        conn.execute(
            text(
                """INSERT INTO play_episodes(
                    session_id, owner, episode_id, revision, day, at_minute, salience,
                    privacy_scope, allowed_audience, actors, place, topic_tags,
                    source_kind, immediate_speaker, original_source, polarity, digits, summary
                ) VALUES (
                    :sid, :owner, :episode_id, :rev, :day, :at_minute, :salience,
                    :scope, :allowed, :actors, :place, :tags,
                    :source_kind, :immediate, :origin, :polarity, :digits, :summary
                )"""
            ),
            rows,
        )


def consolidate_beliefs(world) -> dict[str, dict[str, dict]]:
    """Derive durable per-resident beliefs strictly from that resident's own evidence."""
    beliefs = world.state.setdefault("beliefs", {})
    now = world.state["at"]
    day = world.day
    rumor_pool = world.state.get("rumor_pool", {})
    secret_holders = world.state.get("secret_holders", {})
    loans = world.state.get("loans", {})

    for owner in world.residents:
        bucket = beliefs.setdefault(owner, {})

        # Active loans visible to the two parties involved.
        for loan in loans.values():
            if owner not in (loan["lender"], loan["borrower"]):
                continue
            other = loan["borrower"] if owner == loan["lender"] else loan["lender"]
            key = f"loan:{loan['lender']}:{loan['borrower']}"
            bucket[key] = {
                "subject": other,
                "kind": "loan_balance",
                "polarity": "commitment" if loan["status"] == "active" else loan["status"],
                "confidence": 100,
                "immediate_speaker": other,
                "original_source": other,
                "updated_at": now,
                "day": day,
                "payload": {
                    "status": loan["status"],
                    "principal": loan["principal"],
                    "outstanding": loan["outstanding"],
                    "role": "lender" if owner == loan["lender"] else "borrower",
                },
            }

        # Relationship stances / unresolved friction.
        impressions = world.state.get("impressions", {}).get(owner, {})
        for other, imp in impressions.items():
            if imp.get("until", 0) <= now:
                continue
            key = f"stance:{other}"
            bucket[key] = {
                "subject": other,
                "kind": "relationship_stance",
                "polarity": imp.get("mood", "neutral"),
                "confidence": 90,
                "immediate_speaker": other,
                "original_source": other,
                "updated_at": now,
                "day": day,
                "payload": {"mood": imp.get("mood"), "until": imp.get("until")},
            }

        # Rumor claims grouped by claim_id with strict independent-origin accounting.
        for claim_id, entry in rumor_pool.get(owner, {}).items():
            known_origins = sorted(set(entry.get("known_origins", [])))
            immediate = entry.get("immediate_speakers", [])
            key = f"rumor:{claim_id}"
            bucket[key] = {
                "subject": entry.get("subject", claim_id),
                "kind": "rumor_claim",
                "polarity": "uncertain" if not known_origins else "reported",
                "confidence": min(90, 40 + 25 * len(known_origins)),
                "immediate_speaker": immediate[-1] if immediate else None,
                "original_source": known_origins[0] if len(known_origins) == 1 else None,
                "updated_at": now,
                "day": day,
                "payload": {
                    "claim_id": claim_id,
                    "text": entry.get("text", ""),
                    "immediate_speakers": immediate,
                    "known_origins": known_origins,
                    "unknown_origin_count": int(entry.get("unknown_origin_count", 0)),
                    "independent_origins": len(known_origins),
                },
            }

        # Held secrets (only for residents who actually hold the secret).
        for secret in getattr(world.spec, "secrets", ()):
            holders = set(secret_holders.get(secret.id, secret.holders))
            if owner not in holders:
                continue
            key = f"secret:{secret.id}"
            bucket[key] = {
                "subject": secret.owner,
                "kind": "secret_held",
                "polarity": "protected",
                "confidence": 100,
                "immediate_speaker": secret.owner,
                "original_source": secret.owner,
                "updated_at": now,
                "day": day,
                "payload": {"secret_id": secret.id, "stakes": secret.stakes},
            }
    return beliefs


def sync_beliefs(conn, sid, world) -> None:
    """Upsert consolidated per-resident beliefs inside the active commit transaction."""
    beliefs = consolidate_beliefs(world)
    rows = []
    for owner, bucket in beliefs.items():
        for belief_key, b in bucket.items():
            rows.append(
                {
                    "sid": sid,
                    "owner": owner,
                    "key": belief_key,
                    "subject": b["subject"],
                    "kind": b["kind"],
                    "polarity": b["polarity"],
                    "confidence": b["confidence"],
                    "immediate": b["immediate_speaker"],
                    "origin": b["original_source"],
                    "updated_at": b["updated_at"],
                    "day": b["day"],
                    "payload": Jsonb(b["payload"]),
                }
            )
    if rows:
        conn.execute(
            text(
                """INSERT INTO play_beliefs(
                    session_id, owner, belief_key, subject, kind, polarity,
                    confidence, immediate_speaker, original_source, updated_at, day, payload
                ) VALUES (
                    :sid, :owner, :key, :subject, :kind, :polarity,
                    :confidence, :immediate, :origin, :updated_at, :day, :payload
                )
                ON CONFLICT (session_id, owner, belief_key) DO UPDATE SET
                    subject = EXCLUDED.subject,
                    kind = EXCLUDED.kind,
                    polarity = EXCLUDED.polarity,
                    confidence = EXCLUDED.confidence,
                    immediate_speaker = EXCLUDED.immediate_speaker,
                    original_source = EXCLUDED.original_source,
                    updated_at = EXCLUDED.updated_at,
                    day = EXCLUDED.day,
                    payload = EXCLUDED.payload"""
            ),
            rows,
        )


def retrieve_episodes(conn, sid, world, choice, *, limit: int = 12) -> list[dict]:
    """Filter strictly by viewer, allowed_audience and privacy_scope before ranking."""
    speaker = choice["speaker"]
    listener = choice["listener"]
    is_public = choice.get("public", choice["channel"] == "room")
    query_tags = extract_tags(choice["text"], [listener])
    rows = (
        run(
            conn,
            """SELECT episode_id, day, at_minute, salience, privacy_scope,
                      source_kind, immediate_speaker, original_source,
                      polarity, digits, summary, topic_tags
               FROM play_episodes
               WHERE session_id = :sid
                 AND owner = :speaker
                 AND allowed_audience @> CAST(:audience AS text[])
                 AND (NOT :public OR privacy_scope = 'open')
               ORDER BY
                 (CASE WHEN topic_tags && CAST(:tags AS text[]) THEN 2 ELSE 0 END) DESC,
                 salience DESC,
                 episode_id DESC
               LIMIT :lim""",
            sid=sid,
            speaker=speaker,
            audience=choice["audience"],
            public=is_public,
            tags=query_tags,
            lim=limit,
        )
        .mappings()
        .all()
    )
    from . import addressing

    raw_items = [
        {**dict(row), "source": row["immediate_speaker"], "text": row["summary"]}
        for row in rows
    ]
    filtered_rows = addressing.history(world, choice, raw_items)
    results = []
    for row in filtered_rows:
        speaker_id = row["immediate_speaker"]
        origin_id = row["original_source"]
        results.append(
            {
                "minute": row["at_minute"],
                "day": row["day"],
                "source": world.people[speaker_id].name
                if speaker_id and speaker_id in world.people
                else "Giọng qua loa",
                "from_listener": speaker_id == listener,
                "to": world.people[listener].name if listener in world.people else None,
                "channel": row["source_kind"],
                "polarity": row["polarity"],
                "original_source": world.people[origin_id].name
                if origin_id and origin_id in world.people
                else None,
                "text": row["summary"],
            }
        )
    return results
