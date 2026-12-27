#!/usr/bin/env python3
"""Pager BBS client for the Hak5 WiFi Pineapple Pager (pagerctl framebuffer app).

Connects to a Pager BBS over telnet (dependency-free) and renders the ANSI
session onto the 480x222 framebuffer using the community ``pagerctl`` library,
mapping the six face buttons to terminal input, with an on-screen
keyboard for text entry.

    D-pad         -> arrow keys
    A (green)     -> Select / Enter
    B (red)       -> Esc / Back
    Hold B        -> local help; Green from help opens keyboard
    Power         -> optional keyboard shortcut if firmware exposes it

Config via env vars: PAGERBBS_HOST (your server's LAN address),
PAGERBBS_PORT (2323). Telnet is the default transport so no ssh client is
required on the device; an SSH mode can pipe through `dbclient` later.

STATUS: written against the documented pagerctl API and this project's server
output. It needs on-device validation (real Pager + modern pagerctl.py). The bundled tests cover the VT emulator (vt.py) which is the tricky
part; the framebuffer/button glue is thin and device-specific.
"""

from __future__ import annotations

import os
import select
import socket
import sys
import time

from vt import PALETTE, VT
from bitmap import draw_text

HOST = os.environ.get("PAGERBBS_HOST", "")
PORT = int(os.environ.get("PAGERBBS_PORT", "2323"))

# Character cell size for the built-in bitmap font at scale 1 (6x8 -> 80x27).
CW, CH = 6, 8
COLS, ROWS = 80, 26

# Telnet constants
IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
OPT_BINARY, OPT_ECHO, OPT_SGA, OPT_TTYPE, OPT_NAWS = 0, 1, 3, 24, 31

# On-screen keyboard rows
OSK_ROWS = [
    "1234567890",
    "qwertyuiop",
    "asdfghjkl",
    "zxcvbnm.-_",
    "@/:!?#$%&+",
    ("Space", "Shift", "Enter", "Close", "Exit"),
]


class TelnetConn:
    """Minimal telnet client connection (socket + IAC handling + NAWS)."""

    def __init__(self, host: str, port: int) -> None:
        self.sock = socket.create_connection((host, port), timeout=10)
        self.sock.settimeout(5)
        self.state = "DATA"
        self.cmd = 0
        self.sb_opt = -1
        self.sb = bytearray()

    def fileno(self) -> int:
        return self.sock.fileno()

    def send(self, data: bytes) -> None:
        self.sock.sendall(data.replace(b"\xff", b"\xff\xff"))

    def _raw(self, data: bytes) -> None:
        try:
            self.sock.sendall(data)
        except OSError:
            pass

    def recv(self) -> bytes | None:
        try:
            data = self.sock.recv(4096)
        except (BlockingIOError, InterruptedError, TimeoutError):
            return b""
        return self._filter(data) if data else None

    def _naws(self) -> None:
        payload = bytes([0, COLS & 0xFF, 0, ROWS & 0xFF]).replace(b"\xff", b"\xff\xff")
        self._raw(bytes([IAC, SB, OPT_NAWS]) + payload + bytes([IAC, SE]))

    def _filter(self, data: bytes) -> bytes:
        out = bytearray()
        for b in data:
            st = self.state
            if st == "DATA":
                if b == IAC:
                    self.state = "IAC"
                else:
                    out.append(b)
            elif st == "IAC":
                if b == IAC:
                    out.append(IAC); self.state = "DATA"
                elif b in (DO, DONT, WILL, WONT):
                    self.cmd = b; self.state = "OPT"
                elif b == SB:
                    self.sb_opt = -1; self.sb.clear(); self.state = "SB"
                else:
                    self.state = "DATA"
            elif st == "OPT":
                self._negotiate(self.cmd, b); self.state = "DATA"
            elif st == "SB":
                if b == IAC:
                    self.state = "SB_IAC"
                elif self.sb_opt == -1:
                    self.sb_opt = b
                elif len(self.sb) < 256:
                    self.sb.append(b)
                else:
                    self.sb.clear(); self.state = "DATA"
            elif st == "SB_IAC":
                if b == IAC:
                    self.sb.append(IAC); self.state = "SB"
                else:
                    if b == SE and self.sb_opt == OPT_TTYPE and self.sb[:1] == b"\x01":
                        self._raw(bytes([IAC, SB, OPT_TTYPE, 0]) + b"P4G3RNET" + bytes([IAC, SE]))
                    self.state = "DATA"
        return bytes(out)

    def _negotiate(self, cmd: int, opt: int) -> None:
        if cmd == DO:
            if opt in (OPT_NAWS, OPT_BINARY, OPT_TTYPE):
                self._raw(bytes([IAC, WILL, opt]))
                if opt == OPT_NAWS:
                    self._naws()
            else:
                self._raw(bytes([IAC, WONT, opt]))
        elif cmd == WILL:
            if opt in (OPT_ECHO, OPT_SGA, OPT_BINARY):
                self._raw(bytes([IAC, DO, opt]))
            else:
                self._raw(bytes([IAC, DONT, opt]))


