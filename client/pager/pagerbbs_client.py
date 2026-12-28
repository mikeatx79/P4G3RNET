#!/usr/bin/env python3
"""Pager BBS client for the Hak5 WiFi Pineapple Pager (pagerctl framebuffer app).

Connects over SSH using the Pager's own persistent key. Six buttons drive
menus; the full-screen keyboard is reserved for occasional text input.
Config: PAGERBBS_HOST, PAGERBBS_PORT, PAGERBBS_USER, PAGERBBS_KEY,
PAGERBBS_KNOWN_HOSTS.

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
import textwrap
import subprocess

from vt import PALETTE, VT
from bitmap import draw_text

HOST = os.environ.get("PAGERBBS_HOST", "")
PORT = int(os.environ.get("PAGERBBS_PORT", "2222"))

# Double-size bitmap: 40 columns, 13 rows, plus controls.
CW, CH = 12, 16
COLS, ROWS = 40, 13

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
    ("Space", "Shift", "Del", "Enter", "Cancel"),
]


class SSHConn:
    """Use stock OpenSSH, a raw local PTY, and a pinned server host key."""

    def __init__(self, host, port):
        import pty
        import tty
        import fcntl
        import termios
        import struct
        self.master, slave = pty.openpty()
        try:
            tty.setraw(slave)
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
            env = dict(os.environ, TERM="P4G3RNET")
            self.proc = subprocess.Popen([
                "ssh", "-F", "/dev/null", "-tt", "-p", str(port),
                "-l", os.environ["PAGERBBS_USER"],
                "-i", os.environ["PAGERBBS_KEY"],
                "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
                "-o", "StrictHostKeyChecking=yes",
                "-o", "UserKnownHostsFile=" + os.environ["PAGERBBS_KNOWN_HOSTS"],
                "-o", "GlobalKnownHostsFile=/dev/null",
                "-o", "ConnectTimeout=10", "-o", "LogLevel=ERROR",
                "--", host,
            ], stdin=slave, stdout=slave, stderr=slave, env=env)
        except BaseException:
            os.close(self.master)
            raise
        finally:
            os.close(slave)

    def fileno(self):
        return self.master

    def recv(self):
        try:
            return os.read(self.master, 4096) or None
        except OSError as exc:
            if exc.errno == 5:  # Linux PTY EOF
                return None
            raise

    def send(self, data):
        if self.proc.poll() is None:
            os.write(self.master, data)

    def close(self):
        os.close(self.master)
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()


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
    if idx % 16 == 8:
        return p.rgb(165, 165, 180)  # legible dim text on the tiny display
    r, g, b = PALETTE[idx % 16]
    return p.rgb(r, g, b)


CONTROL_PROFILES = {
    9002: ("BACK", "SELECT", "< ^ v >"),
    9003: ("NEXT", "NEXT", "< ^ v >"),
    9004: ("CANCEL", "OK", "< ^ v >"),
    9005: ("LEAVE", "COMPOSE", ""),
    9006: ("BACK", "NEXT", "< ^ v >"),
    9007: ("BACK", "OK", "< ^ v >"),
}


def render_controls(p, red, green, directions):
    """Fixed spatial legend matching the Pager's Red, Green, D-pad layout."""
    p.fill_rect(0, 208, 480, 14, p.rgb(0, 0, 42))
    draw_text(p, 4, 208, red, p.rgb(255, 120, 120), 2)
    draw_text(p, 150, 208, green, p.rgb(120, 255, 150), 2)
    draw_text(p, 476 - len(directions) * CW, 208, directions,
              p.rgb(205, 185, 255), 2)


def render(p, vt: VT, disconnected=False) -> None:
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
            selected = fg == 0 and bg == 2
            if bg:
                background = p.rgb(20, 87, 57) if selected else _rgb(p, bg)
                p.fill_rect(x * CW, y * CH, len(run) * CW, CH, background)
            if run.strip():
                foreground = p.rgb(225, 255, 232) if selected else _rgb(p, fg)
                draw_text(p, x * CW, y * CH, run, foreground, 2)
            x = x2
    if disconnected:
        render_controls(p, "EXIT", "EXIT", "")
    else:
        render_controls(p, *CONTROL_PROFILES[vt.controls])
    p.flip()


