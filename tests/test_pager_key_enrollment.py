from dataclasses import replace
from helpers import FakeTerminal, make_app
from pagerbbs import accounts, keys, config
from pagerbbs.session import Session
from pagerbbs.doors.lorp import model


async def test_pager_new_key_six_button_game(tmp_path):
    app = make_app(tmp_path)
    app.config = replace(app.config,
        bbs=replace(app.config.bbs, sysop_handle="reserved"),
        ssh=replace(app.config.ssh, allow_key_registration=True))
    await app.setup()
    try:
        E, B, D = keys.ENTER, keys.ESC, keys.DOWN
        t = FakeTerminal([E, E, E, E, D, D, D, D, E, E, B, B, B, B])
        t.term_type = "P4G3RNET"
        t.set_size(40, 13)
        t.username_hint = "neo"
        t.pubkey_line = "ssh-ed25519 test-key"
        await Session(app, t).run()
        u = await accounts.get_by_handle(app.db, "neo")
        assert u and not u["pw_hash"] and not u["is_sysop"]
        op = await model.load_by_user(app.db, int(u["id"]))
        assert op and op.creds_bank == 100 and op.creds_hand == 0
        assert "Password:" not in t.text()
        assert "\x1b[?9001h" not in t.text()
        assert "MAIN MENU" in t.text()
        assert "Legend of the Red Pineapple" in t.text()
        assert "Green:select Red:back" in t.text()
        for handle, key, expected in (
            ("neo", "test-key", True),
            ("neo", "different-key", False),
            ("reserved", "other-key", False),
        ):
            t = FakeTerminal([])
            t.username_hint = handle
            t.pubkey_line = "ssh-ed25519 " + key
            assert await Session(app, t)._authenticate() == expected
    finally:
        await app.db.close()
