#!/usr/bin/env python3
"""Generate a sample playthrough transcript (docs/sample-playthrough.txt).

Drives a real Session with a scripted fake terminal (no sockets), then appends a
deterministic combat sample. Run: python3 tools/playthrough.py
"""

from __future__ import annotations

import asyncio
import os
import random
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, PROJ)
sys.path.insert(0, os.path.join(PROJ, "tests"))

from helpers import FakeTerminal, make_app  # noqa: E402
from pagerbbs import keys  # noqa: E402
from pagerbbs.session import Session  # noqa: E402
from pagerbbs.doors.lorp import combat, content  # noqa: E402
from pagerbbs.doors.lorp.model import Operator  # noqa: E402

E = keys.ENTER
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b[78]")


async def screens_transcript() -> str:
    tmp = tempfile.mkdtemp(prefix="lorp-demo-")
    from pathlib import Path
    app = make_app(Path(tmp))
    await app.setup()
    script = [
        "n", "e", "o", E, E,               # handle + confirm register
        "p", "w", "1", "2", E,             # password
        "p", "w", "1", "2", E,             # confirm
        E, E,                               # pauses (welcome, post-login)
        "I", "1", E, "Q",                  # bulletins: read #1, back
        "B", "1", "P",                     # boards -> area 1 -> post
        "h", "i", E, "g", "m", E, ".", E,  # subject "hi", body "gm", end
        E, "1", "Q", "Q", "Q",             # pause, read #1, quit read/area/boards
        "G", "1", "R", E,                  # games -> LORP -> class -> pause
        "S", E,                             # stats
        "G", "Q",                           # grid menu, back
        "N", E,                             # wall of sheep
        "Q", "Q",                           # leave camp, leave games
        "Q",                                # quit main
    ]
    term = FakeTerminal(script)
    await Session(app, term).run()
    await app.db.close()
    return ANSI.sub("", term.text()).replace("\r\n", "\n")


def combat_transcript() -> str:
    rng = random.Random(2026)
    lv = content.LEVELS[5]
    op = Operator(id=1, handle="neo", level=5, xp=lv["xp"],
                  integrity=lv["max_hp"], max_integrity=lv["max_hp"],
                  weapon_tier=6, armor_tier=6, class_="R", creds_hand=0)
    out = ["", "=" * 60, "COMBAT SAMPLE — three Grid runs (Level 5, seeded RNG)",
           "=" * 60]
    for i in range(1, 4):
        op.integrity = op.max_integrity
        res = combat.auto_grid_fight(op, rng)
        out.append(f"\n-- Run {i} vs {res.enemy} --")
        for line in res.log:
            out.append("  " + ANSI.sub("", line.replace("|", "")[2:] if False else
                                       re.sub(r"\|\d\d", "", line)))
        out.append(f"  => {res.outcome.upper()}  (+{res.xp} XP, +{res.creds} creds,"
                   f" -{res.dmg_taken} Integrity)")
    return "\n".join(out)


async def main() -> None:
    text = await screens_transcript()
    text += "\n" + combat_transcript() + "\n"
    dest = os.path.join(PROJ, "docs", "sample-playthrough.txt")
    with open(dest, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"wrote {dest} ({len(text.splitlines())} lines)")
    # print a readable slice
    lines = [ln for ln in text.split("\n")]
    print("\n".join(lines[:46]))


if __name__ == "__main__":
    asyncio.run(main())
