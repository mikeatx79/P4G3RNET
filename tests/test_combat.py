import random

from pagerbbs.doors.lorp import combat, content
from pagerbbs.doors.lorp.model import Operator


def test_content_tables_consistent():
    assert len(content.WEAPONS) == 12
    assert len(content.ARMOR) == 12
    assert len(content.LEVELS) == 12
    xps = [content.LEVELS[i]["xp"] for i in range(1, 13)]
    assert xps == sorted(xps)  # monotonically increasing
    hps = [content.LEVELS[i]["max_hp"] for i in range(1, 13)]
    assert hps == sorted(hps)


def _op(level=5, wt=5, at=5, cls="R"):
    lv = content.LEVELS[level]
    return Operator(id=1, handle="tester", level=level, xp=lv["xp"],
                    integrity=lv["max_hp"], max_integrity=lv["max_hp"],
                    weapon_tier=wt, armor_tier=at, class_=cls, creds_hand=100)


def test_derived_stats():
    op = _op(5, 5, 5)
    assert op.payload == content.LEVELS[5]["payload"] + content.weapon(5)[2]
    assert op.harden == content.LEVELS[5]["harden"] + content.armor(5)[2]


def test_auto_grid_fight_outcomes():
    rng = random.Random(1234)
    op = _op(5, 6, 6)  # decently geared -> should mostly win
    wins = 0
    for _ in range(20):
        op.integrity = op.max_integrity
        res = combat.auto_grid_fight(op, rng)
        assert res.outcome in ("win", "dead", "flee")
        assert res.enemy
        if res.outcome == "win":
            assert res.xp > 0 and res.creds > 0
            wins += 1
    assert wins > 0  # a geared L5 should win at least some runs


def test_low_level_can_die():
    rng = random.Random(7)
    # near-death and undergeared: some runs end in death (not always a flee)
    op = _op(6, 1, 1)
    died = False
    for _ in range(50):
        op.integrity = 8
        res = combat.auto_grid_fight(op, rng)
        if res.outcome == "dead":
            died = True
            break
    assert died


def test_simulate_duel_returns_participant():
    a = _op(6, 6, 6)
    a.id = 1
    b = _op(6, 5, 5)
    b.id = 2
    res = combat.simulate_duel(a, b, random.Random(3))
    assert res["winner"].id in (1, 2)
    assert res["creds"] >= 0
