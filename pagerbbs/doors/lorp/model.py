"""L.O.R.P. operator model and data access.

An :class:`Operator` is one character (a human player or an NPC ghost). Derived
combat stats come from the level curve + equipped gear in ``content``.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, fields
from datetime import datetime, timezone

from ...db import Database
from . import content


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Operator:
    id: int = 0
    user_id: int | None = None
    handle: str = ""
    is_npc: int = 0
    class_: str = "R"          # stored in column "class"
    personality: str | None = None
    level: int = 1
    xp: int = 0
    integrity: int = 30
    max_integrity: int = 30
    weapon_tier: int = 1
    armor_tier: int = 1
    creds_hand: int = 0
    creds_bank: int = 0
    zerodays: int = 0
    rapport: int = 0
    skill_red: int = 0
    skill_rf: int = 0
    skill_phreak: int = 0
    spouse_id: int | None = None
    spouse_name: str | None = None
    forks: int = 0
    in_spirits: int = 0
    grid_left: int = 6
    pwn_left: int = 2
    alive: int = 1
    boss_kills: int = 0
    dj_used: int = 0
    flirt_used: int = 0
    offline_note: str | None = None
    last_reset: str | None = None
    created_at: str = ""
    updated_at: str | None = None

    # -- derived combat stats ---------------------------------------------
    @property
    def payload(self) -> int:
        base = content.LEVELS[min(self.level, content.MAX_LEVEL)]["payload"]
        return base + content.weapon(self.weapon_tier)[2]

    @property
    def harden(self) -> int:
        base = content.LEVELS[min(self.level, content.MAX_LEVEL)]["harden"]
        return base + content.armor(self.armor_tier)[2]

    @property
    def next_level_xp(self) -> int | None:
        if self.level >= content.MAX_LEVEL:
            return None
        return content.LEVELS[self.level + 1]["xp"]

    @property
    def can_rank_up(self) -> bool:
        nx = self.next_level_xp
        return nx is not None and self.xp >= nx

    @property
    def skill_points(self) -> int:
        return {"R": self.skill_red, "F": self.skill_rf, "P": self.skill_phreak}.get(
            self.class_, 0
        )

    def class_name(self) -> str:
        return content.CLASSES.get(self.class_, ("Operator", ""))[0]


_COL_TO_ATTR = {"class": "class_"}
_ATTR_TO_COL = {"class_": "class"}


def _from_row(row: sqlite3.Row) -> Operator:
    data = {}
    for key in row.keys():
        attr = _COL_TO_ATTR.get(key, key)
        data[attr] = row[key]
    valid = {f.name for f in fields(Operator)}
    return Operator(**{k: v for k, v in data.items() if k in valid})


async def load_by_user(db: Database, user_id: int) -> Operator | None:
    row = await db.fetchone(
        "SELECT * FROM lorp_operators WHERE user_id = ?", (user_id,)
    )
    return _from_row(row) if row else None


async def load_by_id(db: Database, op_id: int) -> Operator | None:
    row = await db.fetchone("SELECT * FROM lorp_operators WHERE id = ?", (op_id,))
    return _from_row(row) if row else None


async def load_by_handle(db: Database, handle: str) -> Operator | None:
    row = await db.fetchone(
        "SELECT * FROM lorp_operators WHERE handle = ? COLLATE NOCASE", (handle,)
    )
    return _from_row(row) if row else None


async def create_for_user(db: Database, user_id: int, handle: str,
                          class_: str) -> Operator:
    today = None
    op = Operator(
        user_id=user_id, handle=handle, is_npc=0, class_=class_,
        level=1, xp=0, integrity=30, max_integrity=30,
        weapon_tier=1, armor_tier=1, creds_hand=100, creds_bank=0,
        grid_left=6, pwn_left=2, alive=1, last_reset=today,
        created_at=_now(),
    )
    op.id = await _insert(db, op)
    return op


async def create_npc(db: Database, handle: str, class_: str, personality: str,
                     level: int, xp: int) -> Operator:
    lv = content.LEVELS[min(level, content.MAX_LEVEL)]
    op = Operator(
        user_id=None, handle=handle, is_npc=1, class_=class_, personality=personality,
        level=level, xp=xp, integrity=lv["max_hp"], max_integrity=lv["max_hp"],
        weapon_tier=min(level, 12), armor_tier=min(level, 12),
        creds_hand=0, creds_bank=level * 1000,
        grid_left=6, pwn_left=2, alive=1, created_at=_now(),
    )
    op.id = await _insert(db, op)
    return op


_INSERT_COLS = [
    "user_id", "handle", "is_npc", "class", "personality", "level", "xp",
    "integrity", "max_integrity", "weapon_tier", "armor_tier", "creds_hand",
    "creds_bank", "zerodays", "rapport", "skill_red", "skill_rf", "skill_phreak",
    "spouse_id", "spouse_name", "forks", "in_spirits", "grid_left", "pwn_left",
    "alive", "boss_kills", "dj_used", "flirt_used", "offline_note", "last_reset",
    "created_at", "updated_at",
]


def _values(op: Operator) -> list:
    out = []
    for col in _INSERT_COLS:
        attr = _COL_TO_ATTR.get(col, col)
        out.append(getattr(op, attr))
    return out


async def _insert(db: Database, op: Operator) -> int:
    placeholders = ", ".join("?" for _ in _INSERT_COLS)
    cols = ", ".join(_INSERT_COLS)
    return await db.execute(
        f"INSERT INTO lorp_operators ({cols}) VALUES ({placeholders})", _values(op)
    )


async def save(db: Database, op: Operator) -> None:
    op.updated_at = _now()
    assignments = ", ".join(f"{c} = ?" for c in _INSERT_COLS)
    await db.execute(
        f"UPDATE lorp_operators SET {assignments} WHERE id = ?",
        _values(op) + [op.id],
    )


async def leaderboard(db: Database, limit: int = 15) -> list[Operator]:
    rows = await db.fetchall(
        "SELECT * FROM lorp_operators ORDER BY boss_kills DESC, level DESC, "
        "xp DESC LIMIT ?",
        (limit,),
    )
    return [_from_row(r) for r in rows]


async def pvp_targets(db: Database, exclude_id: int) -> list[Operator]:
    rows = await db.fetchall(
        "SELECT * FROM lorp_operators WHERE id != ? AND alive = 1 "
        "ORDER BY level DESC, xp DESC LIMIT 30",
        (exclude_id,),
    )
    return [_from_row(r) for r in rows]


async def all_npcs(db: Database) -> list[Operator]:
    rows = await db.fetchall("SELECT * FROM lorp_operators WHERE is_npc = 1")
    return [_from_row(r) for r in rows]


async def count_operators(db: Database) -> int:
    row = await db.fetchone("SELECT COUNT(*) AS n FROM lorp_operators")
    return int(row["n"]) if row else 0
