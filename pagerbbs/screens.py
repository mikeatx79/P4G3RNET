"""BBS feature screens: games menu, news, mail, who's online, paging,
one-liners, and account settings. Each takes the active :class:`Session`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from . import accounts, boards, directory, keys, mail, news
from . import payloads as payloadlib
from .terminal import strip_pipes

if TYPE_CHECKING:
    from .session import Session


async def games_menu(s: "Session") -> None:
    doors = s.app.doors.list()
    while True:
        await s.cls()
        if s.pager_mode:
            await s.out("|10DOOR GAMES")
            await s.out("|08Choose a game")
        else:
            await s.out("|11═══ |15GAMES |11" + "═" * max(0, s.cwidth - 10))
            await s.out("")
            if not doors:
                await s.out("|08No games installed.|07")
            for i, d in enumerate(doors, 1):
                await s.out(f"  |14{i}|07) |15{d.title:<26} |08{d.description}")
            await s.out("")
            await s.out("  |14Q|07) |15Back to main menu")
            await s.out("")
            await s.out("|07Select a game|15: |07", newline=False)
        k = await s.choose([(str(i), ("Legend of the Red Pineapple" if d.key == "lorp" else d.title)) for i, d in enumerate(doors, 1)] + [("Q", "Back")], visible=6)
        if k is None or k == "Q" or k == keys.ESC:
            return
        if k.isdigit():
            idx = int(k) - 1
            if 0 <= idx < len(doors):
                if s.online:
                    s.app.presence.set_location(s.online, f"Playing {doors[idx].title}")
                try:
                    await doors[idx].run(s)
                except Exception:  # a crashing door must not kill the session
                    import logging
                    logging.getLogger(__name__).exception("door error")
                    await s.out("|12The game crashed. Returning to menu.|07")
                    await s.pause()


async def news_screen(s: "Session") -> None:
    tz = s.config.maintenance.timezone
    days = await news.recent_days(s.db, limit=7)
    if not days:
        await s.cls()
        await s.out("|08The Wall of Sheep is empty. Check back after midnight.|07")
        await s.pause()
        return
    idx = 0
    while True:
        day = days[idx]
        rows = await news.for_day(s.db, day)
        await s.cls()
        await s.out(f"|11═══ |15THE WALL OF SHEEP |08{day} |11"
                    + "═" * max(0, s.cwidth - 26))
        await s.out("")
        if not rows:
            await s.out("|08(quiet that day)|07")
        for r in rows:
            await s.out("  |07" + r["message"])
        await s.out("")
        await s.out("|08[|07N|08]ext day  [|07P|08]rev day  [|07Q|08]uit|07",
                    newline=False)
        k = await s.choose([("N", "Next day"), ("P", "Previous day"), ("Q", "Back")])
        if k in ("Q", keys.ESC, None):
            return
        if k == "N" or k == keys.LEFT:
            idx = min(idx + 1, len(days) - 1)
        elif k == "P" or k == keys.RIGHT:
            idx = max(idx - 1, 0)


async def mail_screen(s: "Session") -> None:
    while True:
        rows = await mail.inbox(s.db, s.uid)
        await s.cls()
        await s.out("|11═══ |15MAIL |11" + "═" * max(0, s.cwidth - 9))
        await s.out("")
        if not rows:
            await s.out("|08Your inbox is empty.|07")
        for i, m in enumerate(rows, 1):
            flag = "|10 " if m["read_at"] else "|14*"
            frm = m["from_handle"] or "system"
            await s.out(f"{flag}|07 |14{i:>2}|07) |15{frm:<16} |07{strip_pipes(m['subject'])[:40]}")
        await s.out("")
        await s.out("|08[|07#|08]read [|07S|08]end [|07C|08]omment-to-sysop "
                    "[|07D|08]elete # [|07Q|08]uit|07", newline=False)
        k = await s.choose([("S", "Send mail"), ("C", "Comment to sysop"), ("D", "Delete mail"), ("Q", "Back")] + [(str(i), strip_pipes(r["subject"])) for i,r in enumerate(rows,1)])
        if k in ("Q", keys.ESC, None):
            return
        if k == "S":
            await _compose_mail(s)
        elif k == "C":
            await _compose_to_sysop(s)
        elif k == "D":
            num = (await s.choose([(str(i), strip_pipes(r["subject"])) for i,r in enumerate(rows,1)] + [("Q", "Cancel")]) if s.pager_mode else await s.prompt("\r\n|15Delete which #: |07", maxlen=4))
            if num and num.isdigit() and 1 <= int(num) <= len(rows):
                await mail.delete(s.db, rows[int(num) - 1]["id"], s.uid)
        elif k and k.isdigit():
            num = k
            # allow multi-digit
            extra = await s.prompt("", maxlen=4, initial=num) if len(rows) > 9 and not s.pager_mode else num
            if extra and extra.isdigit() and 1 <= int(extra) <= len(rows):
                await _read_mail(s, rows[int(extra) - 1]["id"])


async def _read_mail(s: "Session", mail_id: int) -> None:
    m = await mail.get(s.db, mail_id, s.uid)
    if not m:
        return
    await mail.mark_read(s.db, mail_id)
    await s.cls()
    await s.out(f"|08From: |15{m['from_handle'] or 'system'}")
    await s.out(f"|08Subj: |07{strip_pipes(m['subject'])}")
    await s.out(f"|08Date: |07{m['sent_at']}")
    await s.hr()
    for line in (m["body"] or "").split("\n"):
        await s.out("|07" + strip_pipes(line))
    await s.hr()
    await s.pause()


async def _compose_mail(s: "Session") -> None:
    if await s.throttled("mail"):
        return
    await s.out("")
    if s.pager_mode:
        users = await s.db.fetchall("SELECT handle FROM users WHERE id != ? ORDER BY handle COLLATE NOCASE", (s.uid,))
        await s.cls()
        await s.out("|15Send mail to:")
        to = await s.choose([(u["handle"], u["handle"]) for u in users] + [("", "Cancel")], visible=7)
        if to == keys.ESC:
            return
    else:
        to = await s.prompt("|15To (handle): |07", maxlen=16)
    if not to:
        return
    target = await accounts.get_by_handle(s.db, to)
    if not target:
        await s.out("|12No such user.|07")
        await s.pause()
        return
    subject = await s.prompt("|15Subject: |07", maxlen=60) or "(no subject)"
    await s.out("|08Enter your message. End with a single '.' on a line:|07")
    lines: list[str] = []
    while True:
        line = await s.prompt("", maxlen=200)
        if line is None or line == ".":
            break
        lines.append(line)
        if len(lines) >= 40:
            break
    await mail.send(s.db, s.uid, int(target["id"]), subject, "\n".join(lines))
    await s.out("|10Message sent.|07")
    await s.pause()


async def who_screen(s: "Session") -> None:
    await s.cls()
    await s.out("|11═══ |15WHO'S ONLINE |11" + "═" * max(0, s.cwidth - 17))
    await s.out("")
    now = datetime.now(timezone.utc)
    for e in s.app.presence.who():
        mins = int((now - e.connected_at).total_seconds() // 60)
        tag = "|14(you)" if s.online and e.session_id == s.online.session_id else ""
        await s.out(f"  |15{e.handle:<16} |08{e.location:<24} |07{mins}m {tag}")
    await s.out("")
    await s.pause()


async def page_screen(s: "Session") -> None:
    if await s.throttled("page"):
        return
    await s.out("")
    if s.pager_mode:
        people = [e.handle for e in s.app.presence.who() if e.handle != s.handle]
        await s.cls()
        await s.out("|15Page an online user:")
        to = await s.choose([(h, h) for h in people] + [("", "Cancel")], visible=7)
        if to == keys.ESC:
            return
    else:
        to = await s.prompt("|15Page whom (handle): |07", maxlen=16)
    if not to:
        return
    msg = await s.prompt("|15Message: |07", maxlen=120)
    if not msg:
        return
    ok = await s.app.presence.page(s.handle, to, msg)
    await s.out("|10Paged.|07" if ok else "|12That user isn't online.|07")
    await s.pause()


async def oneliner_screen(s: "Session") -> None:
    await s.cls()
    await s.out("|11═══ |15ONE-LINERS |11" + "═" * max(0, s.cwidth - 15))
    await s.out("")
    for r in await news.recent_oneliners(s.db, limit=12):
        await s.out(f"  |08<|15{r['handle']}|08>|07 {strip_pipes(r['message'])}")
    await s.out("")
    if await s.confirm("Leave a one-liner?", default=False):
        if await s.throttled("oneliner"):
            return
        msg = await s.prompt("|15> |07", maxlen=100)
        if msg:
            await news.add_oneliner(s.db, s.uid, s.handle, msg)
            await s.out("|10Posted.|07")
            await s.pause()


async def account_screen(s: "Session") -> None:
    while True:
        u = s.user or {}
        await s.cls()
        await s.out("|11═══ |15ACCOUNT |11" + "═" * max(0, s.cwidth - 12))
        await s.out("")
        await s.out(f"  |08Handle:  |15{s.handle}")
        await s.out(f"  |08Color:   |07{'on' if s.use_color else 'off'}")
        await s.out(f"  |08Charset: |07{s.term.encoding}")
        await s.out(f"  |08Size:    |07{s.width}x{s.height}")
        await s.out(f"  |08Tagline: |07{strip_pipes(u.get('tagline') or '(none)')}")
        await s.out("")
        await s.out("  |14C|07) toggle color   |14E|07) charset   "
                    "|14P|07) password")
        await s.out("  |14K|07) SSH keys       |14T|07) tagline   "
                    "|14Q|07) back")
        await s.out("")
        await s.out("|07Select|15: |07", newline=False)
        k = await s.choose([("C", "Toggle color"), ("E", "Charset"), ("K", "SSH keys"), ("T", "Tagline"), ("Q", "Back")] + ([] if s.pager_mode else [("P", "Password")]))
        if k in ("Q", keys.ESC, None):
            return
        if k == "C":
            s.use_color = not s.use_color
            await _save_prefs(s)
        elif k == "E":
            await _charset_menu(s)
        elif k == "P":
            await _change_password(s)
        elif k == "K":
            await _keys_menu(s)
        elif k == "T":
            tag = await s.prompt("\r\n|15Tagline: |07", maxlen=60)
            if tag is not None:
                await accounts.set_tagline(s.db, s.uid, tag)
                s.user["tagline"] = tag


async def _charset_menu(s: "Session") -> None:
    await s.out("\r\n|08Charset: |14U|07)tf-8  |14C|07)p437  |14A|07)scii : |07",
                newline=False)
    k = await s.choose([("U", "UTF-8"), ("C", "CP437"), ("A", "ASCII")])
    mapping = {"U": "utf-8", "C": "cp437", "A": "ascii"}
    if k in mapping:
        s.term.encoding = mapping[k]
        await _save_prefs(s)


async def _change_password(s: "Session") -> None:
    p1 = await s.prompt("\r\n|15New password: |07", hidden=True)
    if not p1 or len(p1) < 8:
        await s.out("|12Password must be at least 8 characters.|07")
        return
    p2 = await s.prompt("|15Confirm: |07", hidden=True)
    if p1 != p2:
        await s.out("|12Passwords do not match.|07")
        return
    await accounts.set_password(s.db, s.uid, p1)
    await s.out("|10Password changed.|07")
    await s.pause()


async def _keys_menu(s: "Session") -> None:
    await s.cls()
    await s.out("|15Registered SSH keys:|07")
    ks = await accounts.list_pubkeys(s.db, s.uid)
    for r in ks:
        await s.out(f"  |08{r['algo']} ...{r['keydata'][-16:]} "
                    f"{r['comment'] or ''}")
    if not ks:
        await s.out("  |08(none)|07")
    await s.out("")
    if not s.pager_mode and await s.confirm("Paste a public key to add one?", default=False):
        line = await s.prompt("|15key: |07", maxlen=1024)
        if line:
            ok = await accounts.add_pubkey(s.db, s.uid, line)
            await s.out("|10Added.|07" if ok else "|12Invalid or duplicate key.|07")
            await s.pause()


async def _save_prefs(s: "Session") -> None:
    await accounts.update_prefs(
        s.db, s.uid,
        charset=s.term.encoding, width=s.width, height=s.height,
        use_color=s.use_color,
    )
    if s.user:
        s.user["use_color"] = 1 if s.use_color else 0
        s.user["charset"] = s.term.encoding


async def _compose_to_sysop(s: "Session") -> None:
    if await s.throttled("mail"):
        return
    sysop = await accounts.get_sysop(s.db)
    if not sysop:
        await s.out("\r\n|12No sysop account found.|07")
        await s.pause()
        return
    await s.out(f"\r\n|08Sending feedback to |15{sysop['handle']}|08...|07")
    subject = await s.prompt("|15Subject: |07", maxlen=60) or "Feedback"
    await s.out("|08Message (end with a single '.'):|07")
    lines: list[str] = []
    while True:
        line = await s.prompt("", maxlen=200)
        if line is None or line == ".":
            break
        lines.append(line)
        if len(lines) >= 40:
            break
    await mail.send(s.db, s.uid, int(sysop["id"]), f"[feedback] {subject}",
                    "\n".join(lines))
    await s.out("|10Sent to the sysop. Thanks!|07")
    await s.pause()


# -- message boards --------------------------------------------------------

async def boards_screen(s: "Session") -> None:
    while True:
        rows = await boards.areas(s.db)
        await s.cls()
        await s.out("|11═══ |15MESSAGE BOARDS |11" + "═" * max(0, s.cwidth - 19))
        await s.out("")
        for i, a in enumerate(rows, 1):
            n = await boards.count(s.db, a["id"])
            await s.out(f"  |14{i}|07) |15{a['name']:<22} |08{a['description']} "
                        f"|07({n})")
        await s.out("")
        await s.out("|08Pick an area number, or |07Q|08 to quit|07: |07", newline=False)
        k = await s.choose([(str(i), a["name"]) for i,a in enumerate(rows,1)] + [("Q", "Back")])
        if k in ("Q", keys.ESC, None):
            return
        if k.isdigit() and 1 <= int(k) <= len(rows):
            await _board_area(s, rows[int(k) - 1])


async def _board_area(s: "Session", area) -> None:
    while True:
        msgs = await boards.messages(s.db, area["id"], limit=40)
        await s.cls()
        await s.out(f"|11═══ |15{area['name']} |11" + "═" * max(0, s.cwidth - len(area['name']) - 6))
        await s.out("")
        if not msgs:
            await s.out("|08No messages yet. Be the first — press P.|07")
        for i, m_ in enumerate(msgs, 1):
            re_ = "|08Re: " if m_["reply_to"] else "|07"
            await s.out(f"  |14{i:>2}|07) |15{m_['handle']:<14} "
                        f"{re_}{strip_pipes(m_['subject'])[:44]}")
        await s.out("")
        await s.out("|08[|07#|08]read  [|07P|08]ost  [|07Q|08]uit|07: |07", newline=False)
        k = await s.choose([("P", "Post"), ("Q", "Back")] + [(str(i), strip_pipes(m["subject"])) for i,m in enumerate(msgs,1)])
        if k in ("Q", keys.ESC, None):
            return
        if k == "P":
            await _board_post(s, area, None)
        elif k.isdigit():
            num = k
            if len(msgs) > 9 and not s.pager_mode:
                num = await s.prompt("", maxlen=3, initial=k) or k
            if num.isdigit() and 1 <= int(num) <= len(msgs):
                await _board_read(s, area, msgs[int(num) - 1])


async def _board_read(s: "Session", area, m_) -> None:
    await s.cls()
    await s.out(f"|08Area: |15{area['name']}")
    await s.out(f"|08From: |15{m_['handle']}   |08Date: |07{m_['created_at']}")
    await s.out(f"|08Subj: |07{strip_pipes(m_['subject'])}")
    await s.hr()
    for line in (m_["body"] or "").split("\n"):
        await s.out("|07" + strip_pipes(line))
    await s.hr()
    await s.out("|08[|07R|08]eply  [|07Q|08]uit|07: |07", newline=False)
    k = await s.choose([("R", "Reply"), ("Q", "Back")])
    if k == "R":
        await _board_post(s, area, m_)


async def _board_post(s: "Session", area, reply_to) -> None:
    if await s.throttled("board"):
        return
    await s.out("")
    default_subj = ""
    if reply_to is not None:
        subj = reply_to["subject"]
        default_subj = subj if subj.startswith("Re: ") else f"Re: {subj}"
    subject = await s.prompt("|15Subject: |07", maxlen=76, initial=default_subj)
    if subject is None:
        return
    await s.out("|08Enter your message. End with a single '.' on a line:|07")
    lines: list[str] = []
    while True:
        line = await s.prompt("", maxlen=200)
        if line is None or line == ".":
            break
        lines.append(line)
        if len(lines) >= 60:
            break
    await boards.post(s.db, area["id"], s.uid, s.handle, subject or "(no subject)",
                      "\n".join(lines),
                      reply_to=int(reply_to["id"]) if reply_to else None)
    await s.out("|10Posted.|07")
    await s.pause()


# -- chat room (teleconference) -------------------------------------------

async def chat_screen(s: "Session") -> None:
    if not s.online:
        return
    await s.cls()
    await s.out("|11═══ |15CHAT |11" + "═" * max(0, s.cwidth - 9))
    others = [e.handle for e in s.app.presence.chat_members()]
    await s.out(f"|08In the room: |07{', '.join(others) if others else '(just you)'}")
    await s.controls(9005)
    await s.out("|08Red: leave    Green: compose" if s.pager_mode else "|08Type and press Enter to send. |07/q|08 to leave.|07")
    await s.hr()
    s.app.presence.join_chat(s.online)
    buf: list[str] = []
    composing = not s.pager_mode
    if composing:
        await s.raw("> ")
    try:
        while True:
            # show any incoming lines without losing the current input
            drained = False
            while not s.online.chat_inbox.empty():
                try:
                    line = s.online.chat_inbox.get_nowait()
                except Exception:
                    break
                await s.out("\r" + line)
                drained = True
            if drained and composing:
                await s.raw("> " + "".join(buf))
            k = await s.read_key(timeout=0.5)
            if k is None:
                if s.term.closed:
                    break
                continue
            if s.pager_mode and k == keys.ESC:
                if composing:
                    composing = False
                    buf = []
                    await s.raw("\x1b[?9001l")
                    await s.out("\r\n|08Red: leave    Green: compose")
                    continue
                break
            if s.pager_mode and not composing:
                if k == keys.ENTER:
                    composing = True
                    await s.raw("\r\n> \x1b[?9001h")
                continue
            if k == keys.ENTER:
                text = "".join(buf).strip()
                buf = []
                await s.raw("\r\n")
                if text in ("/q", "/quit"):
                    break
                if text:
                    s.app.presence.say_chat(s.online, text)
                if s.pager_mode:
                    composing = False
                    await s.raw("\x1b[?9001l")
                    await s.out("|08Red: leave    Green: compose")
                else:
                    await s.raw("> ")
            elif k == keys.BACKSPACE:
                if buf:
                    buf.pop()
                    await s.raw("\b \b")
            elif len(k) == 1 and k >= " ":
                buf.append(k)
                await s.raw(k)
    finally:
        if s.pager_mode:
            await s.raw("\x1b[?9001l")
        s.app.presence.leave_chat(s.online)
    await s.out("\r\n|08Left the chat.|07")


# -- user list / last callers ---------------------------------------------

async def users_screen(s: "Session") -> None:
    await s.cls()
    await s.out("|11═══ |15USERS |11" + "═" * max(0, s.cwidth - 10))
    await s.out("|10Online now:|07")
    for e in s.app.presence.who():
        await s.out(f"  |15{e.handle:<16} |08{e.location}")
    await s.out("")
    await s.out("|11Last callers:|07")
    for r in await accounts.recent_callers(s.db, 15):
        tag = f"|08{strip_pipes(r['tagline'])}" if r["tagline"] else ""
        await s.out(f"  |15{r['handle']:<16} |08{r['last_login'][:10]}  "
                    f"|07{r['logins']} calls {tag}")
    await s.out("")
    await s.pause()


# -- bulletins -------------------------------------------------------------

async def bulletins_screen(s: "Session") -> None:
    while True:
        rows = await news.bulletins(s.db, 20)
        await s.cls()
        await s.out("|11═══ |15BULLETINS |11" + "═" * max(0, s.cwidth - 14))
        await s.out("")
        if not rows:
            await s.out("|08No bulletins.|07")
        for i, b in enumerate(rows, 1):
            await s.out(f"  |14{i:>2}|07) |15{strip_pipes(b['title']):<44} |08{b['created_at'][:10]}")
        await s.out("")
        is_sysop = bool(s.user and s.user.get("is_sysop"))
        extra = "  [|07A|08]dd (sysop)" if is_sysop else ""
        await s.out(f"|08[|07#|08]read  [|07Q|08]uit{extra}|07: |07", newline=False)
        k = await s.choose([(str(i), strip_pipes(b["title"])) for i,b in enumerate(rows,1)] + ([("A", "Add")] if is_sysop else []) + [("Q", "Back")])
        if k in ("Q", keys.ESC, None):
            return
        if k == "A" and is_sysop:
            await _add_bulletin(s)
        elif k and k.isdigit() and 1 <= int(k) <= len(rows):
            b = rows[int(k) - 1]
            await s.cls()
            await s.out(f"|15{strip_pipes(b['title'])}   |08{b['created_at'][:10]}")
            await s.hr()
            for line in b["body"].split("\n"):
                await s.out("|07" + strip_pipes(line))
            await s.hr()
            await s.pause()


async def _add_bulletin(s: "Session") -> None:
    title = await s.prompt("\r\n|15Title: |07", maxlen=76)
    if not title:
        return
    await s.out("|08Body (end with a single '.'):|07")
    lines: list[str] = []
    while True:
        line = await s.prompt("", maxlen=200)
        if line is None or line == ".":
            break
        lines.append(line)
    await news.add_bulletin(s.db, title, "\n".join(lines), author=s.handle)
    await s.out("|10Bulletin posted.|07")
    await s.pause()


# -- payload library -------------------------------------------------------

async def payloads_screen(s: "Session") -> None:
    while True:
        await s.cls()
        total = await payloadlib.count(s.db)
        await s.out("|11═══ |15PAYLOAD LIBRARY |11" + "═" * max(0, s.cwidth - 20))
        await s.out(f"|08Share & grab Pager payloads. |07{total}|08 in the library.")
        await s.out("|12! payloads are user-submitted CODE — review before running.|07")
        await s.out("")
        cats = payloadlib.CATEGORIES
        for i, c in enumerate(cats, 1):
            await s.out(f"  |14{i}|07) |15{c}")
        await s.out("")
        await s.out("|08[|07#|08]browse category  [|07P|08]ublish  [|07R|08]ecent  "
                    "[|07Q|08]uit|07: |07", newline=False)
        k = await s.choose([(str(i), cat) for i,cat in enumerate(cats,1)] + [("P", "Publish"), ("R", "Recent"), ("Q", "Back")])
        if k in ("Q", keys.ESC, None):
            return
        if k == "P":
            await _payload_publish(s)
        elif k == "R":
            await _payload_list(s, await payloadlib.recent(s.db), "Recent")
        elif k.isdigit() and 1 <= int(k) <= len(cats):
            cat = cats[int(k) - 1]
            await _payload_list(s, await payloadlib.by_category(s.db, cat), cat)


async def _payload_list(s: "Session", rows, title: str) -> None:
    while True:
        await s.cls()
        await s.out(f"|11═══ PAYLOADS: |15{title} |11"
                    + "═" * max(0, s.cwidth - len(title) - 14))
        await s.out("")
        if not rows:
            await s.out("|08Nothing here yet. Press Q, then P to publish one.|07")
        for i, p in enumerate(rows, 1):
            await s.out(f"  |14{i:>2}|07) |15{strip_pipes(p['name']):<26} |08by {p['handle']:<12} "
                        f"|07{p['downloads']}dl")
        await s.out("")
        await s.out("|08[|07#|08]view  [|07Q|08]uit|07: |07", newline=False)
        k = await s.choose([(str(i), strip_pipes(p["name"])) for i,p in enumerate(rows,1)] + [("Q", "Back")])
        if k in ("Q", keys.ESC, None):
            return
        if k and k.isdigit():
            num = k
            if len(rows) > 9 and not s.pager_mode:
                num = await s.prompt("", maxlen=3, initial=k) or k
            if num.isdigit() and 1 <= int(num) <= len(rows):
                await _payload_view(s, rows[int(num) - 1]["id"])
                rows = await payloadlib.recent(s.db) if title == "Recent" \
                    else await payloadlib.by_category(s.db, title)


async def _payload_view(s: "Session", payload_id: int) -> None:
    p = await payloadlib.get(s.db, payload_id)
    if not p:
        return
    await payloadlib.bump_download(s.db, payload_id)
    await s.cls()
    await s.out(f"|15{strip_pipes(p['name'])}   |08by {p['handle']}  {p['category']}")
    await s.out(f"|08{strip_pipes(p['description'])}")
    await s.hr()
    # The body is shown verbatim (no color parsing) so it can be copied exactly.
    for line in p["body"].split("\n"):
        await s.raw(line + "\r\n")
    await s.hr()
    await s.out("|08Copy the text above (or scroll back). On the Pager, save it as")
    await s.out("|08/mmc/root/payloads/user/<category>/<Name>/payload.sh|07")
    is_sysop = bool(s.user and s.user.get("is_sysop"))
    own = s.user and p["user_id"] == s.uid
    if is_sysop or own:
        if await s.confirm("Delete this payload?", default=False):
            await payloadlib.delete(s.db, payload_id)
            await s.out("|10Deleted.|07")
    await s.pause()


async def _payload_publish(s: "Session") -> None:
    if await s.throttled("payload"):
        return
    await s.out("")
    name = await s.prompt("|15Payload name: |07", maxlen=60)
    if not name:
        return
    await s.out("|08Category: " + "  ".join(
        f"|14{i}|07){c}" for i, c in enumerate(payloadlib.CATEGORIES, 1)))
    ck = await s.choose([(str(i), cat) for i,cat in enumerate(payloadlib.CATEGORIES,1)])
    cat = "general"
    if ck and ck.isdigit() and 1 <= int(ck) <= len(payloadlib.CATEGORIES):
        cat = payloadlib.CATEGORIES[int(ck) - 1]
    desc = await s.prompt("\r\n|15One-line description: |07", maxlen=120) or ""
    await s.out("|08Paste/type the payload. End with a single '.' on a line:|07")
    lines: list[str] = []
    while True:
        line = await s.prompt("", maxlen=400)
        if line is None or line == ".":
            break
        lines.append(line)
        if len(lines) >= 400:
            break
    if not lines:
        return
    await payloadlib.publish(s.db, s.uid, s.handle, name, cat, desc,
                             "\n".join(lines))
    await s.out("|10Published! Thanks for sharing.|07")
    await s.pause()


# -- BBS network directory -------------------------------------------------

async def directory_screen(s: "Session") -> None:
    while True:
        rows = await directory.listing(s.db)
        await s.cls()
        await s.out("|11═══ |15BBS NETWORK |11" + "═" * max(0, s.cwidth - 16))
        await s.out("|08Other Pager BBSes you can travel to. Use your client to")
        await s.out("|08connect to the host/port shown.|07")
        await s.out("")
        if not rows:
            await s.out("|08No boards listed yet.|07")
        for i, b in enumerate(rows, 1):
            await s.out(f"  |14{i:>2}|07) |15{strip_pipes(b['name']):<24} |08{strip_pipes(b['host'])}:"
                        f"{b['port']}")
        await s.out("")
        await s.out("|08[|07#|08]details  [|07A|08]dd a board  [|07Q|08]uit|07: |07",
                    newline=False)
        k = await s.choose([(str(i), strip_pipes(b["name"])) for i,b in enumerate(rows,1)] + [("A", "Add board"), ("Q", "Back")])
        if k in ("Q", keys.ESC, None):
            return
        if k == "A":
            await _directory_add(s)
        elif k and k.isdigit() and 1 <= int(k) <= len(rows):
            b = rows[int(k) - 1]
            await s.cls()
            await s.out(f"|15{strip_pipes(b['name'])}")
            await s.out(f"|08{strip_pipes(b['description'])}")
            await s.out("")
            await s.out(f"|08telnet: |07{strip_pipes(b['host'])} {b['port']}")
            if b["ssh_port"]:
                await s.out(f"|08ssh:    |07-p {b['ssh_port']} <you>@{strip_pipes(b['host'])}")
            await s.out(f"|08added by: |07{strip_pipes(b['added_by'] or 'unknown')}")
            await s.out("")
            is_sysop = bool(s.user and s.user.get("is_sysop"))
            if is_sysop and await s.confirm("Remove this listing?", default=False):
                await directory.delete(s.db, b["id"])
            await s.pause()


async def _directory_add(s: "Session") -> None:
    if await s.throttled("directory"):
        return
    await s.out("")
    name = await s.prompt("|15Board name: |07", maxlen=60)
    if not name:
        return
    host = await s.prompt("|15Host / IP: |07", maxlen=120)
    if not host:
        return
    port_s = await s.prompt("|15Telnet port [2323]: |07", maxlen=6) or "2323"
    desc = await s.prompt("|15Description: |07", maxlen=160) or ""
    try:
        port = int(port_s)
    except ValueError:
        port = 2323
    ok = await directory.add(s.db, name, host, port, desc, s.handle)
    await s.out("|10Added to the network directory.|07" if ok
                else "|12That host:port is already listed.|07")
    await s.pause()

async def help_screen(s):
    await s.cls()
    if s.pager_mode:
        for line in ("P4G3RNET HELP", "D-pad moves; Green selects.", "Red goes back.", "Hold Red for the local guide.", "Text keyboard opens only for text.", "SSH key signs you in automatically.", "L.O.R.P. > Camp > Field Guide."):
            await s.out(line)
        await s.pause("Green: return")
        return
    await s.out("|14P4G3RNET - GETTING STARTED|07")
    await s.out("This is a classic BBS: a shared world of doors, mail and boards.")
    await s.out("Start with Games > Legend of the Red Pineapple (L.O.R.P.).")
    await s.out("Pick a class, explore the Grid, bank credits, buy gear and rank up.")
    await s.out("Daily turns reset; come back tomorrow. All credits are virtual.")
    await s.out("")
    await s.out("|10PAGER CONTROLS|07")
    await s.out("D-pad cycles options. Green selects/continues. Red backs out.")
    await s.out("Hold Red to open the local guide.")
    await s.out("In keyboard: arrows move, Green types, Red cancels.")
    await s.out("Select Enter to submit, Del to delete.")
    await s.out("For classic terminal users, type the highlighted hotkey.")
    await s.out("Telnet is plaintext: use a unique password and trusted LAN.")
    await s.pause("Press Green / any key to go back...")

