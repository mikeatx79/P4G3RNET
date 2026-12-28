"""SQLite data-access layer for Pager BBS.

sqlite3 is synchronous, so every call is offloaded to a worker thread with
``asyncio.to_thread`` and serialized with an ``asyncio.Lock`` around a single
shared connection. That keeps the event loop unblocked and the connection used
by one thread at a time (sqlite3 connections are not safe for truly concurrent
use).

This is deliberately a *thin* generic layer (execute / fetchone / fetchall /
executemany). Domain queries live in ``accounts.py``, ``mail.py``, ``news.py``,
and the door modules. Keeping all SQL behind this seam is what makes the
documented migration to PostgreSQL (for multi-host scale) mechanical rather
than a rewrite - see ``docs/deployment.md``.
"""

from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path
from typing import Any, Iterable, Sequence


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._conn: sqlite3.Connection | None = None
        self._lock = asyncio.Lock()

    # -- lifecycle ---------------------------------------------------------

    async def connect(self) -> None:
        await asyncio.to_thread(self._connect_sync)

    def _connect_sync(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        # WAL: concurrent readers, single writer; NORMAL sync is durable enough
        # with WAL; busy_timeout avoids SQLITE_BUSY under write contention.
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=5000")
        conn.commit()
        self._conn = conn

    async def close(self) -> None:
        if self._conn is not None:
            await asyncio.to_thread(self._conn.close)
            self._conn = None

    @property
    def _c(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("Database.connect() has not been called")
        return self._conn

    # -- schema ------------------------------------------------------------

    async def apply_schema(self, sql: str) -> None:
        async with self._lock:
            await asyncio.to_thread(self._apply_schema_sync, sql)

    def _apply_schema_sync(self, sql: str) -> None:
        self._c.executescript(sql)
        self._c.commit()

    async def apply_schema_file(self, path: str | Path) -> None:
        text = Path(path).read_text(encoding="utf-8")
        await self.apply_schema(text)

    async def transaction(self, callback):
        """Serialize a callback which owns its SQLite transaction."""
        async with self._lock:
            return await asyncio.to_thread(callback, self._c)

    # -- queries -----------------------------------------------------------

    async def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        """Run a write statement; returns ``lastrowid``."""
        async with self._lock:
            return await asyncio.to_thread(self._execute_sync, sql, params)

    def _execute_sync(self, sql: str, params: Sequence[Any]) -> int:
        cur = self._c.execute(sql, params)
        self._c.commit()
        return int(cur.lastrowid or 0)

    async def executemany(self, sql: str, seq: Iterable[Sequence[Any]]) -> None:
        async with self._lock:
            await asyncio.to_thread(self._executemany_sync, sql, list(seq))

    def _executemany_sync(self, sql: str, seq: list[Sequence[Any]]) -> None:
        self._c.executemany(sql, seq)
        self._c.commit()

    async def fetchone(
        self, sql: str, params: Sequence[Any] = ()
    ) -> sqlite3.Row | None:
        async with self._lock:
            return await asyncio.to_thread(self._fetchone_sync, sql, params)

    def _fetchone_sync(self, sql: str, params: Sequence[Any]) -> sqlite3.Row | None:
        return self._c.execute(sql, params).fetchone()

    async def fetchall(
        self, sql: str, params: Sequence[Any] = ()
    ) -> list[sqlite3.Row]:
        async with self._lock:
            return await asyncio.to_thread(self._fetchall_sync, sql, params)

    def _fetchall_sync(self, sql: str, params: Sequence[Any]) -> list[sqlite3.Row]:
        return self._c.execute(sql, params).fetchall()

    # -- meta key/value helpers -------------------------------------------

    async def meta_get(self, key: str, default: str | None = None) -> str | None:
        row = await self.fetchone("SELECT value FROM meta WHERE key=?", (key,))
        return row["value"] if row else default

    async def meta_set(self, key: str, value: str) -> None:
        await self.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
