"""The BBS network directory — other Pager BBSes users can "travel" to.

Each board is independent, but a shared directory lets a user browse known
boards and hop between them (the client already takes a host/port). This is the
lightweight first layer of the "network of Pager BBSes"; deeper federation
(shared door play, message relay) is designed in docs/federation-design.md.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .db import Database


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


async def add(db: Database, name: str, host: str, port: int, description: str,
              added_by: str, ssh_port: int | None = None) -> int | None:
    try:
        return await db.execute(
            "INSERT INTO bbs_directory (name, host, port, ssh_port, description, "
            "added_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name[:60], host[:120], port, ssh_port, description[:160], added_by,
             _now()),
        )
    except sqlite3.IntegrityError:
        return None  # host:port already listed


async def listing(db: Database) -> list[sqlite3.Row]:
    return await db.fetchall("SELECT * FROM bbs_directory ORDER BY name")


async def get(db: Database, entry_id: int) -> sqlite3.Row | None:
    return await db.fetchone("SELECT * FROM bbs_directory WHERE id = ?", (entry_id,))


async def delete(db: Database, entry_id: int) -> None:
    await db.execute("DELETE FROM bbs_directory WHERE id = ?", (entry_id,))


async def count(db: Database) -> int:
    row = await db.fetchone("SELECT COUNT(*) AS n FROM bbs_directory")
    return int(row["n"]) if row else 0


async def seed_self(db: Database, name: str, host: str, port: int,
                    ssh_port: int, description: str) -> None:
    if await count(db):
        return
    await add(db, name, host, port, description, "sysop", ssh_port=ssh_port)
