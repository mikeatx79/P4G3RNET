"""A connected user session: login/registration, the main menu, and the input
and output helpers every screen and door game uses.

The session is transport-agnostic — it only talks to a
:class:`~pagerbbs.transport.base.BaseTerminal`.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from . import accounts, keys, mail, news, screens, terminal
from .presence import Online
from .terminal import color, render_pipes, strip_pipes

if TYPE_CHECKING:
    from .server import App
    from .transport.base import BaseTerminal

log = logging.getLogger(__name__)

RESET = terminal.RESET


class Session:
    def __init__(self, app: "App", term: "BaseTerminal") -> None:
        self.app = app
        self.term = term
        self.db = app.db
        self.config = app.config
        self.user: dict | None = None          # the users row as a dict
        self.online: Online | None = None       # presence entry
        self.use_color = True
        self.idle = app.config.bbs.idle_timeout

    # -- identity ----------------------------------------------------------

    @property
    def handle(self) -> str:
        return self.user["handle"] if self.user else "guest"

    @property
    def uid(self) -> int:
        return int(self.user["id"]) if self.user else 0

    # -- geometry ----------------------------------------------------------

    @property
    def width(self) -> int:
        return self.term.width or 80

    @property
    def height(self) -> int:
        return self.term.height or 24

    @property
    def cwidth(self) -> int:
        """Content width: capped at 80, with a small margin, min 20."""
        return max(20, min(self.width, 80) - 2)

    # -- output ------------------------------------------------------------

    async def raw(self, text: str) -> None:
        await self.term.write(text)

    async def out(self, text: str = "", newline: bool = True) -> None:
        rendered = render_pipes(text, self.use_color)
        rendered = rendered.replace("\r\n", "\n").replace("\n", "\r\n")
        if self.use_color:
            rendered += RESET
        if newline:
            rendered += "\r\n"
        await self.term.write(rendered)

    async def cls(self) -> None:
        await self.term.write(terminal.CLEAR_SCREEN + (RESET if self.use_color else ""))

    async def hr(self, ch: str = "─") -> None:
        await self.out("|08" + ch * self.cwidth)

    async def center(self, text: str) -> None:
        await self.out(terminal.center(text, self.cwidth))

    async def box(self, lines: list[str], title: str | None = None,
                  style: str = "single") -> None:
        for row in terminal.box(lines, width=self.cwidth - 2, style=style,
                                title=title):
            await self.out(row)

    async def controls(self, profile: int) -> None:
        """Select a fixed Pager footer profile, never sent to desktop terminals."""
        if self.pager_mode:
            await self.raw(f"\x1b[?{profile}h")

    async def pause(self, msg: str = "Press any key to continue...") -> None:
        await self.controls(9003)
        await self.out("|08" + ("Press any button to continue." if self.pager_mode else msg), newline=False)
        await self.read_key()
        await self.out("")

    # -- input -------------------------------------------------------------

    async def read_key(self, timeout: float | None = -1) -> str | None:
        """Read one key. Default timeout is the session idle timeout; pass
        ``None`` to wait forever, or a number for a custom timeout.
        """
        t = self.idle if timeout == -1 else timeout
        return await self.term.read_key(timeout=t)

    async def hotkey(self) -> str | None:
        k = await self.read_key()
        if k is None:
            return None
        if len(k) == 1:
            return k.upper()
        return k  # special token (ENTER, UP, ...)

    @property
    def pager_mode(self) -> bool:
        return self.term.term_type.lower() == "p4g3rnet"

    async def choose(self, options, default=None, *, visible=3, controls=9002):
        """Desktop hotkeys remain unchanged; Pager uses a six-button selector."""
        if not self.pager_mode:
            return await self.hotkey()
        options = list(options)
        if not options:
            return None
        await self.controls(controls)
        await self.raw("\r\n")
        selected = next((i for i, (key, _) in enumerate(options)
                         if key == default), 0)
        visible = max(1, min(visible, 7, len(options)))
        first = True
        while True:
            key, label = options[selected]
            if not first:
                await self.raw(f"\x1b[{visible + 1}A")
            first = False
            start = min(max(0, selected - visible // 2), max(0, len(options) - visible))
            for i in range(start, start + visible):
                line = ""
                if i < len(options):
                    line = ("> " if i == selected else "  ") + options[i][1]
                await self.raw("\r" + terminal.CLEAR_LINE)
                if i == selected and self.use_color:
                    await self.raw("\x1b[42;30m" + line[:self.cwidth].ljust(self.cwidth) + RESET + "\r\n")
                else:
                    await self.out("|07" + line[:self.cwidth])
            await self.raw("\r" + terminal.CLEAR_LINE)
            await self.out(f"|08{selected + 1}/{len(options)}")
            pressed = await self.hotkey()
            if pressed in (None, keys.ESC):
                await self.out("")
                return pressed
            if pressed in (keys.UP, keys.LEFT):
                selected = (selected - 1) % len(options)
            elif pressed in (keys.DOWN, keys.RIGHT):
                selected = (selected + 1) % len(options)
            elif pressed == keys.ENTER:
                await self.out("")
                return key
            elif any(pressed == k for k, _ in options):
                await self.out("")
                return pressed

    async def number_choice(self, label, minimum, maximum, maxlen=10):
        """Adjust values with arrows; keyboard terminals keep the line editor."""
        if not self.pager_mode:
            return await self.prompt(label, maxlen=maxlen)
        if maximum < minimum:
            return None
        n = min(maximum, max(minimum, 0))
        await self.controls(9004)
        await self.out(label)
        await self.out("|08Up/Down: amount  Left/Right: step")
        step = 1
        while True:
            await self.raw("\r" + terminal.CLEAR_LINE +
                           f"{n:,}  Step: {step:,}")
            k = await self.read_key()
            if k in (None, keys.ESC):
                await self.out("")
                return None
            if k == keys.ENTER:
                await self.out("")
                return str(n)
            if k == keys.RIGHT:
                step = min(10 ** max(0, len(str(maximum - minimum)) - 1), step * 10)
            elif k == keys.LEFT:
                step = max(1, step // 10)
            elif k in (keys.UP, keys.DOWN):
                n = min(maximum, max(minimum, n + (step if k == keys.UP else -step)))

    async def prompt(self, label: str = "", *, hidden: bool = False,
                     maxlen: int = 64, initial: str = "") -> str | None:
        """Line editor with echo and backspace. Returns None on disconnect."""
        if label:
            await self.out(label, newline=False)
        buf: list[str] = list(initial)
        if initial:
            await self.raw("*" * len(initial) if hidden else initial)
        if self.pager_mode:
            await self.raw("\x1b[?9001h")
        try:
            while True:
                k = await self.read_key()
                if k is None:
                    return None
                if k == keys.ENTER:
                    await self.raw("\r\n")
                    return "".join(buf).strip()
                if k == keys.BACKSPACE:
                    if buf:
                        buf.pop()
                        await self.raw("\b \b")
                    continue
                if k in (keys.CTRL_C, keys.CTRL_D) or (self.pager_mode and k == keys.ESC):
                    return None
                if len(k) == 1 and k >= " " and not (0x80 <= ord(k) <= 0x9F):
                    # printable only; also reject C1 controls (U+0080-U+009F), which
                    # some terminals treat as 8-bit escapes
                    if len(buf) >= maxlen:
                        continue
                    buf.append(k)
                    await self.raw("*" if hidden else k)
        finally:
            if self.pager_mode:
                await self.raw("\x1b[?9001l")
        # unreachable

    async def confirm(self, label: str, default: bool = False) -> bool:
        suffix = "" if self.pager_mode else (" [Y/n] " if default else " [y/N] ")
        await self.out(label + "|15" + suffix, newline=False)
        k = await self.choose([("Y", "Yes"), ("N", "No")], default="Y" if default else "N", controls=9007)
        await self.out("")
        if k is None:
            return False
        if k == keys.ENTER:
            return default
        return k == "Y"

    async def throttled(self, action: str) -> bool:
        """Per-user anti-spam gate for content writes.

        Returns ``True`` (and warns the user) when this action is over the
        per-user rate limit; screens call it *before* committing a write
        (mail, board post, payload, one-liner, directory entry, page) so a
        single account can't flood the catalog or other users.
        """
        if not self.app.write_limiter.allow(f"{action}:{self.uid}"):
            await self.out("|12You're doing that too fast — slow down a "
                           "moment.|07")
            await self.pause()
            return True
        return False

    # -- lifecycle ---------------------------------------------------------

    async def run(self) -> None:
        try:
            await self._welcome()
            if not await self._authenticate():
                return
            # One live session per account: block a second concurrent login so
            # turns/creds can't be duplicated by racing two sessions.
            if self.app.presence.find_uid(self.uid):
                await self.out("|12You're already logged in from another "
                               "session.|07")
                return
            await self._apply_prefs()
            self.online = self.app.presence.add(self.uid, self.handle)
            log.info("login: %s from %s (%s)", self.handle, self.term.remote_ip,
                     self.term.term_type)
            await self._post_login()
            await self._main_menu()
        finally:
            if self.online:
                self.app.presence.remove(self.online)

    async def _welcome(self) -> None:
        await self.cls()
        cfg = self.config.bbs
        art = [
            "|12 _     |14___  |11 ___  |10 ___ ",
            "|12| |   |14/ _ \\ |11| _ \\ |10| _ \\",
            "|12| |__ |14| (_) ||11|   / |10|  _/",
            "|12|____|_|14\\___/ |11|_|_\\ |10|_|  ",
        ]
        for line in art:
            await self.center(line)
        await self.out("")
        await self.center(f"|15{cfg.name}")
        await self.center(f"|08{cfg.tagline}")
        await self.out("")
        await self.center("|07Legend of the Red Pineapple, and other door games")
        await self.out("")

    async def _authenticate(self) -> bool:
        # 1) SSH public-key auto-login
        pubkey = getattr(self.term, "pubkey_line", "")
        if pubkey:
            row = await accounts.find_user_by_pubkey(self.db, pubkey)
            if row is not None:
                self.user = dict(row)
                await accounts.record_login(self.db, self.uid)
                await self.out(f"|10Key recognized. Welcome back, |15{self.handle}|10!")
                return True

            # A signed but unfamiliar key may create an account, never claim
            # an existing handle or a configured administrator identity.
            if not (self.config.ssh.allow_key_registration and self.config.security.open_registration):
                await self.out("|12Key not registered. Contact the sysop.")
                return False
            handle = getattr(self.term, "username_hint", "").strip()
            if (accounts.validate_handle(handle) or
                    handle.casefold() == self.config.bbs.sysop_handle.strip().casefold()):
                await self.out("|12Choose a different handle in server.conf.")
                return False
            uid = await accounts.enroll_key(self.db, handle, pubkey, width=self.width, height=self.term.height)
            if uid is None:
                await self.out("|12Handle or key already in use. No account changed.")
                return False
            self.user = dict(await accounts.get_by_id(self.db, uid))
            await accounts.record_login(self.db, uid)
            await self.out(f"|10Key registered. Welcome, |15{self.handle}|10!")
            return True

        ip = self.term.remote_ip
        if self.app.auth_limiter.blocked(ip):
            await self.out("|12Too many failed logins from your address. "
                           "Try again later.|07")
            return False

        hint = getattr(self.term, "username_hint", "") or ""
        for _attempt in range(4):
            who = await self.prompt("|15Handle |08(or 'new' to register): |07",
                                    maxlen=16, initial=hint)
            hint = ""
            if who is None:
                return False
            who = who.strip()
            if not who:
                continue
            if who.lower() == "new":
                return await self._register(pubkey)
            row = await accounts.get_by_handle(self.db, who)
            if row is None:
                await self.out("|12No such user.|07")
                if self.config.security.open_registration and await self.confirm(
                    f"Register '|15{strip_pipes(who)}|07' as a new operator?",
                    default=True,
                ):
                    return await self._register(pubkey, handle=who)
                continue
            # existing user: password
            if not row["pw_hash"]:
                await self.out("|12That account uses key-only login.|07")
                continue
            pw = await self.prompt("|15Password: |07", hidden=True, maxlen=64)
            if pw is None:
                return False
            verified = await accounts.verify_login(self.db, who, pw)
            if verified is not None:
                self.user = dict(verified)
                self.app.auth_limiter.reset(ip)
                await accounts.record_login(self.db, self.uid)
                # Offer to bind the current SSH key for next time.
                if pubkey and not await accounts.find_user_by_pubkey(self.db, pubkey):
                    if await self.confirm(
                        "Bind this SSH key for passwordless login next time?",
                        default=True,
                    ):
                        await accounts.add_pubkey(self.db, self.uid, pubkey)
                        await self.out("|10Key bound.|07")
                return True
            self.app.auth_limiter.record_failure(ip)
            await self.out("|12Incorrect password.|07")
        await self.out("|12Too many attempts. Goodbye.|07")
        return False

    async def _register(self, pubkey: str, handle: str | None = None) -> bool:
        if not self.config.security.open_registration:
            await self.out("|12Registration is closed. Ask the sysop.|07")
            return False
        while handle is None:
            handle = await self.prompt("|15Choose a handle: |07", maxlen=16)
            if handle is None:
                return False
            err = accounts.validate_handle(handle)
            if err:
                await self.out("|12" + err + "|07")
                handle = None
                continue
            if await accounts.get_by_handle(self.db, handle):
                await self.out("|12That handle is taken.|07")
                handle = None
        err = accounts.validate_handle(handle)
        if err:
            await self.out("|12" + err + "|07")
            return False

        password = ""
        if pubkey and await self.confirm(
            "Use your SSH key for login (no password)?", default=True
        ):
            password = ""
        else:
            while True:
                p1 = await self.prompt("|15Choose a password: |07", hidden=True)
                if p1 is None:
                    return False
                if len(p1) < 8:
                    await self.out("|12Password must be at least 8 characters.|07")
                    continue
                p2 = await self.prompt("|15Confirm password: |07", hidden=True)
                if p2 is None:
                    return False
                if p1 != p2:
                    await self.out("|12Passwords do not match.|07")
                    continue
                password = p1
                break

        uid = await accounts.create(
            self.db, handle, password or None,
            width=self.width, height=self.height,
            sysop_handle=self.config.bbs.sysop_handle,
        )
        if pubkey:
            await accounts.add_pubkey(self.db, uid, pubkey)
        row = await accounts.get_by_id(self.db, uid)
        self.user = dict(row) if row else None
        await accounts.record_login(self.db, uid)
        await self.out(f"|10Welcome aboard, |15{handle}|10!|07")
        if self.user and self.user.get("is_sysop"):
            await self.out("|14You are the first user — you are the SYSOP.|07")
        await self.pause()
        return self.user is not None

    async def _apply_prefs(self) -> None:
        u = self.user or {}
        self.use_color = bool(u.get("use_color", 1))
        cs = (u.get("charset") or "utf-8").lower()
        if cs in ("utf-8", "cp437", "ascii"):
            self.term.encoding = cs

    async def _post_login(self) -> None:
        if self.pager_mode:
            return  # go straight to the BBS main menu
        await self.cls()
        n_unread = await mail.unread_count(self.db, self.uid)
        online = self.app.presence.count()
        await self.out(f"|10Welcome, |15{self.handle}|10.|07")
        await self.out(f"|08Operators online: |07{online}   "
                       f"|08Unread mail: |07{n_unread}")
        # today's news headline count
        day = news.local_day(self.config.maintenance.timezone)
        today = await news.for_day(self.db, day)
        if today:
            await self.out(f"|08The Wall of Sheep has |07{len(today)} "
                           f"|08entries today. (N to read)|07")
        n_bul = await news.bulletin_count(self.db)
        if n_bul:
            await self.out(f"|08There are |07{n_bul} |08bulletins. (I to read)|07")
        await self.out("")
        await self.pause()

    # -- main menu ---------------------------------------------------------

    async def _main_menu(self) -> None:
        while True:
            if self.term.closed:
                break
            await self._deliver_pages()
            await self._draw_menu()
            key = await self.choose([(k, label) for k, label in (
                ("G", "Games"), ("F", "Payload library"), ("D", "BBS network"),
                ("B", "Message boards"), ("C", "Chat"), ("N", "News"),
                ("I", "Bulletins"), ("M", "Mail"), ("W", "Who's online"),
                ("U", "User list"), ("P", "Page"), ("O", "One-liners"),
                ("A", "Account"), ("H", "Help"), ("Q", "Quit"))], visible=7)
            if key is None:
                if not self.term.closed:
                    await self.out("\r\n|08Idle/timed out. Goodbye!|07")
                break
            if self.online:
                self.app.presence.set_location(self.online, "Main Menu")
            if key in ("Q", keys.ESC):
                await self.out("\r\n|14Stay frosty. 73!|07")
                break
            elif key == "G":
                await screens.games_menu(self)
            elif key == "F":
                await screens.payloads_screen(self)
            elif key == "D":
                await screens.directory_screen(self)
            elif key == "B":
                await screens.boards_screen(self)
            elif key == "C":
                await screens.chat_screen(self)
            elif key == "N":
                await screens.news_screen(self)
            elif key == "I":
                await screens.bulletins_screen(self)
            elif key == "M":
                await screens.mail_screen(self)
            elif key == "W":
                await screens.who_screen(self)
            elif key == "U":
                await screens.users_screen(self)
            elif key == "P":
                await screens.page_screen(self)
            elif key == "O":
                await screens.oneliner_screen(self)
            elif key == "A":
                await screens.account_screen(self)
            elif key == "H":
                await screens.help_screen(self)

    async def _draw_menu(self) -> None:
        await self.cls()
        cfg = self.config.bbs
        n_unread = await mail.unread_count(self.db, self.uid)
        online = self.app.presence.count()
        if self.pager_mode:
            await self.out("|10P4G3RNET")
            await self.out(f"|15{self.handle} |08 Online:{online} Mail:{n_unread}")
            await self.out("|08MAIN MENU")
            return
        await self.out(f"|11╔═ |15{cfg.name} |11" + "═" * max(0, self.cwidth - len(cfg.name) - 4))
        await self.out("|11║")
        items = [
            ("G", "Games", "play door games (L.O.R.P. & more)"),
            ("F", "Payload Library", "share & grab Pager payloads"),
            ("D", "BBS Network", "travel to other Pager BBSes"),
            ("B", "Message Boards", "public forums"),
            ("C", "Chat", "live teleconference"),
            ("N", "News", "the Wall of Sheep (daily)"),
            ("I", "Bulletins", "sysop announcements"),
            ("M", f"Mail ({n_unread})", "read & send messages"),
            ("W", f"Who's Online ({online})", "who is connected"),
            ("U", "User List", "directory & last callers"),
            ("P", "Page", "send a live line to a user"),
            ("O", "One-liners", "the graffiti wall"),
            ("A", "Account", "settings, terminal, SSH keys"),
            ("H", "Help", "controls & getting started"),
            ("Q", "Quit", "log off"),
        ]
        for k, name, desc in items:
            await self.out(f"|11║  |14{k}|07) |15{name:<20} |08{desc}")
        await self.out("|11║")
        await self.out("|11╚═" + "═" * max(0, self.cwidth - 2))
        await self.out(f"|07Command |08[{self.handle}]|15: |07", newline=False)

    async def _deliver_pages(self) -> None:
        if not self.online:
            return
        q = self.online.inbox
        while not q.empty():
            try:
                msg = q.get_nowait()
            except Exception:
                break
            await self.out("\r\n" + msg)
