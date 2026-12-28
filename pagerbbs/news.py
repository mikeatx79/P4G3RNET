"""The daily news bulletin (``news`` table) and one-liners (``oneliners``).

News messages may contain pipe color codes; they are rendered when displayed.
Date labels use *local* time (per the config timezone) so a bulletin dated
"today" matches the player's day, never a UTC-rolled tomorrow.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .db import Database


def local_day(tz: str) -> str:
    try:
        return datetime.now(ZoneInfo(tz)).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


async def add(db: Database, day: str, category: str, message: str) -> int:
    return await db.execute(
        "INSERT INTO news (day, category, message, created_at) VALUES (?, ?, ?, ?)",
        (day, category, message, _now()),
    )


async def for_day(db: Database, day: str) -> list[sqlite3.Row]:
    return await db.fetchall(
        "SELECT * FROM news WHERE day = ? ORDER BY id", (day,)
    )


async def recent_days(db: Database, limit: int = 7) -> list[str]:
    rows = await db.fetchall(
        "SELECT DISTINCT day FROM news ORDER BY day DESC LIMIT ?", (limit,)
    )
    return [r["day"] for r in rows]


async def purge_old(db: Database, keep_days: int = 30) -> None:
    rows = await db.fetchall(
        "SELECT DISTINCT day FROM news ORDER BY day DESC LIMIT ?", (keep_days,)
    )
    if not rows:
        return
    oldest = rows[-1]["day"]
    await db.execute("DELETE FROM news WHERE day < ?", (oldest,))


# -- one-liner wall --------------------------------------------------------

async def add_oneliner(db: Database, user_id: int | None, handle: str,
                       message: str) -> None:
    await db.execute(
        "INSERT INTO oneliners (user_id, handle, message, created_at) "
        "VALUES (?, ?, ?, ?)",
        (user_id, handle, message[:120], _now()),
    )


async def recent_oneliners(db: Database, limit: int = 12) -> list[sqlite3.Row]:
    rows = await db.fetchall(
        "SELECT * FROM oneliners ORDER BY id DESC LIMIT ?", (limit,)
    )
    return list(reversed(rows))


# -- sysop bulletins (static announcements) --------------------------------

async def add_bulletin(db: Database, title: str, body: str,
                       author: str = "sysop") -> int:
    return await db.execute(
        "INSERT INTO bulletins (title, body, author, created_at) "
        "VALUES (?, ?, ?, ?)",
        (title[:80], body, author, _now()),
    )


async def bulletins(db: Database, limit: int = 20) -> list[sqlite3.Row]:
    return await db.fetchall(
        "SELECT * FROM bulletins ORDER BY id DESC LIMIT ?", (limit,)
    )


async def bulletin_count(db: Database) -> int:
    row = await db.fetchone("SELECT COUNT(*) AS n FROM bulletins")
    return int(row["n"]) if row else 0


async def seed_bulletins(db: Database, bbs_name: str) -> None:
    if await bulletin_count(db):
        return
    await add_bulletin(
        db,
        f"Welcome to {bbs_name}!",
        "This is a door-game BBS for the Hak5 WiFi Pineapple Pager.\n"
        "Play L.O.R.P. (Legend of the Red Pineapple) and other games, leave\n"
        "messages on the boards, chat with whoever's online, and climb the\n"
        "leaderboard. Type your daily turns, come back tomorrow. 73!",
    )
