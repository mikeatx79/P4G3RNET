"""End-to-end session test driven by a scripted fake terminal.

Phase 1: a brand-new user registers, enters L.O.R.P., picks a class, and walks
the camp menus (stats, bank deposit, wall of sheep), then logs off.
Phase 2: the same user logs back in with their password.

Combat is exercised separately (test_combat) to keep this test independent of
RNG; here we walk deterministic menus.
"""

import re

from helpers import FakeTerminal, make_app

from pagerbbs import accounts, keys
from pagerbbs.doors.lorp import model as m
from pagerbbs.session import Session

E = keys.ENTER
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b[78]")


def _plain(s: str) -> str:
    return _ANSI.sub("", s)


async def test_register_play_and_relogin(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        # ---- Phase 1: register + play ----
        script1 = [
            "n", "e", "o", E,          # handle
            E,                          # confirm "register neo?" (default yes)
            *"pw123456", E,            # password (min 8 chars)
            *"pw123456", E,            # confirm password
            E,                          # pause after "welcome aboard"
            E,                          # pause after post-login
            "G",                        # main menu -> Games
            "1",                        # pick L.O.R.P.
            "R",                        # choose class Red Team
            E,                          # pause after class chosen
            "S", E,                     # Stats + pause
            "B", "D", "Q",             # Bank: deposit all, quit bank
            "N", E,                     # Wall of Sheep + pause
            "Q",                        # leave camp
            "Q",                        # leave games menu
            "Q",                        # quit main menu
        ]
        term = FakeTerminal(script1)
        await Session(app, term).run()
        out = term.text()

        # user + operator were created
        user = await accounts.get_by_handle(app.db, "neo")
        assert user is not None and user["is_sysop"] == 1  # first user is sysop
        op = await m.load_by_user(app.db, int(user["id"]))
        assert op is not None
        assert op.class_ == "R"
        assert op.creds_bank == 100 and op.creds_hand == 0  # deposited all

        # key screens were rendered
        for needle in ("THE CAMP", "OPERATOR", "COLD WALLET", "WALL OF SHEEP",
                       "Red Team"):
            assert needle in out, f"missing {needle!r} in output"

        # ---- Phase 2: re-login with password ----
        script2 = [
            "n", "e", "o", E,          # handle
            *"pw123456", E,            # password
            E,                          # pause after post-login
            "Q",                        # quit
        ]
        term2 = FakeTerminal(script2)
        await Session(app, term2).run()
        out2 = _plain(term2.text())
        assert "Welcome, neo" in out2      # reached post-login greeting
        assert "Incorrect password" not in out2
    finally:
        await app.db.close()


async def test_wrong_password_rejected(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        uid = await accounts.create(app.db, "morpheus", "redpill")
        assert uid > 0
        script = [
            "m", "o", "r", "p", "h", "e", "u", "s", E,   # handle
            "b", "l", "u", "e", E,                          # wrong password
            "b", "l", "u", "e", E,                          # wrong again
            "b", "l", "u", "e", E,                          # wrong again
            "b", "l", "u", "e", E,                          # wrong again -> kicked
        ]
        term = FakeTerminal(script)
        await Session(app, term).run()
        assert "Incorrect password" in term.text()
    finally:
        await app.db.close()
