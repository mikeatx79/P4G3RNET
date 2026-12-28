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
        assert "1/" in term.text()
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



async def test_lorp_pager_wallet_and_shop_fit(tmp_path):
    import sys
    from pathlib import Path
    from pagerbbs.doors.lorp.game import LorpDoor
    from pagerbbs.doors.lorp.model import Operator
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "client" / "pager"))
    from vt import VT

    class FrameTerminal(FakeTerminal):
        def __init__(self, script):
            super().__init__(script)
            self.term_type = "P4G3RNET"
            self.set_size(40, 13)
            self.frames = []
            self.vt = VT(40, 13)

        async def read_key(self, timeout=None):
            self.vt.feed(bytes(self.output))
            self.output.clear()
            self.frames.append(["".join(c[0] for c in row).rstrip()
                                for row in self.vt.grid])
            return await super().read_key(timeout)

    app = make_app(tmp_path)
    await app.setup()
    try:
        door = LorpDoor()
        op = Operator(handle="QA", creds_hand=345, creds_bank=120,
                      weapon_tier=2, armor_tier=2)
        B, E, D = keys.ESC, keys.ENTER, keys.DOWN
        term = FrameTerminal([D, D, E, B, B])
        await door._bank(Session(app, term), op)
        wallet, transfer = term.frames[0], term.frames[3]
        assert wallet[0] == "THE COLD WALLET"
        assert all(choice in "\n".join(wallet) for choice in
                   ("Deposit all", "Withdraw all", "Amount", "Back"))
        assert transfer[0] == "TRANSFER CREDITS"
        assert "Up/Down: amount" in "\n".join(transfer)
        assert (op.creds_hand, op.creds_bank) == (345, 120)
        for method, title in [(door._gear, "GEAR LOCKER"),
                              (door._armor, "HARDENING BENCH")]:
            term = FrameTerminal([B])
            await method(Session(app, term), op)
            frame = term.frames[0]
            assert frame[0] == title, frame
            assert all(label in "\n".join(frame) for label in
                       ("Credits:", "Owned L2:", "Next L3:", "Buy next tier", "Sell current", "Back"))
        assert op.weapon_tier == op.armor_tier == 2
    finally:
        await app.db.close()
