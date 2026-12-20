"""Server-side age verification gate and creator intimacy-mode policy checks."""

from fastapi import HTTPException
from sqlalchemy import text

from ..store import run

IntimacyModes = ("general", "romantic_fade", "adult_explicit")


def is_age_verified(conn, owner: str) -> bool:
    row = conn.scalar(
        text(
            "SELECT age_verified_at IS NOT NULL FROM browser_sessions "
            "WHERE owner=:owner AND revoked_at IS NULL"
        ),
        {"owner": owner},
    )
    return bool(row)


def verify_age(conn, owner: str) -> None:
    updated = run(
        conn,
        """UPDATE browser_sessions
           SET age_verified_at = COALESCE(age_verified_at, clock_timestamp())
           WHERE owner=:owner AND revoked_at IS NULL""",
        owner=owner,
    ).rowcount
    if updated != 1:
        raise HTTPException(401, "session_required")


def assert_adults_only(package) -> None:
    if any(p.age < 18 for p in package.people):
        raise HTTPException(422, "adults_only")


def effective_intimacy_mode(spec, state: dict) -> str:
    return (
        state.get("intimacy_mode")
        or getattr(spec, "intimacy_mode", None)
        or getattr(spec.package, "intimacy_mode", "general")
        or "general"
    )


def creator_ceiling(spec) -> str:
    return (
        getattr(spec, "intimacy_mode", None)
        or getattr(spec.package, "intimacy_mode", "general")
        or "general"
    )


def require_mode_access(conn, owner: str, mode: str) -> None:
    if mode not in IntimacyModes:
        raise HTTPException(422, "invalid_intimacy_mode")
    if mode == "adult_explicit" and not is_age_verified(conn, owner):
        raise HTTPException(403, "age_verification_required")
