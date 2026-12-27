from helpers import make_app

from pagerbbs import accounts
from pagerbbs.doors.lorp import content
from pagerbbs.doors.lorp import model as m


async def test_operator_crud_and_npc_seed(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        # setup seeds the NPC ghost operators
        assert await m.count_operators(app.db) >= len(content.NPCS)

        uid = await accounts.create(app.db, "neo", "pw12")
        op = await m.create_for_user(app.db, uid, "neo", "R")
        op.xp += 500
        op.creds_hand = 250
        op.weapon_tier = 3
        await m.save(app.db, op)

        got = await m.load_by_user(app.db, uid)
        assert got is not None
        assert got.xp == op.xp
        assert got.creds_hand == 250
        assert got.weapon_tier == 3
        assert got.class_ == "R"

        board = await m.leaderboard(app.db, 30)
        assert any(o.handle == "neo" for o in board)
    finally:
        await app.db.close()


async def test_pubkey_binding(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        uid = await accounts.create(app.db, "trinity", None)  # key-only account
        line = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAITESTKEYDATA comment"
        assert await accounts.add_pubkey(app.db, uid, line) is True
        found = await accounts.find_user_by_pubkey(app.db, line)
        assert found is not None and found["handle"] == "trinity"
        # duplicate rejected
        assert await accounts.add_pubkey(app.db, uid, line) is False
    finally:
        await app.db.close()
