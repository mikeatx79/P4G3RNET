"""Legend of the Red Pineapple — the door itself.

Camp hub -> the Grid (PvE), the Dojo (rank up), Gear/Hardening shops, the Cold
Wallet (bank), the Repair Bench, Pwn (PvP), the Lounge (romance), DJ dB, Modules,
Stats and the Wall of Sheep. Per-player daily reset is lazy; the world advances
in :meth:`daily_maintenance` (NPC simulation + news).
"""

from __future__ import annotations

import logging
import random
from importlib import resources

from ... import keys, news
from ..base import Door
from . import combat, content
from . import model as m
from .model import Operator

log = logging.getLogger(__name__)


def _hit(payload: int, harden: int) -> int:
    return max(1, round((payload - harden) * random.uniform(0.85, 1.15)))


class LorpDoor(Door):
    key = "lorp"
    title = "L.O.R.P."
    description = "Legend of the Red Pineapple — turn-based RPG"

    # -- setup / maintenance ----------------------------------------------

    async def setup(self, app) -> None:
        schema = resources.files("pagerbbs.doors.lorp").joinpath(
            "schema.sql"
        ).read_text(encoding="utf-8")
        await app.db.apply_schema(schema)
        # Seed NPC ghost operators once.
        if await m.count_operators(app.db) == 0:
            for handle, cls, personality, _pace in content.NPCS:
                await m.create_npc(app.db, handle, cls, personality, level=1, xp=0)
            log.info("L.O.R.P.: seeded %d NPC operators", len(content.NPCS))

    def _tz(self, app) -> str:
        return app.config.maintenance.timezone

    async def daily_maintenance(self, app, day: str) -> None:
        """Advance the NPC world one day and publish the Wall of Sheep."""
        rng = random.Random()
        npcs = await m.all_npcs(app.db)
        pace_by_handle = {h: p for h, _c, _p, p in content.NPCS}
        lines: list[str] = []

        for npc in npcs:
            # revive if it died yesterday
            if not npc.alive:
                npc.alive = 1
                npc.integrity = npc.max_integrity
            # XP gain paced to cross ~a level every few days
            pace = pace_by_handle.get(npc.handle, 0.8)
            if npc.level < content.MAX_LEVEL:
                start = content.LEVELS[npc.level]["xp"]
                nxt = content.LEVELS[npc.level + 1]["xp"]
                step = max(1, int((nxt - start) / rng.uniform(2.0, 4.0) * pace))
                npc.xp += step
                # auto-buy gear as bankroll allows
                npc.creds_bank += npc.level * 500
                while (npc.weapon_tier < content.MAX_LEVEL
                       and npc.creds_bank >= content.weapon(npc.weapon_tier + 1)[1]):
                    npc.creds_bank -= content.weapon(npc.weapon_tier + 1)[1]
                    npc.weapon_tier += 1
                while (npc.armor_tier < content.MAX_LEVEL
                       and npc.creds_bank >= content.armor(npc.armor_tier + 1)[1]):
                    npc.creds_bank -= content.armor(npc.armor_tier + 1)[1]
                    npc.armor_tier += 1
                # rank up?
                while npc.level < content.MAX_LEVEL and npc.xp >= content.LEVELS[npc.level + 1]["xp"]:
                    npc.level += 1
                    lv = content.LEVELS[npc.level]
                    npc.max_integrity = lv["max_hp"]
                    npc.integrity = lv["max_hp"]
                    tmpl = content.NEWS_RIVAL if npc.personality == "rival" else content.NEWS_LEVEL
                    lines.append(rng.choice(tmpl).format(a=npc.handle, n=npc.level))
            else:
                # level 12 NPCs occasionally take a crack at the boss
                if rng.random() < 0.15:
                    if rng.random() < 0.35:
                        npc.boss_kills += 1
                        lines.append(content.NEWS_BOSS[0].format(a=npc.handle))
            # sometimes a ghost dies on the grid
            if rng.random() < 0.20:
                foe = combat.pick_enemy(npc.level, rng)
                lines.append(rng.choice(content.NEWS_DEATH).format(a=npc.handle, b=foe["name"]))
                npc.alive = 0
            await m.save(app.db, npc)

        # NPC-on-player offline pwns: hit a couple of random human operators
        humans = await app.db.fetchall(
            "SELECT * FROM lorp_operators WHERE is_npc = 0 AND alive = 1"
        )
        alive_npcs = [n for n in npcs if n.alive]
        for hrow in humans:
            if alive_npcs and rng.random() < 0.5:
                attacker = rng.choice(alive_npcs)
                victim = m._from_row(hrow)
                stolen = max(0, victim.creds_hand // 3)
                if stolen > 0 or rng.random() < 0.3:
                    victim.creds_hand = max(0, victim.creds_hand - stolen)
                    victim.offline_note = (
                        f"While you were away, |12{attacker.handle}|07 pwned you "
                        f"for |14{stolen}|07 creds."
                    )
                    await m.save(app.db, victim)
                    lines.append(
                        rng.choice(content.NEWS_PVP).format(
                            a=attacker.handle, b=victim.handle, n=stolen
                        )
                    )

        # flavor + publish
        lines.append(rng.choice(content.NEWS_FLAVOR))
        rng.shuffle(lines)
        for line in lines[:12]:
            await news.add(app.db, day, "lorp", line)
        log.info("L.O.R.P.: world tick for %s (%d headlines)", day, min(len(lines), 12))

    # -- entry -------------------------------------------------------------

    async def run(self, s) -> None:
        op = await self._ensure_player(s)
        if op is None:
            return
        await self._daily_reset(s, op)
        if op.offline_note:
            await s.out("\r\n|14>> |07" + op.offline_note)
            op.offline_note = None
            await m.save(s.db, op)
            await s.pause()
        await self._camp(s, op)

    async def _ensure_player(self, s) -> Operator | None:
        op = await m.load_by_user(s.db, s.uid)
        if op is not None:
            return op
        await s.cls()
        if s.pager_mode:
            await s.out("|12LEGEND OF THE RED PINEAPPLE")
            await s.out("Choose your operator class.")
        else:
            await s.out("|10Welcome to |12L.O.R.P.|10 — |15Legend of the Red Pineapple|07")
            await s.out("")
            await s.out("You're a fresh operator on |15the Grid|07, out to take down")
            await s.out("|12THE RED PINEAPPLE|07 — a legendary rogue botnet C2.")
            await s.out("")
            await s.out("Choose your |15class|07:")
            for k, (name, desc) in content.CLASSES.items():
                await s.out(f"  |14{k}|07) |15{name:<12} |08{desc}")
            await s.out("")
        cls = "R"
        while True:
            if not s.pager_mode:
                await s.out("|07Class |15[R/F/P]: |07", newline=False)
            k = await s.choose([(key, info[0]) for key, info in content.CLASSES.items()])
            if k in (None, keys.ESC):
                return None
            if k in content.CLASSES:
                cls = k
                break
        op = await m.create_for_user(s.db, s.uid, s.handle, cls)
        await s.out(f"\r\n|10You are now a |15{op.class_name()}|10. Good luck.|07")
        await s.pause()
        return op

    async def _daily_reset(self, s, op: Operator) -> None:
        today = news.local_day(self._tz(s.app))
        if op.last_reset == today:
            return
        # bank interest
        # 10%/day interest, capped so it can't compound to absurd totals.
        op.creds_bank += min(op.creds_bank // 10, 100_000)
        op.grid_left = s.config.game.forest_fights_per_day + op.forks
        op.pwn_left = s.config.game.player_kills_per_day
        op.in_spirits = 0
        op.dj_used = 0
        op.flirt_used = 0
        if not op.alive:
            op.alive = 1
            op.integrity = op.max_integrity
        op.last_reset = today
        await m.save(s.db, op)

    # -- camp hub ----------------------------------------------------------

    async def _camp(self, s, op: Operator) -> None:
        while True:
            if s.term.closed:
                return
            await s.cls()
            nxt = op.next_level_xp
            need = f"{nxt - op.xp:,} to rank" if nxt else "MAX — hunt the Pineapple!"
            if s.pager_mode:
                await s.out("|12L.O.R.P. |15THE CAMP")
                await s.out(f"|15{op.handle} L{op.level} {op.class_name()}")
                await s.out(f"|10HP {op.integrity}/{op.max_integrity} |14XP {op.xp:,}")
                await s.out(f"|14Creds {op.creds_hand:,} |07Bank {op.creds_bank:,}")
                await s.out(f"|11Runs {op.grid_left} Pwns {op.pwn_left}")
            else:
                await s.out(f"|12╔═ |15THE CAMP |12" + "═" * max(0, s.cwidth - 12))
                await s.out(f"|12║ |15{op.handle} |08L{op.level} {op.class_name()}   "
                            f"|10INT {op.integrity}/{op.max_integrity}  "
                            f"|14XP {op.xp:,} |08({need})")
                await s.out(f"|12║ |07creds |14{op.creds_hand:,}|07 hand / "
                            f"|14{op.creds_bank:,}|07 bank   "
                            f"|11runs {op.grid_left} pwns {op.pwn_left} "
                            f"0day {op.zerodays}")
                await s.out("|12╚" + "═" * max(0, s.cwidth - 1))
            opts = [
                ("G", "the Grid", "go wardriving (fight)"),
                ("D", "the Dojo", "beat your mentor to rank up"),
                ("T", "Gear Locker", "buy attack tools"),
                ("H", "Hardening Bench", "buy defense"),
                ("B", "Cold Wallet", "bank your creds"),
                ("R", "Repair Bench", "restore Integrity"),
                ("K", "Pwn", "attack another operator"),
                ("L", "the Lounge", "romance & rapport"),
                ("J", "DJ dB", "gamble to double your bank"),
                ("O", "Modules", "plug-in extras"),
                ("S", "Stats", "your operator sheet"),
                ("N", "Wall of Sheep", "news & leaderboard"),
                ("I", "Field Guide", "how to play and progress"),
                ("Q", "Quit", "back to the BBS"),
            ]
            if not s.pager_mode:
                for k, name, desc in opts:
                    await s.out(f"  |14{k}|07) |15{name:<16} |08{desc}")
                await s.out("|07Command|15: |07", newline=False)
            k = await s.choose([(key, name) for key, name, _ in opts], visible=5)
            if k in ("Q", keys.ESC, None):
                return
            handlers = {
                "G": self._grid, "D": self._dojo, "T": self._gear, "H": self._armor,
                "B": self._bank, "R": self._repair, "K": self._pwn, "L": self._lounge,
                "J": self._dj, "O": self._modules, "S": self._stats, "N": self._wall,
                "I": self._field_guide,
            }
            if k in handlers:
                await handlers[k](s, op)
                await m.save(s.db, op)

    async def _field_guide(self, s, op: Operator) -> None:
        if s.pager_mode:
            pages = [
                ("THE GRID", "Spend daily runs for XP and creds.", "Dojo: fight your mentor to rank up."),
                ("GEAR", "Upgrade attack and defense.", "Bank creds to protect them.", "Repair restores Integrity."),
                ("PWN & LOUNGE", "Challenge rivals with daily turns.", "Build rapport in the Lounge.", "News follows the world."),
                ("SURVIVAL", "Fried? Return tomorrow.", "Daily turns reset each day.", "Red: back. Green: next."),
            ]
            for i, lines in enumerate(pages, 1):
                await s.cls()
                await s.out(f"|12L.O.R.P. FIELD GUIDE {i}/{len(pages)}")
                for line in lines:
                    await s.out(line)
                await s.controls(9006)
                await s.out("|08Red: return    Green: next")
                if await s.read_key() in (None, keys.ESC):
                    break
            return
        await s.cls()
        await s.out("|12LEGEND OF THE RED PINEAPPLE|07 - |15FIELD GUIDE")
        await s.out("")
        await s.out("THE GRID: spend daily runs to gain XP and creds.")
        await s.out("DOJO: fight your mentor when you have enough XP.")
        await s.out("GEAR/HARDENING: improve attack and defense.")
        await s.out("COLD WALLET: bank creds to protect them if fried.")
        await s.out("REPAIR: recover Integrity. Check costs first.")
        await s.out("PWN: challenge other operators with daily turns.")
        await s.out("LOUNGE: build rapport. NEWS: follow the world.")
        await s.out("When fried, return tomorrow. Each day resets turns.")
        await s.out("Red backs out; Green selects. Hold Red for local help.")
        await s.pause("Press Green / any key to return to camp...")

    # -- the Grid (PvE) ----------------------------------------------------

    async def _grid(self, s, op: Operator) -> None:
        if op.level >= content.MAX_LEVEL:
            await self._boss(s, op)
            return
        while True:
            if not op.alive:
                await s.out("|12You're fried for today. Repair or come back tomorrow.|07")
                await s.pause()
                return
            await s.cls()
            await s.out("|11═══ THE GRID ═══|07  runs left: |14" + str(op.grid_left))
            if s.pager_mode:
                await s.out(f"|10HP {op.integrity}/{op.max_integrity} |14XP {op.xp:,}")
                if op.in_spirits:
                    await s.out("|10Caffeinated!")
            else:
                for line in content.GRID_INTRO:
                    await s.out(line)
                await s.out("")
                await s.out("  |14A|07) auto-run ALL remaining   |141|07) single run")
                spirits = "|10 (Caffeinated!)" if op.in_spirits else ""
                await s.out(f"  |14C|07) enter a PINEAPPLE code{spirits}   |14Q|07) back")
                await s.out("|07> |07", newline=False)
            k = await s.choose([("1", "Single run"), ("A", "Auto-run all"), ("C", "Pineapple code"), ("Q", "Back")], visible=4)
            if k in ("Q", keys.ESC, None):
                return
            if k == "C":
                await self._code(s, op)
                continue
            if op.grid_left <= 0:
                await s.out("|08No runs left today.|07")
                await s.pause()
                return
            runs = op.grid_left if k == "A" else 1
            if k not in ("A", "1"):
                continue
            for _ in range(runs):
                if op.grid_left <= 0 or not op.alive:
                    break
                op.grid_left -= 1
                res = combat.auto_grid_fight(op)
                for line in res.log:
                    await s.out(line)
                if res.outcome == "win":
                    op.xp += res.xp
                    op.creds_hand += res.creds
                    if random.random() < 0.25:
                        op.in_spirits = 1
                elif res.outcome == "dead":
                    await self._die(s, op, "the Grid")
                    break
                await s.out("")
            if op.can_rank_up:
                await s.out("|10You have enough XP — visit the Dojo to rank up!|07")
            await m.save(s.db, op)
            await s.pause()

    async def _code(self, s, op: Operator) -> None:
        if not op.in_spirits:
            await s.out("|08You need to be Caffeinated first (win some runs).|07")
            await s.pause()
            return
        await s.out("|08Type PINEAPPLE, then a 4-letter word...|07")
        word = await s.prompt("|15word: |07", maxlen=8)
        if not word:
            return
        word = word.strip().upper()
        if word not in content.CODES:
            await s.out("|08Nothing happens.|07")
            await s.pause()
            return
        effect, desc = content.CODES[word]
        op.in_spirits = 0
        if effect == "grid":
            op.grid_left += 1
        elif effect == "pwn":
            op.pwn_left += 1
        elif effect == "zeroday":
            op.zerodays += 1
        elif effect == "creds":
            op.creds_hand += op.level * 1000
        elif effect == "heal":
            op.integrity = min(op.max_integrity, int(op.integrity * 1.15) + 1)
        elif effect == "rapport":
            if op.integrity < op.max_integrity:
                op.rapport += 1
        elif effect == "brick":
            op.integrity = 1
            await s.out("|12BZZT! Soft-bricked. You limp away at 1 Integrity.|07")
            await s.pause()
            return
        await s.out(f"|10{desc}!|07")
        await s.pause()

    async def _die(self, s, op: Operator, where: str) -> None:
        lost = op.creds_hand
        op.creds_hand = 0
        op.xp = max(0, op.xp - op.xp // 20)
        op.alive = 0
        op.integrity = 0
        await s.out(f"|12*** You were fried on {where}! Lost {lost:,} on-hand creds. ***|07")
        await s.out("|08(Banked creds are safe. You revive tomorrow.)|07")
        await m.save(s.db, op)
        await s.pause()

    # -- the Dojo ----------------------------------------------------------

    async def _dojo(self, s, op: Operator) -> None:
        await s.cls()
        if op.level >= content.MAX_LEVEL:
            await s.out("|10You've maxed the Dojo. Only the Red Pineapple remains.|07")
            await s.pause()
            return
        mentor = content.LEVELS[op.level]["mentor"]
        m_hp = content.LEVELS[op.level]["m_hp"]
        m_pl = content.LEVELS[op.level]["m_pl"]
        await s.out(f"|11═══ THE DOJO ═══|07  your mentor: |15{mentor}")
        if not op.can_rank_up:
            need = op.next_level_xp - op.xp
            await s.out(f"|08{mentor} won't fight you yet. Earn |14{need:,}|08 more XP.|07")
            await s.pause()
            return
        await s.out(f"|10{mentor} steps onto the mat. Beat them to reach "
                    f"Level {op.level + 1}!|07")
        if not await s.confirm("Fight your mentor?", default=True):
            return
        # quick duel: player vs mentor (mentor harden 0)
        pl, ph = combat.eff_payload(op), combat.eff_harden(op)
        ehp = m_hp
        for _ in range(60):
            if ehp <= 0 or op.integrity <= 0:
                break
            power = random.random() < 0.5
            hit = _hit(pl, 0) * (2 if power else 1)
            ehp -= hit
            await s.out(f"|07You strike {mentor} for |14{hit}" + (" |12(power!)" if power else ""))
            if ehp <= 0:
                break
            back = _hit(m_pl, ph)
            op.integrity -= back
            await s.out(f"|08{mentor} hits you for |12{back}")
        if ehp <= 0:
            self._level_up(op)
            await s.out(f"\r\n|10*** You beat {mentor}! Welcome to Level "
                        f"{op.level}. Full heal + a skill point. ***|07")
            day = news.local_day(self._tz(s.app))
            await news.add(s.db, day, "lorp",
                           random.choice(content.NEWS_LEVEL).format(a=op.handle, n=op.level))
        else:
            await s.out(f"\r\n|12{mentor} bested you. Train more and return.|07")
            if op.integrity <= 0:
                await self._die(s, op, "the Dojo")
        await m.save(s.db, op)
        await s.pause()

    def _level_up(self, op: Operator) -> None:
        op.level += 1
        lv = content.LEVELS[op.level]
        op.max_integrity = lv["max_hp"]
        op.integrity = lv["max_hp"]
        if op.class_ == "R":
            op.skill_red = min(content.SKILL_CAP, op.skill_red + 1)
        elif op.class_ == "F":
            op.skill_rf = min(content.SKILL_CAP, op.skill_rf + 1)
        else:
            op.skill_phreak = min(content.SKILL_CAP, op.skill_phreak + 1)

    # -- shops -------------------------------------------------------------

    async def _gear(self, s, op: Operator) -> None:
        await self._shop(s, op, content.WEAPONS, "weapon_tier", "GEAR LOCKER", "payload")

    async def _armor(self, s, op: Operator) -> None:
        await self._shop(s, op, content.ARMOR, "armor_tier", "HARDENING BENCH", "harden")

    async def _shop(self, s, op, table, attr, title, statname) -> None:
        while True:
            await s.cls()
            tier = getattr(op, attr)
            wallet = op.creds_hand + op.creds_bank
            if s.pager_mode:
                await s.out(f"|11{title}")
                await s.out(f"|08Credits: |14{wallet:,}")
                await s.out(f"|08Owned L{tier}: |15{table[tier - 1][0]}")
                await s.out(f"|08{statname.title()}: |15{table[tier - 1][2]}")
                if tier < len(table):
                    name, price, stat = table[tier]
                    await s.out(f"|08Next L{tier + 1}: |15{name}")
                    await s.out(f"|08{statname.title()} {stat}  |14{price:,} creds")
                else:
                    await s.out("|10Top tier owned")
                if tier > 1:
                    await s.out(f"|08Sell for |14{table[tier - 1][1] // 2:,} creds")
                opts = []
                if tier < len(table):
                    opts.append(("N", "Buy next tier"))
                if tier > 1:
                    opts.append(("S", "Sell current"))
                k = await s.choose(opts + [("Q", "Back")], visible=3)
            else:
                await s.out(f"|11═══ {title} ═══|07  wallet: |14{wallet:,}")
                await s.out(f"|08You own: |15{table[tier - 1][0]} |08({statname} {table[tier - 1][2]})")
                await s.out("")
                for i, (name, price, stat) in enumerate(table, 1):
                    mark = "|10<owned" if i <= tier else (
                        "|14 buy" if wallet >= price and i == tier + 1 else "|08")
                    await s.out(f"  |14{i:>2}|07) |15{name:<24} |07{price:>12,} "
                                f"|08{statname} {stat:<5}{mark}")
                await s.out("")
                await s.out("|08Buy the |14next|08 tier |14N|08, |14S|08ell current, |14Q|08uit|07: |07",
                            newline=False)
                k = await s.choose([("N", "Buy next tier"), ("S", "Sell current"), ("Q", "Back")])
            if k in ("Q", keys.ESC, None):
                return
            if k == "N":
                nxt = tier + 1
                if nxt > len(table):
                    await s.out("|10You already own the best.|07")
                    await s.pause()
                    continue
                price = table[nxt - 1][1]
                if self._spend(op, price):
                    setattr(op, attr, nxt)
                    await s.out(f"|10Bought {table[nxt - 1][0]}!|07")
                else:
                    await s.out("|12Not enough creds.|07")
                await m.save(s.db, op)
                await s.pause()
            elif k == "S":
                if tier > 1:
                    refund = table[tier - 1][1] // 2
                    op.creds_hand += refund
                    setattr(op, attr, tier - 1)
                    await s.out(f"|10Sold for {refund:,}.|07")
                    await m.save(s.db, op)
                    await s.pause()

    def _spend(self, op: Operator, amount: int) -> bool:
        if op.creds_hand + op.creds_bank < amount:
            return False
        if op.creds_hand >= amount:
            op.creds_hand -= amount
        else:
            rem = amount - op.creds_hand
            op.creds_hand = 0
            op.creds_bank -= rem
        return True

    # -- bank --------------------------------------------------------------

    async def _bank(self, s, op: Operator) -> None:
        while True:
            await s.cls()
            if s.pager_mode:
                await s.out("|11THE COLD WALLET")
                await s.out(f"|08On hand: |14{op.creds_hand:,}")
                await s.out(f"|08Banked:  |14{op.creds_bank:,}")
                await s.out("|08Interest: 10% per day")
                k = await s.choose([("D", "Deposit all"), ("W", "Withdraw all"),
                                    ("A", "Amount"), ("Q", "Back")], visible=4)
            else:
                await s.out("|11═══ THE COLD WALLET ═══|07  (10%/day interest)")
                await s.out(f"|08On hand: |14{op.creds_hand:,}   |08Banked: |14{op.creds_bank:,}")
                await s.out("")
                await s.out("|14D|07)eposit all   |14W|07)ithdraw all   |14A|07)mount   |14Q|07)uit")
                await s.out("|07> |07", newline=False)
                k = await s.choose([("D", "Deposit all"), ("W", "Withdraw all"), ("A", "Amount"), ("Q", "Back")])
            if k in ("Q", keys.ESC, None):
                return
            if k == "D":
                op.creds_bank += op.creds_hand
                op.creds_hand = 0
            elif k == "W":
                op.creds_hand += op.creds_bank
                op.creds_bank = 0
            elif k == "A":
                if s.pager_mode:
                    await s.cls()
                    await s.out("|11TRANSFER CREDITS")
                    await s.out(f"|08On hand: |14{op.creds_hand:,}")
                    await s.out(f"|08Banked:  |14{op.creds_bank:,}")
                    await s.out("")
                    await s.out("|07Positive: deposit")
                    await s.out("|07Negative: withdraw")
                    label = "|15Transfer amount"
                else:
                    label = "\r\n|15Deposit amount (negative to withdraw): |07"
                amt = await s.number_choice(label, -op.creds_bank, op.creds_hand, maxlen=12)
                try:
                    n = int(amt)
                except (TypeError, ValueError):
                    continue
                if n > 0:
                    n = min(n, op.creds_hand)
                    op.creds_hand -= n
                    op.creds_bank += n
                else:
                    n = min(-n, op.creds_bank)
                    op.creds_bank -= n
                    op.creds_hand += n
            await m.save(s.db, op)

    # -- repair ------------------------------------------------------------

    async def _repair(self, s, op: Operator) -> None:
        await s.cls()
        await s.out("|11═══ THE REPAIR BENCH ═══")
        if not op.alive:
            await s.out("|12You're offline for today. Rest and revive tomorrow.|07")
            await s.pause()
            return
        missing = op.max_integrity - op.integrity
        cost = missing * (op.level + 1)
        await s.out(f"|08Integrity: |10{op.integrity}/{op.max_integrity}")
        if missing <= 0:
            await s.out("|10You're at full Integrity.|07")
        else:
            await s.out(f"|08Full repair costs |14{cost:,}|08 creds.|07")
            if await s.confirm("Repair fully?", default=True):
                if self._spend(op, cost):
                    op.integrity = op.max_integrity
                    await s.out("|10Patched up to full.|07")
                else:
                    await s.out("|12Not enough creds.|07")
        if op.zerodays > 0 and await s.confirm(
            f"Spend 1 zero-day for +5% max Integrity? ({op.zerodays} left)",
            default=False,
        ):
            op.zerodays -= 1
            bump = max(1, op.max_integrity // 20)
            op.max_integrity += bump
            op.integrity += bump
            await s.out(f"|10Max Integrity +{bump}!|07")
        await m.save(s.db, op)
        await s.pause()

    # -- PvP ---------------------------------------------------------------

    async def _pwn(self, s, op: Operator) -> None:
        await s.cls()
        await s.out(f"|11═══ PWN ═══|07  pwns left: |14{op.pwn_left}")
        if op.pwn_left <= 0:
            await s.out("|08No pwns left today.|07")
            await s.pause()
            return
        if not op.alive:
            await s.out("|12You're fried. Repair first.|07")
            await s.pause()
            return
        targets = await m.pvp_targets(s.db, op.id)
        if not targets:
            await s.out("|08No targets available.|07")
            await s.pause()
            return
        if s.pager_mode:
            sel = await s.choose([(str(i), f"{t.handle} L{t.level} " +
                                  ("ghost" if t.is_npc else "human"))
                                  for i, t in enumerate(targets[:12], 1)] +
                                 [("Q", "Back")], visible=7)
        else:
            for i, t in enumerate(targets[:12], 1):
                npc = "|08(ghost)" if t.is_npc else "|10(human)"
                await s.out(f"  |14{i:>2}|07) |15{t.handle:<16} |08L{t.level:<3} {npc}")
            await s.out("")
            sel = await s.prompt("|15Attack which #: |07", maxlen=3)
        if not sel or not sel.isdigit():
            return
        idx = int(sel) - 1
        if not (0 <= idx < len(targets[:12])):
            return
        target = targets[idx]
        op.pwn_left -= 1
        result = combat.simulate_duel(op, target)
        if result["winner"].id == op.id:
            stolen = result["creds"]
            op.creds_hand += stolen
            op.xp += target.level * 100
            target.creds_hand = max(0, target.creds_hand - stolen)
            # Phreak class lives up to "rob the Cold Wallet": skim a slice of the
            # target's BANK too, scaling with Phreak skill.
            if op.class_ == "P" and target.creds_bank > 0:
                pct = 5 + op.skill_phreak
                bank_skim = target.creds_bank * pct // 100
                if bank_skim > 0:
                    target.creds_bank -= bank_skim
                    op.creds_hand += bank_skim
                    stolen += bank_skim
            if not target.is_npc:
                target.offline_note = (
                    f"While you were away, |12{op.handle}|07 pwned you "
                    f"for |14{stolen}|07 creds."
                )
            await m.save(s.db, target)
            await s.out(f"|10You pwned {target.handle} for {stolen:,} creds! "
                        f"+{target.level * 100} XP|07")
            day = news.local_day(self._tz(s.app))
            await news.add(s.db, day, "lorp",
                           random.choice(content.NEWS_PVP).format(
                               a=op.handle, b=target.handle, n=stolen))
        else:
            dmg = _hit(combat.eff_payload(target), combat.eff_harden(op))
            op.integrity = max(0, op.integrity - dmg)
            await s.out(f"|12{target.handle} fought back hard! You took {dmg} damage.|07")
            if op.integrity <= 0:
                await self._die(s, op, "a duel")
        await m.save(s.db, op)
        await s.pause()

    # -- lounge (romance) --------------------------------------------------

    async def _lounge(self, s, op: Operator) -> None:
        await s.cls()
        if s.pager_mode:
            await s.out("|13THE LOUNGE - Pia Colada")
        else:
            await s.out("|13═══ THE LOUNGE ═══|07  Pia Colada mixes a drink...")
        await s.out(f"|08Your Rapport: |13{op.rapport}")
        if op.spouse_name:
            await s.out(f"|10You are paired with |13{op.spouse_name}|10. "
                        f"Forks: {op.forks}")
        if op.flirt_used:
            await s.out("|08You've already made your move today.|07")
            await s.pause()
            return
        if not s.pager_mode:
            await s.out("")
            await s.out("|14F|07) flirt   " + ("|14M|07) propose (Rapport 20+)   "
                        if op.rapport >= 20 and not op.spouse_name else "") + "|14Q|07) quit")
            await s.out("|07> |07", newline=False)
        opts = [("F", "Flirt")]
        if op.rapport >= 20 and not op.spouse_name:
            opts.append(("M", "Propose"))
        k = await s.choose(opts + [("Q", "Back")])
        if k in ("Q", keys.ESC, None):
            return
        if k == "F":
            op.flirt_used = 1
            if random.random() < 0.75:
                op.rapport += 1
                gained = op.level * (op.rapport)
                op.xp += gained
                await s.out(f"|10Pia laughs at your joke. Rapport up! +{gained} XP|07")
            else:
                dmg = max(1, op.max_integrity // 20)
                op.integrity = max(1, op.integrity - dmg)
                await s.out(f"|12She dumps a drink on you. -{dmg} Integrity.|07")
        elif k == "M" and op.rapport >= 20 and not op.spouse_name:
            op.spouse_name = "Pia Colada"
            await s.out("|13Pia pairs her device with yours. You're together! <3|07")
            if random.random() < 0.4:
                op.forks += 1
                await s.out("|10A Fork appears! +1 Grid Run per day.|07")
            day = news.local_day(self._tz(s.app))
            await news.add(s.db, day, "lorp",
                           content.NEWS_MARRY[0].format(a=op.handle, b="Pia Colada"))
        await m.save(s.db, op)
        await s.pause()

    # -- DJ ----------------------------------------------------------------

    async def _dj(self, s, op: Operator) -> None:
        await s.cls()
        await s.out("|13═══ DJ dB ═══")
        if op.dj_used:
            await s.out("|08DJ dB already played your set today.|07")
            await s.pause()
            return
        await s.out("|08(Deposit first — DJ dB doubles your BANK.)|07")
        if not await s.confirm("Ask DJ dB to drop a set?", default=True):
            return
        op.dj_used = 1
        # A real gamble (has a downside), so it isn't free money every day.
        roll = random.random()
        if roll < 0.40:
            op.creds_bank *= 2
            await s.out("|10Somewhere, a packet dropped just right... "
                        "your bank DOUBLED!|07")
        elif roll < 0.80:
            op.creds_bank //= 2
            await s.out("|12The set flopped and the crowd bailed — "
                        "you LOST HALF your bank.|07")
        else:
            await s.out("|08The set was mid. Nothing happens.|07")
        await m.save(s.db, op)
        await s.pause()

    # -- modules -----------------------------------------------------------

    async def _modules(self, s, op: Operator) -> None:
        await s.cls()
        if s.pager_mode:
            await s.out("|11MODULES")
        else:
            await s.out("|11═══ MODULES ═══|07  (Hak5-style plug-ins)")
        await s.out(f"|08zero-days: |14{op.zerodays}")
        if s.pager_mode:
            await s.out("|08Darknet: trade zero-day for gear")
            await s.out("|08Coinflip: double or lose credits")
        else:
            await s.out("")
            await s.out("  |14D|07) The Darknet Market  |08spend a 0-day for a payload buff")
            await s.out("  |14C|07) CTF Coinflip        |08wager creds, double or nothing")
            await s.out("  |14Q|07) back")
            await s.out("|07> |07", newline=False)
        k = await s.choose([("D", "Darknet Market"), ("C", "CTF Coinflip"), ("Q", "Back")])
        if k == "D":
            if op.zerodays <= 0:
                await s.out("|08You have no zero-days.|07")
            elif op.weapon_tier < len(content.WEAPONS):
                op.zerodays -= 1
                op.weapon_tier += 1
                new_gear = content.weapon(op.weapon_tier)[0]
                await s.out(f"|10Darknet score! Your gear jumps to "
                            f"|15{new_gear}|10 — payload up.|07")
            else:
                op.zerodays -= 1
                payout = op.level * 5000
                op.creds_hand += payout
                await s.out(f"|10Top gear already — you fence the 0-day for "
                            f"|14{payout:,}|10 creds.|07")
            await m.save(s.db, op)
            await s.pause()
        elif k == "C":
            amt = await s.number_choice("\r\n|15Wager (from hand): |07", 1, op.creds_hand, maxlen=10)
            try:
                n = int(amt)
            except (TypeError, ValueError):
                return
            if 0 < n <= op.creds_hand:
                if random.random() < 0.5:
                    op.creds_hand += n
                    await s.out(f"|10Heads! You win {n:,}.|07")
                else:
                    op.creds_hand -= n
                    await s.out(f"|12Tails. You lose {n:,}.|07")
                await m.save(s.db, op)
                await s.pause()

    # -- stats -------------------------------------------------------------

    async def _stats(self, s, op: Operator) -> None:
        await s.cls()
        w = content.weapon(op.weapon_tier)
        a = content.armor(op.armor_tier)
        rows = [
            f"Handle    : {op.handle}",
            f"Class     : {op.class_name()}  (skill {op.skill_points}/{content.SKILL_CAP})",
            f"Level     : {op.level}   XP: {op.xp:,}",
            f"Integrity : {op.integrity}/{op.max_integrity}",
            f"Payload   : {op.payload}  (base {content.LEVELS[op.level]['payload']} + {w[0]})",
            f"Hardening : {op.harden}  (base {content.LEVELS[op.level]['harden']} + {a[0]})",
            f"Creds     : {op.creds_hand:,} hand / {op.creds_bank:,} bank",
            f"Zero-days : {op.zerodays}   Rapport: {op.rapport}   Forks: {op.forks}",
            f"Partner   : {op.spouse_name or '(single)'}",
            f"Boss kills: {op.boss_kills}",
        ]
        await s.box(rows, title="OPERATOR", style="double")
        await s.pause()

    # -- wall of sheep + leaderboard --------------------------------------

    async def _wall(self, s, op: Operator) -> None:
        await s.cls()
        day = news.local_day(self._tz(s.app))
        await s.out(f"|11═══ WALL OF SHEEP ═══|07  {day}")
        rows = await news.for_day(s.db, day)
        if not rows:
            await s.out("|08(quiet on the airwaves today)|07")
        for r in rows[:12]:
            await s.out("  " + r["message"])
        await s.out("")
        await s.out("|11─── LEADERBOARD ───")
        board = await m.leaderboard(s.db, 10)
        for i, o in enumerate(board, 1):
            you = "|14<= you" if o.user_id == s.uid else ""
            tag = "|08(ghost)" if o.is_npc else "|10"
            await s.out(f"  |14{i:>2}|07) {tag}{o.handle:<16} |08L{o.level} "
                        f"kills {o.boss_kills} {you}")
        await s.pause()

    # -- boss fight --------------------------------------------------------

    async def _boss(self, s, op: Operator) -> None:
        await s.cls()
        b = content.BOSS
        await s.out("|12╔" + "═" * max(0, s.cwidth - 1))
        await s.out(f"|12║  THE RED PINEAPPLE looms — {b['hp']:,} HP of pure menace.")
        await s.out("|12╚" + "═" * max(0, s.cwidth - 1))
        if not op.alive:
            await s.out("|12You're fried. Repair and return.|07")
            await s.pause()
            return
        if not await s.confirm("Attack THE RED PINEAPPLE?", default=False):
            return
        pl, ph = combat.eff_payload(op), combat.eff_harden(op)
        bhp = b["hp"]
        for _ in range(200):
            if bhp <= 0 or op.integrity <= 0:
                break
            power = random.random() < 0.5
            hit = _hit(pl, b["harden"]) * (2 if power else 1)
            bhp -= hit
            await s.out(f"|07You blast it for |14{hit}|07" + (" |12(power!)" if power else "")
                        + f"   |08[boss {max(0, bhp):,}]")
            if bhp <= 0:
                break
            dmg, atk = combat.boss_return_hit(ph)
            op.integrity -= dmg
            await s.out(f"|12The Pineapple uses {atk} for {dmg}!  |08[you {max(0, op.integrity)}]")
        if bhp <= 0:
            op.boss_kills += 1
            op.xp += 5_000_000
            op.integrity = op.max_integrity
            await s.out("\r\n|10*** YOU SLAYED THE RED PINEAPPLE! The airwaves are "
                        "free... for now. ***|07")
            day = news.local_day(self._tz(s.app))
            await news.add(s.db, day, "lorp", content.NEWS_BOSS[0].format(a=op.handle))
        else:
            await s.out("\r\n|12The Red Pineapple was too strong. You barely escape.|07")
            if op.integrity <= 0:
                await self._die(s, op, "the Red Pineapple")
        await m.save(s.db, op)
        await s.pause()

