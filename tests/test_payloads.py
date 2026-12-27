from helpers import make_app

from pagerbbs import accounts, directory
from pagerbbs import payloads as payloadlib


async def test_payload_publish_view_delete(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        # a sample payload is seeded at startup
        assert await payloadlib.count(app.db) >= 1

        uid = await accounts.create(app.db, "neo", "pw12")
        pid = await payloadlib.publish(
            app.db, uid, "neo", "Deauth Blast", "recon",
            "knocks clients off an AP", "#!/bin/bash\necho pew",
        )
        assert pid > 0

        got = await payloadlib.get(app.db, pid)
        assert got["name"] == "Deauth Blast"
        assert got["category"] == "recon"

        await payloadlib.bump_download(app.db, pid)
        assert (await payloadlib.get(app.db, pid))["downloads"] == 1

        recon = await payloadlib.by_category(app.db, "recon")
        assert any(p["id"] == pid for p in recon)

        # unknown category falls back to general
        pid2 = await payloadlib.publish(app.db, uid, "neo", "x", "bogus", "", "y")
        assert (await payloadlib.get(app.db, pid2))["category"] == "general"

        await payloadlib.delete(app.db, pid)
        assert await payloadlib.get(app.db, pid) is None
    finally:
        await app.db.close()


async def test_directory_add_dedupe(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        rid = await directory.add(app.db, "Glytch's Board", "bbs.example.com",
                                  2323, "test board", "neo")
        assert rid
        # duplicate host:port rejected
        dup = await directory.add(app.db, "dup", "bbs.example.com", 2323, "", "x")
        assert dup is None
        rows = await directory.listing(app.db)
        assert any(r["name"] == "Glytch's Board" for r in rows)
    finally:
        await app.db.close()
