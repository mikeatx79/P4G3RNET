"""The Payload Library — share Hak5 Pager payloads over the BBS.

The classic BBS "file area", reimagined: users publish payloads (text/bash +
DuckyScript, which are small) and others browse, read, and copy/save them. Text
lives in the DB, so there are no binary uploads and nothing is executed
server-side. Payloads are user-submitted CODE — the UI always warns readers to
review before running.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .db import Database

# Mirror the official Hak5 payload categories, plus general.
CATEGORIES = ["recon", "exfiltration", "interception", "prank",
              "remote-access", "general"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


async def publish(db: Database, user_id: int | None, handle: str, name: str,
                  category: str, description: str, body: str) -> int:
    if category not in CATEGORIES:
        category = "general"
    return await db.execute(
        "INSERT INTO payloads (user_id, handle, name, category, description, "
        "body, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, handle, name[:60], category, description[:120], body, _now()),
    )


async def by_category(db: Database, category: str, limit: int = 50
                      ) -> list[sqlite3.Row]:
    return await db.fetchall(
        "SELECT * FROM payloads WHERE category = ? ORDER BY id DESC LIMIT ?",
        (category, limit),
    )


async def recent(db: Database, limit: int = 50) -> list[sqlite3.Row]:
    return await db.fetchall(
        "SELECT * FROM payloads ORDER BY id DESC LIMIT ?", (limit,)
    )


async def get(db: Database, payload_id: int) -> sqlite3.Row | None:
    return await db.fetchone("SELECT * FROM payloads WHERE id = ?", (payload_id,))


async def bump_download(db: Database, payload_id: int) -> None:
    await db.execute(
        "UPDATE payloads SET downloads = downloads + 1 WHERE id = ?",
        (payload_id,),
    )


async def delete(db: Database, payload_id: int) -> None:
    await db.execute("DELETE FROM payloads WHERE id = ?", (payload_id,))


async def count(db: Database) -> int:
    row = await db.fetchone("SELECT COUNT(*) AS n FROM payloads")
    return int(row["n"]) if row else 0


SAMPLE = (
    "#!/bin/bash\n"
    "# Title: Hello Pager\n"
    "# Description: Minimal example payload — blinks the LED and logs.\n"
    "# Author: sysop\n"
    "# Version: 1.0\n"
    "# Category: general\n"
    "LOG green \"Hello from the Payload Library!\"\n"
    "LED G\n"
    "VIBRATE 1\n"
)


async def seed_sample(db: Database) -> None:
    if await count(db):
        return
    await publish(db, None, "sysop", "Hello Pager", "general",
                  "Minimal example payload to show the library works.", SAMPLE)