def _rgb(p, idx: int):
    r, g, b = PALETTE[idx % 16]
    return p.rgb(r, g, b)


def render(p, vt: VT) -> None:
    p.clear(_rgb(p, 0))
    for y in range(min(vt.rows, ROWS)):
        row = vt.grid[y]
        x = 0
        while x < vt.cols:
            ch, fg, bg = row[x]
            # group a run of same colour
            run = ch
            x2 = x + 1
            while x2 < vt.cols and row[x2][1] == fg and row[x2][2] == bg:
                run += row[x2][0]
                x2 += 1
            if bg:
                p.fill_rect(x * CW, y * CH, len(run) * CW, CH, _rgb(p, bg))
            if run.strip():
                draw_text(p, x * CW, y * CH, run, _rgb(p, fg), 1)
            x = x2
    p.fill_rect(0, 208, 480, 14, p.rgb(0, 0, 42))
    draw_text(p, 4, 211, "D-pad: move   A: select   B: back   Hold B: help / keyboard", p.rgb(160, 220, 180), 1)
    p.flip()


def render_osk(p, vt: VT, sel_r: int, sel_c: int, shift: bool) -> None:
    render(p, vt)
    base_y = 222 - (len(OSK_ROWS) + 1) * 14
    p.fill_rect(0, base_y - 2, 480, 222 - base_y + 2, p.rgb(0, 0, 40))
    for r, keyrow in enumerate(OSK_ROWS):
        for c, kch in enumerate(keyrow):
            disp = kch.upper() if shift and len(kch) == 1 else kch
            x = 8 + c * (70 if r == len(OSK_ROWS) - 1 else 30)
            y = base_y + r * 14
            if r == sel_r and c == sel_c:
                p.fill_rect(x - 2, y - 1, max(14, len(disp) * 6 + 4), 13, p.rgb(0, 180, 0))
                draw_text(p, x, y, disp, p.rgb(0, 0, 0), 1)
            else:
                draw_text(p, x, y, disp, p.rgb(220, 220, 220), 1)
    hint = "A=type  B=delete  Hold B=help  Select Close to return"
    draw_text(p, 8, base_y + len(OSK_ROWS) * 14, hint, p.rgb(120, 120, 120), 1)
    p.flip()


HELP_PAGES = [
    ("WELCOME TO P4G3RNET", (
        "The BBS is back. It fits in your pocket.",
        "",
        "Use D-pad to move through menu choices.",
        "GREEN A selects or continues. RED B backs out.",
        "Hold RED B for this guide anytime.",
        "",
        "D-pad left/right: change help page.",
        "GREEN A: open keyboard. RED B: resume.",
        "Long RED from keyboard: return to help.",
    )),
    ("LEGEND OF THE RED PINEAPPLE", (
        "Games > L.O.R.P. is the flagship adventure.",
        "Pick a class and explore the Grid.",
        "Single runs spend a turn; auto-run spends more.",
        "Bank creds, buy gear, repair, train in the Dojo.",
        "Challenge rivals and check the Wall of Sheep.",
        "Camp > Field Guide: detailed game tips.",
        "Numbers: Up/Down change value; Left/Right step.",
        "Pineapple codes are optional text entry.",
        "All credits are virtual. No real money.",
    )),
    ("KEYBOARD AND COMMUNITY", (
        "Hold RED B then GREEN A for the keyboard.",
        "D-pad selects a key. Green types it; Red deletes.",
        "Shift toggles case. Space inserts a space.",
        "Enter submits; Close returns without submitting.",
        "Exit disconnects and restores the Pager UI.",
        "Use a unique password for this BBS only.",
        "Explore mail, chat, boards, news and other doors.",
        "On old-style hotkey prompts, type its letter.",
        "Telnet is plaintext. Use trusted networks only.",
    )),
]

def render_help(p, page):
    p.clear(p.rgb(0, 0, 22))
    title, lines = HELP_PAGES[page]
    draw_text(p, 10, 8, title, p.rgb(100, 255, 140), 2)
    p.fill_rect(10, 28, 460, 2, p.rgb(60, 150, 80))
    for i, line in enumerate(lines):
        draw_text(p, 10, 38 + i * 16, line, p.rgb(220, 235, 225), 1)
    draw_text(p, 10, 202, f"{page + 1}/{len(HELP_PAGES)}  LEFT/RIGHT: pages   GREEN: keyboard   RED: resume",
              p.rgb(140, 210, 160), 1)
    p.flip()


