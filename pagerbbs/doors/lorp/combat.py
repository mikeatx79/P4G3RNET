"""L.O.R.P. combat model.

Pure functions (no session), so the same math drives interactive play, the
"auto-run all" grid button, offline PvP, and the nightly NPC simulation.

Model (from the design):
    hit  = max(1, round((payload - target_harden) * rand(0.85..1.15)))
    a "power move" doubles the hit (a free gamble each round)
    the boss's "Flaming Deauth" doubles its return hit at 1/4 chance

Tuned so a same-level grid mob dies in ~2-4 player hits and deals ~10-20% of
the player's max Integrity per hit — a full day's runs resolve in seconds.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from . import content
from .model import Operator


def eff_payload(op: Operator) -> int:
    p = op.payload
    if op.class_ == "R":  # Red Team: raw payload, scaling with skill mastery
        p = int(p * (1.10 + 0.01 * op.skill_red))
    return p


def eff_harden(op: Operator) -> int:
    h = op.harden
    if op.class_ == "F":  # RF-Wizard: shields, scaling with skill mastery
        h = int(h * (1.10 + 0.01 * op.skill_rf))
    return h


def _dmg(payload: int, harden: int, rng: random.Random) -> int:
    return max(1, round((payload - harden) * rng.uniform(0.85, 1.15)))


def pick_enemy(level: int, rng: random.Random | None = None) -> dict:
    rng = rng or random
    name, hp, payload, xp, creds = rng.choice(content.enemies_for(level))
    return {"name": name, "hp": hp, "payload": payload, "xp": xp, "creds": creds}


@dataclass
class FightResult:
    enemy: str
    outcome: str            # "win" | "dead" | "flee"
    xp: int = 0
    creds: int = 0
    dmg_taken: int = 0
    log: list[str] = None   # type: ignore

    def __post_init__(self) -> None:
        if self.log is None:
            self.log = []


def auto_grid_fight(op: Operator, rng: random.Random | None = None) -> FightResult:
    """Resolve one Grid run automatically. Mutates ``op.integrity`` for damage.
    Does NOT apply xp/creds — the caller applies them so it can also handle
    level-ups, banking, and news.
    """
    rng = rng or random
    e = pick_enemy(op.level, rng)
    res = FightResult(enemy=e["name"], outcome="win")
    pl, ph = eff_payload(op), eff_harden(op)
    ehp = e["hp"]
    start_hp = op.integrity
    flee_floor = max(1, int(op.max_integrity * 0.15))

    for _ in range(50):
        if ehp <= 0:
            break
        # flee if we're about to die
        if op.integrity <= flee_floor:
            if rng.random() < 0.70:
                res.outcome = "flee"
                res.dmg_taken = start_hp - op.integrity
                res.log.append(f"|08You bail out on the {e['name']}.")
                return res
        power = rng.random() < 0.5
        hit = _dmg(pl, 0, rng)
        if power:
            hit *= 2
        ehp -= hit
        res.log.append(
            f"|07You hit |15{e['name']}|07 for |14{hit}|07"
            + (" |12(power!)" if power else "")
        )
        if ehp <= 0:
            break
        back = _dmg(e["payload"], ph, rng)
        op.integrity -= back
        res.log.append(f"|08{e['name']} hits you for |12{back}")
        if op.integrity <= 0:
            op.integrity = 0
            res.outcome = "dead"
            res.dmg_taken = start_hp
            return res

    res.dmg_taken = start_hp - op.integrity
    if res.outcome == "win":
        res.xp = e["xp"]
        res.creds = e["creds"]
        res.log.append(
            f"|10You cracked the {e['name']}! +{e['xp']} XP, +{e['creds']} creds"
        )
    return res


def simulate_duel(a: Operator, b: Operator,
                  rng: random.Random | None = None) -> dict:
    """Simulate a PvP duel between two operators (does not mutate them).

    Returns {"winner": Operator, "loser": Operator, "creds": int, "rounds": int}.
    creds = what the winner takes from the loser's on-hand creds.
    """
    rng = rng or random
    a_hp, b_hp = max(1, a.integrity), max(1, b.max_integrity if b.is_npc else b.integrity)
    ap, ah = eff_payload(a), eff_harden(a)
    bp, bh = eff_payload(b), eff_harden(b)
    rounds = 0
    while a_hp > 0 and b_hp > 0 and rounds < 60:
        rounds += 1
        b_hp -= _dmg(ap, bh, rng) * (2 if rng.random() < 0.4 else 1)
        if b_hp <= 0:
            break
        a_hp -= _dmg(bp, ah, rng) * (2 if rng.random() < 0.4 else 1)
    if b_hp <= 0 and a_hp > 0:
        winner, loser = a, b
    elif a_hp <= 0 and b_hp > 0:
        winner, loser = b, a
    else:  # timeout -> higher remaining hp fraction wins
        winner, loser = (a, b) if a_hp >= b_hp else (b, a)
    creds = max(0, loser.creds_hand // 2)
    return {"winner": winner, "loser": loser, "creds": creds, "rounds": rounds}


def boss_return_hit(player_harden: int, rng: random.Random | None = None) -> tuple[int, str]:
    """One boss counter-attack. Returns (damage, attack_name)."""
    rng = rng or random
    idx = rng.randrange(len(content.BOSS["attacks"]))
    name = content.BOSS["attacks"][idx]
    dmg = _dmg(content.BOSS["payload"], player_harden, rng)
    if idx == content.BOSS["flaming_index"]:
        dmg *= 2
    return dmg, name
