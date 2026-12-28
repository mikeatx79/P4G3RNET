import socket
from unittest.mock import patch

from helpers import FakeTerminal, make_app
from pagerbbs import accounts, keys
from pagerbbs.doors.lorp import model
from pagerbbs.session import Session


async def test_pager_six_button_game(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    E, B, D = keys.ENTER, keys.ESC, keys.DOWN
    try:
        script = [
            *"neo", E, E, *"pw123456", E, *"pw123456", E, E,
            E,  # Main: Games
            E,  # Games: LORP
            E,  # Class: first class
            E,  # class chosen pause
            D,D,D,D,E,  # Camp: bank
            E,  # Deposit all
            B, B, B, B,  # return through camp, games, main
        ]
        term = FakeTerminal(script)
        term.term_type = "P4G3RNET"
        await Session(app, term).run()
        user = await accounts.get_by_handle(app.db, "neo")
        assert user is not None
        op = await model.load_by_user(app.db, int(user["id"]))
        assert op is not None and op.creds_bank == 100 and op.creds_hand == 0
        assert "Green:select Red:back" in term.text()
    finally:
        await app.db.close()


async def test_pager_help_and_numeric_selector(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        term = FakeTerminal([keys.RIGHT, keys.UP, keys.ENTER])
        term.term_type = "P4G3RNET"
        session = Session(app, term)
        assert await session.number_choice("Amount", -100, 100) == "10"
    finally:
        await app.db.close()

