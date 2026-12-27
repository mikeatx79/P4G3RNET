"""CTF Coinflip — a tiny second door that proves the plugin API.

Guess the bit. Keep a streak going; your best streak is saved. Demonstrates that
a door is just a class with ``run(session)`` plus optional persistence via the
shared ``meta`` table — no game-specific plumbing required.
"""

from __future__ import annotations

import random

from .. import keys
from .base import Door


class CoinflipDoor(Door):
    key = "coinflip"
    title = "CTF Coinflip"
    description = "guess the bit, build a streak"

    def _best_key(self, uid: int) -> str:
        return f"coinflip.best.{uid}"

    async def run(self, s) -> None:
        best = int(await s.db.meta_get(self._best_key(s.uid), "0") or 0)
        streak = 0
        await s.cls()
        await s.out("|11═══ CTF COINFLIP ═══|07")
        await s.out(f"|08Best streak: |14{best}|07")
        await s.out("Guess the bit: |14H|07eads (1) or |14T|07ails (0). Q to quit.")
        while True:
            await s.out(f"\r\n|08streak |14{streak}|08  > |07", newline=False)
            k = await s.choose([("H", "Heads (1)"), ("T", "Tails (0)"), ("Q", "Quit")])
            if k in ("Q", keys.ESC, None):
                break
            if k not in ("H", "T"):
                continue
            flip = random.choice(("H", "T"))
            if k == flip:
                streak += 1
                await s.out(f"|10{flip} — correct!|07")
                if streak > best:
                    best = streak
                    await s.db.meta_set(self._best_key(s.uid), str(best))
                    await s.out("|14New best streak!|07")
            else:
                await s.out(f"|12{flip} — wrong. Streak reset.|07")
                streak = 0
        await s.out(f"\r\n|08Final best: |14{best}|07")
        await s.pause()