def render_osk(p, vt: VT, sel_r: int, sel_c: int, shift: bool) -> None:
    p.clear(p.rgb(0, 0, 30))
    preview = "".join(cell[0] for cell in vt.grid[vt.cy]).rstrip()
    draw_text(p, 4, 4, preview[-39:] or ("KEYBOARD [CAPS]" if shift else "KEYBOARD"), p.rgb(130, 255, 170), 2)
    for r, keyrow in enumerate(OSK_ROWS):
        slot = 94 if r == len(OSK_ROWS) - 1 else 47
        for c, kch in enumerate(keyrow):
            disp = kch.upper() if shift and len(kch) == 1 else kch
            scale = 3 if len(disp) == 1 else 2
            x, y = 5 + c * slot, 27 + r * 27
            active = r == sel_r and c == sel_c
            p.fill_rect(x, y, slot - 4, 25, p.rgb(90, 255, 120) if active else p.rgb(25, 42, 65))
            draw_text(p, x + (slot - 4 - len(disp) * 6 * scale) // 2,
                      y + (25 - 7 * scale) // 2, disp,
                      p.rgb(0, 0, 0) if active else p.rgb(235, 245, 255), scale)
    render_controls(p, "CANCEL", "TYPE", "< ^ v >")
    p.flip()


HELP_PAGES = [
    ("P4G3RNET", (
        "Welcome to the pocket BBS.",
        "Arrows: move through choices.",
        "Green: select or continue.",
        "Red: go back.",
        "Hold Red: open this guide.",
        "Your Pager key signs you in.",
        "No BBS password needed.",
    )),
    ("RED PINEAPPLE", (
        "Games > Legend of the Red Pineapple",
        "Choose a class. Explore the Grid.",
        "Fight rivals, bank credits, buy gear.",
        "Camp > Field Guide for game tips.",
        "Up/down adjusts amounts.",
        "Left/right changes the step.",
        "Credits are virtual, not real money.",
    )),
    ("OPTIONAL KEYBOARD", (
        "Only needed for text or codes.",
        "Opens only for a text prompt.",
        "Arrows select; Green types.",
        "Del deletes. Shift changes case.",
        "Enter submits; Red cancels.",
        "The keyboard is not a menu.",
        "Hold Red to return to this guide.",
    )),
]

def render_help(p, page):
    p.clear(p.rgb(0, 0, 22))
    title, lines = HELP_PAGES[page]
    draw_text(p, 8, 6, title, p.rgb(100, 255, 140), 3)
    p.fill_rect(8, 31, 464, 2, p.rgb(60, 150, 80))
    wrapped = [part for line in lines for part in textwrap.wrap(line, 38)]
    for i, line in enumerate(wrapped[:10]):
        draw_text(p, 8, 38 + i * 16, line, p.rgb(220, 235, 225), 2)
    draw_text(p, 432, 12, f"{page + 1}/{len(HELP_PAGES)}", p.rgb(140, 210, 160), 2)
    render_controls(p, "CLOSE", "CLOSE", "< ^ v >")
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
        conn = SSHConn(HOST, PORT)
    except OSError as e:
        sys.stderr.write(f"Could not connect to {HOST}:{PORT}: {e}\n")
        return 1

    vt = VT(COLS, ROWS)
    osk = False
    help_active = False
    help_page = 0
    red_started = None
    red_long = False
    sel_r = sel_c = 0
    shift = False

    p = Pager()
    if p.init() != 0:
        conn.close()
        return 1
    try:
        p.set_rotation(270)
        vt.feed(b"Connecting to P4G3RNET...")
        render(p, vt)
        while True:
            r, _, _ = select.select([conn], [], [], 0.03)
            if conn in r:
                data = conn.recv()
                if data is None:
                    vt.feed(b"\r\n\r\nDisconnected. Green/Red to exit.")
                    render(p, vt, disconnected=True)
                    while True:
                        _, pressed, _ = p.poll_input()
                        if pressed & (Pager.BTN_A | Pager.BTN_B):
                            break
                        time.sleep(0.05)
                    break
                if data:
                    vt.feed(data)
                    if osk != vt.text_entry and not help_active:
                        osk = vt.text_entry
                        sel_r = sel_c = 0
                        shift = False
                        vt.dirty = True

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
                    osk = vt.text_entry
                    vt.dirty = True
                elif red_short:
                    help_active = False
                    osk = vt.text_entry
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
            else:  # on-screen keyboard
                if pressed & Pager.BTN_UP:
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
                    elif kch == "Del":
                        conn.send(b"\x7f")
                    elif kch == "Cancel":
                        conn.send(b"\x1b")
                        osk = False
                        vt.dirty = True
                    elif kch == "Space":
                        conn.send(b" ")
                    else:
                        conn.send((kch.upper() if shift else kch).encode())
                elif red_short:
                    conn.send(b"\x1b")  # cancel text prompt
                    osk = False
                    vt.dirty = True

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
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
