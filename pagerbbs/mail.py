"""Inter-user mail data access (``mail`` table)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .db import Database


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


async def send(db: Database, from_id: int | None, to_id: int, subject: str,
               body: str) -> int:
    return await db.execute(
        "INSERT INTO mail (from_id, to_id, subject, body, sent_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (from_id, to_id, subject[:120], body, _now()),
    )


async def inbox(db: Database, user_id: int) -> list[sqlite3.Row]:
    return await db.fetchall(
        "SELECT m.*, u.handle AS from_handle FROM mail m "
        "LEFT JOIN users u ON u.id = m.from_id "
        "WHERE m.to_id = ? ORDER BY m.id DESC",
        (user_id,),
    )


async def unread_count(db: Database, user_id: int) -> int:
    row = await db.fetchone(
        "SELECT COUNT(*) AS n FROM mail WHERE to_id = ? AND read_at IS NULL",
        (user_id,),
    )
    return int(row["n"]) if row else 0


async def get(db: Database, mail_id: int, user_id: int) -> sqlite3.Row | None:
    return await db.fetchone(
        "SELECT m.*, u.handle AS from_handle FROM mail m "
        "LEFT JOIN users u ON u.id = m.from_id "
        "WHERE m.id = ? AND m.to_id = ?",
        (mail_id, user_id),
    )


async def mark_read(db: Database, mail_id: int) -> None:
    await db.execute(
        "UPDATE mail SET read_at = ? WHERE id = ? AND read_at IS NULL",
        (_now(), mail_id),
    )


async def delete(db: Database, mail_id: int, user_id: int) -> None:
    await db.execute(
        "DELETE FROM mail WHERE id = ? AND to_id = ?", (mail_id, user_id)
    )