def main() -> int:
    try:
        from pagerctl import Pager
    except ImportError:
        sys.stderr.write("pagerctl not found. Install pinned community pagerctl.py from README.\n")
        return 1

    try:
        if not HOST:
            raise OSError("Configure a BBS host first")
        conn = TelnetConn(HOST, PORT)
    except OSError as e:
        sys.stderr.write(f"Could not connect to {HOST}:{PORT}: {e}\n")
        return 1

    vt = VT(COLS, ROWS)
    osk = False
    help_active = True
    help_page = 0
    red_started = None
    red_long = False
    sel_r = sel_c = 0
    shift = False

    p = Pager()
    if p.init() != 0:
        conn.sock.close()
        return 1
    try:
        p.set_rotation(270)
        render_help(p, help_page)
        while True:
            r, _, _ = select.select([conn], [], [], 0.03)
            if conn in r:
                data = conn.recv()
                if data is None:
                    break  # TCP EOF, not a negotiation-only packet
                if data:
                    vt.feed(data)

            cur, pressed, released = p.poll_input()
            red_short = False
            now = time.monotonic()
            if pressed & Pager.BTN_B:
                red_started = now
                red_long = False
            if red_started is not None and cur & Pager.BTN_B and now - red_started >= 0.7 and not red_long:
                red_long = True
                help_active = True
                osk = False
                help_page = 0
                render_help(p, help_page)
            if released & Pager.BTN_B:
                red_short = red_started is not None and not red_long
                red_started = None
                red_long = False

            if help_active:
                if pressed & (Pager.BTN_LEFT | Pager.BTN_UP):
                    help_page = (help_page - 1) % len(HELP_PAGES)
                    render_help(p, help_page)
                elif pressed & (Pager.BTN_RIGHT | Pager.BTN_DOWN):
                    help_page = (help_page + 1) % len(HELP_PAGES)
                    render_help(p, help_page)
                elif pressed & Pager.BTN_A:
                    help_active = False
                    osk = True
                    vt.dirty = True
                elif red_short:
                    help_active = False
                    vt.dirty = True
                if help_active:
                    continue
                # Do not leak the dismissing button into the server session.
                pressed = 0
                red_short = False
            if not osk:
                if pressed & Pager.BTN_UP:
                    conn.send(b"\x1b[A")
                elif pressed & Pager.BTN_DOWN:
                    conn.send(b"\x1b[B")
                elif pressed & Pager.BTN_RIGHT:
                    conn.send(b"\x1b[C")
                elif pressed & Pager.BTN_LEFT:
                    conn.send(b"\x1b[D")
                elif pressed & Pager.BTN_A:
                    conn.send(b"\r")
                elif red_short:
                    conn.send(b"\x1b")
                elif pressed & Pager.BTN_POWER:
                    osk = True
                    vt.dirty = True
            else:  # on-screen keyboard
                if pressed & Pager.BTN_POWER:
                    osk = False
                    vt.dirty = True
                elif pressed & Pager.BTN_UP:
                    sel_r = (sel_r - 1) % len(OSK_ROWS)
                    sel_c = min(sel_c, len(OSK_ROWS[sel_r]) - 1)
                elif pressed & Pager.BTN_DOWN:
                    sel_r = (sel_r + 1) % len(OSK_ROWS)
                    sel_c = min(sel_c, len(OSK_ROWS[sel_r]) - 1)
                elif pressed & Pager.BTN_LEFT:
                    sel_c = (sel_c - 1) % len(OSK_ROWS[sel_r])
                elif pressed & Pager.BTN_RIGHT:
                    sel_c = (sel_c + 1) % len(OSK_ROWS[sel_r])
                elif pressed & Pager.BTN_A:
                    kch = OSK_ROWS[sel_r][sel_c]
                    if kch == "Shift":
                        shift = not shift
                    elif kch == "Enter":
                        conn.send(b"\r")
                        osk = False
                        vt.dirty = True
                    elif kch == "Close":
                        osk = False
                        vt.dirty = True
                    elif kch == "Exit":
                        break
                    elif kch == "Space":
                        conn.send(b" ")
                    else:
                        conn.send((kch.upper() if shift else kch).encode())
                elif red_short:
                    conn.send(b"\x7f")  # backspace

            if osk and (vt.dirty or pressed or red_short):
                render_osk(p, vt, sel_r, sel_c, shift)
                vt.dirty = False
            elif vt.dirty:
                render(p, vt)
                vt.dirty = False
            else:
                time.sleep(0.01)

    finally:
        p.cleanup()
        conn.sock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
