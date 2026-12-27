"""Regression tests for the v0.1.4 security + correctness pass.

Each test pins a specific fix so it can't silently regress:

* App transport-state wiring (a misplaced attribute once crashed serve()).
* The per-user content-write throttle (RateLimiter + Session.throttled).
* Sysop assignment by configured handle (public boards can't be seized).
* Nightly maintenance is idempotent per day.
* Class skill mastery scales combat output.
* Telnet subnegotiation buffering is bounded (DoS).
"""

from __future__ import annotations

from helpers import FakeTerminal, make_app

from pagerbbs import accounts, config, keys, scheduler
from pagerbbs.doors.lorp import combat, content
from pagerbbs.doors.lorp.model import Operator
from pagerbbs.server import App, RateLimiter
from pagerbbs.session import Session


# -- App wiring ------------------------------------------------------------

def test_app_initializes_transport_state(tmp_path):
    # Regression: `_servers` / `_scheduler_task` were once placed after a
    # `return` inside a method and never actually set on the instance, so
    # serve() crashed with AttributeError. They must exist from construction.
    app = make_app(tmp_path)
    assert app._servers == []
    assert app._scheduler_task is None
    assert isinstance(app.write_limiter, RateLimiter)


# -- content-write throttle ------------------------------------------------

def test_rate_limiter_blocks_after_max_and_keys_independently():
    lim = RateLimiter(max_actions=3, window=100)
    assert lim.allow("u:1")
    assert lim.allow("u:1")
    assert lim.allow("u:1")
    assert not lim.allow("u:1")     # 4th within the window is blocked
    assert lim.allow("u:2")         # a different key has its own budget


async def test_session_throttle_blocks_spam(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        app.write_limiter = RateLimiter(max_actions=2, window=100)
        term = FakeTerminal([keys.ENTER] * 10)  # feed pause() after each block
        s = Session(app, term)
        s.user = {"id": 1, "handle": "neo"}
        assert not await s.throttled("mail")    # 1st write allowed
        assert not await s.throttled("mail")    # 2nd allowed
        assert await s.throttled("mail")        # 3rd blocked
        assert not await s.throttled("board")   # other action independent
    finally:
        await app.db.close()


# -- sysop assignment ------------------------------------------------------

async def test_sysop_handle_grants_only_matching_handle(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        # The first caller is NOT the configured sysop -> no rights.
        uid1 = await accounts.create(app.db, "randocaller", "password1",
                                     sysop_handle="mike")
        u1 = await accounts.get_by_id(app.db, uid1)
        assert u1["is_sysop"] == 0
        # The configured handle gets sysop, case-insensitively, even though
        # it registered second.
        uid2 = await accounts.create(app.db, "Mike", "password2",
                                     sysop_handle="mike")
        u2 = await accounts.get_by_id(app.db, uid2)
        assert u2["is_sysop"] == 1
    finally:
        await app.db.close()


async def test_first_user_is_sysop_when_unconfigured(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        uid1 = await accounts.create(app.db, "firstie", "password1")
        uid2 = await accounts.create(app.db, "second", "password2")
        assert (await accounts.get_by_id(app.db, uid1))["is_sysop"] == 1
        assert (await accounts.get_by_id(app.db, uid2))["is_sysop"] == 0
    finally:
        await app.db.close()


# -- scheduler idempotency -------------------------------------------------

async def test_daily_maintenance_runs_once_per_day(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        ran: list[str] = []

        async def fake_daily(app_, day):
            ran.append(day)

        app.doors.daily_maintenance = fake_daily  # type: ignore[assignment]
        # Use fixed sentinel dates so this can't collide with the real "today"
        # tick that startup_catch_up() already ran during setup().
        await scheduler._run_maintenance(app, "1999-01-01")
        await scheduler._run_maintenance(app, "1999-01-01")  # same day -> skip
        assert ran == ["1999-01-01"]
        await scheduler._run_maintenance(app, "1999-01-02")  # new day runs
        assert ran == ["1999-01-01", "1999-01-02"]
    finally:
        await app.db.close()


# -- combat class skill scaling --------------------------------------------

def _op(cls: str, *, skill_red=0, skill_rf=0, level=5, wt=5, at=5) -> Operator:
    lv = content.LEVELS[level]
    return Operator(id=1, handle="t", level=level, xp=lv["xp"],
                    integrity=lv["max_hp"], max_integrity=lv["max_hp"],
                    weapon_tier=wt, armor_tier=at, class_=cls,
                    skill_red=skill_red, skill_rf=skill_rf)


def test_red_team_payload_scales_with_skill():
    low = combat.eff_payload(_op("R", skill_red=0))
    high = combat.eff_payload(_op("R", skill_red=20))
    plain = combat.eff_payload(_op("P"))          # phreak: no payload bonus
    assert high > low > plain                       # mastery matters, class matters


def test_rf_wizard_harden_scales_with_skill():
    low = combat.eff_harden(_op("F", skill_rf=0))
    high = combat.eff_harden(_op("F", skill_rf=20))
    plain = combat.eff_harden(_op("R"))            # red team: no harden bonus
    assert high > low > plain


# -- telnet subnegotiation bound -------------------------------------------

def test_telnet_subnegotiation_is_bounded():
    from pagerbbs.transport import telnet as t

    class _W:
        def write(self, *_):
            pass

    term = t.TelnetTerminal(None, _W(), "127.0.0.1")  # type: ignore[arg-type]
    # Open a subnegotiation and never terminate it, flooding data bytes.
    term._process(bytes([t.IAC, t.SB, t.OPT_TTYPE]) + b"A" * (t._MAX_SB * 4))
    assert len(term._sb) <= t._MAX_SB
