"""Opaque local browser sessions. Only digests cross the database boundary."""

import secrets
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import text


def identity(cookie):
    return sha256(cookie.encode()).hexdigest()


def issue(conn):
    cookie = secrets.token_urlsafe(32)
    conn.execute(
        text("INSERT INTO browser_sessions(owner) VALUES(:owner)"),
        {"owner": identity(cookie)},
    )
    return cookie


def active(conn, owner, *, writing=False):
    # Writers hold a shared row lock until commit. A model call never holds this lock.
    query = "SELECT 1 FROM browser_sessions WHERE owner=:owner AND revoked_at IS NULL"
    if writing:
        query += " FOR SHARE"
    return conn.scalar(text(query), {"owner": owner}) == 1


def require(conn, owner, *, writing=False):
    if not active(conn, owner, writing=writing):
        raise HTTPException(401, "session_required")


def revoke(conn, owner):
    """Operator action, never reachable from a resident command."""
    return (
        conn.execute(
            text("""UPDATE browser_sessions SET revoked_at=clock_timestamp()
                WHERE owner=:owner AND revoked_at IS NULL"""),
            {"owner": owner},
        ).rowcount
        == 1
    )
