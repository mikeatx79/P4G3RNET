"""User account data access (built on :class:`pagerbbs.db.Database`).

All SQL for the ``users`` and ``user_keys`` tables lives here. Returns
``sqlite3.Row`` objects (dict-like) so callers use ``row["handle"]``.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from . import auth
from .db import Database

# Re-export so callers can use accounts.validate_handle alongside the DAO.
validate_handle = auth.validate_handle


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


async def get_by_handle(db: Database, handle: str) -> sqlite3.Row | None:
    return await db.fetchone(
        "SELECT * FROM users WHERE handle = ? COLLATE NOCASE", (handle,)
    )


async def get_by_id(db: Database, user_id: int) -> sqlite3.Row | None:
    return await db.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))


async def count(db: Database) -> int:
    row = await db.fetchone("SELECT COUNT(*) AS n FROM users")
    return int(row["n"]) if row else 0


async def get_sysop(db: Database) -> sqlite3.Row | None:
    return await db.fetchone(
        "SELECT * FROM users WHERE is_sysop = 1 ORDER BY id LIMIT 1"
    )


async def recent_callers(db: Database, limit: int = 15) -> list[sqlite3.Row]:
    return await db.fetchall(
        "SELECT handle, last_login, logins, tagline FROM users "
        "WHERE last_login IS NOT NULL ORDER BY last_login DESC LIMIT ?",
        (limit,),
    )


async def create(
    db: Database,
    handle: str,
    password: str | None,
    *,
    charset: str = "utf-8",
    width: int = 80,
    height: int = 24,
    use_color: bool = True,
    sysop_handle: str = "",
) -> int:
    pw_hash, pw_salt = (await auth.hash_password(password)) if password else (None, None)
    # Sysop assignment: if a sysop handle is configured, only that handle gets it
    # (so a public board can't have sysop seized by the first caller). Otherwise
    # the first registered user is sysop (local/dev convenience).
    if sysop_handle:
        is_sysop = 1 if handle.strip().lower() == sysop_handle.strip().lower() else 0
    else:
        is_sysop = 1 if await count(db) == 0 else 0
    return await db.execute(
        "INSERT INTO users (handle, pw_hash, pw_salt, is_sysop, charset, width, "
        "height, use_color, created_at, last_login, logins) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)",
        (handle.strip(), pw_hash, pw_salt, is_sysop, charset, width, height,
         1 if use_color else 0, _now(), None),
    )


async def set_password(db: Database, user_id: int, password: str) -> None:
    pw_hash, pw_salt = await auth.hash_password(password)
    await db.execute(
        "UPDATE users SET pw_hash = ?, pw_salt = ? WHERE id = ?",
        (pw_hash, pw_salt, user_id),
    )


async def verify_login(db: Database, handle: str, password: str) -> sqlite3.Row | None:
    row = await get_by_handle(db, handle)
    if row is None:
        return None
    if await auth.verify_password(password, row["pw_hash"], row["pw_salt"]):
        return row
    return None


async def record_login(db: Database, user_id: int) -> None:
    await db.execute(
        "UPDATE users SET last_login = ?, logins = logins + 1 WHERE id = ?",
        (_now(), user_id),
    )


async def update_prefs(
    db: Database,
    user_id: int,
    *,
    charset: str,
    width: int,
    height: int,
    use_color: bool,
) -> None:
    await db.execute(
        "UPDATE users SET charset = ?, width = ?, height = ?, use_color = ? "
        "WHERE id = ?",
        (charset, width, height, 1 if use_color else 0, user_id),
    )


async def set_tagline(db: Database, user_id: int, tagline: str) -> None:
    await db.execute("UPDATE users SET tagline = ? WHERE id = ?", (tagline, user_id))


# -- SSH public keys -------------------------------------------------------

def _split_pubkey_line(line: str) -> tuple[str, str, str] | None:
    """Parse an OpenSSH public key line into (algo, keydata, comment)."""
    parts = line.strip().split(None, 2)
    if len(parts) < 2:
        return None
    algo, keydata = parts[0], parts[1]
    comment = parts[2] if len(parts) > 2 else ""
    return algo, keydata, comment


async def find_user_by_pubkey(db: Database, line: str) -> sqlite3.Row | None:
    parsed = _split_pubkey_line(line)
    if not parsed:
        return None
    algo, keydata, _ = parsed
    return await db.fetchone(
        "SELECT u.* FROM users u JOIN user_keys k ON k.user_id = u.id "
        "WHERE k.algo = ? AND k.keydata = ?",
        (algo, keydata),
    )


async def add_pubkey(db: Database, user_id: int, line: str) -> bool:
    parsed = _split_pubkey_line(line)
    if not parsed:
        return False
    algo, keydata, comment = parsed
    try:
        await db.execute(
            "INSERT INTO user_keys (user_id, algo, keydata, comment, added_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, algo, keydata, comment, _now()),
        )
        return True
    except sqlite3.IntegrityError:
        return False  # key already registered


async def list_pubkeys(db: Database, user_id: int) -> list[sqlite3.Row]:
    return await db.fetchall(
        "SELECT * FROM user_keys WHERE user_id = ? ORDER BY added_at", (user_id,)
    )


async def enroll_key(db: Database, handle: str, line: str, *, width: int, height: int) -> int | None:
    """Atomically create a non-admin key-only account; never bind existing users."""
    parsed = _split_pubkey_line(line)
    if not parsed or validate_handle(handle):
        return None
    algo, keydata, comment = parsed
    def insert(conn):
        with conn:
            cur = conn.execute(
                "INSERT INTO users (handle, is_sysop, charset, width, height, use_color, created_at, logins) "
                "VALUES (?, 0, 'utf-8', ?, ?, 1, ?, 0)", (handle, width, height, _now()))
            uid = cur.lastrowid
            conn.execute(
                "INSERT INTO user_keys (user_id, algo, keydata, comment, added_at) VALUES (?, ?, ?, ?, ?)",
                (uid, algo, keydata, comment, _now()))
            return uid
    try:
        return await db.transaction(insert)
    except sqlite3.IntegrityError:
        return None
