from helpers import make_app

from pagerbbs import accounts, boards, news


async def test_boards_seed_post_read(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        areas = await boards.areas(app.db)
        assert len(areas) == len(boards.DEFAULT_AREAS)

        uid = await accounts.create(app.db, "neo", "pw12")
        gen = areas[0]
        mid = await boards.post(app.db, gen["id"], uid, "neo", "Hello",
                                "first post\nsecond line")
        assert mid > 0
        assert await boards.count(app.db, gen["id"]) == 1

        msgs = await boards.messages(app.db, gen["id"])
        assert msgs[0]["subject"] == "Hello"
        assert "second line" in msgs[0]["body"]

        # a reply keeps the thread link
        rid = await boards.post(app.db, gen["id"], uid, "neo", "Re: Hello",
                                "reply body", reply_to=mid)
        r = await boards.message(app.db, rid)
        assert r["reply_to"] == mid
    finally:
        await app.db.close()


async def test_bulletins_seeded(tmp_path):
    app = make_app(tmp_path)
    await app.setup()
    try:
        assert await news.bulletin_count(app.db) >= 1
        b = (await news.bulletins(app.db))[0]
        assert "Welcome" in b["title"]
    finally:
        await app.db.close()
