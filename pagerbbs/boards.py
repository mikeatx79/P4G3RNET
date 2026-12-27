"""Public message boards (forums): areas and messages.

Areas are seeded once at startup. Messages are flat per area (newest first) with
an optional ``reply_to`` link so a reader can follow a thread; this keeps the UI
tiny-screen friendly while still being a real message base.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .db import Database

DEFAULT_AREAS = [
    ("general", "General Chatter", "Anything goes."),
    ("hacking", "Hak5 & Hacking", "Payloads, wardriving, RF, gear."),
    ("lorp", "L.O.R.P. Strategy", "Tips, brags, and trash talk."),
    ("trade", "For Sale / Trade", "Gear and gadgets."),
    ("feedback", "Feedback to Sysop", "Requests, bugs, ideas."),
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


async def seed_areas(db: Database) -> None:
    row = await db.fetchone("SELECT COUNT(*) AS n FROM message_areas")
    if row and row["n"]:
        return
    for i, (tag, name, desc) in enumerate(DEFAULT_AREAS):
        await db.execute(
            "INSERT INTO message_areas (tag, name, description, sort) "
            "VALUES (?, ?, ?, ?)",
            (tag, name, desc, i),
        )


async def areas(db: Database) -> list[sqlite3.Row]:
    return await db.fetchall("SELECT * FROM message_areas ORDER BY sort, id")


async def area(db: Database, area_id: int) -> sqlite3.Row | None:
    return await db.fetchone("SELECT * FROM message_areas WHERE id = ?", (area_id,))


async def messages(db: Database, area_id: int, limit: int = 50) -> list[sqlite3.Row]:
    return await db.fetchall(
        "SELECT * FROM messages WHERE area_id = ? ORDER BY id DESC LIMIT ?",
        (area_id, limit),
    )


async def message(db: Database, msg_id: int) -> sqlite3.Row | None:
    return await db.fetchone("SELECT * FROM messages WHERE id = ?", (msg_id,))


async def post(db: Database, area_id: int, user_id: int | None, handle: str,
               subject: str, body: str, reply_to: int | None = None) -> int:
    return await db.execute(
        "INSERT INTO messages (area_id, user_id, handle, subject, body, "
        "reply_to, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (area_id, user_id, handle, subject[:80], body, reply_to, _now()),
    )


async def count(db: Database, area_id: int) -> int:
    row = await db.fetchone(
        "SELECT COUNT(*) AS n FROM messages WHERE area_id = ?", (area_id,)
    )
    return int(row["n"]) if row else 0
