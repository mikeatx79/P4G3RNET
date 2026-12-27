#!/usr/bin/env python3
"""Portable desktop client for Pager BBS.

A convenience client for testing and daily play from a real terminal. Your
terminal already understands ANSI, so this just bridges bytes and negotiates a
few telnet options (and reports window size).

Usage:
    python3 reference_client.py [host] [port]           # telnet (default)
    python3 reference_client.py --ssh [host] [port]     # delegate to system ssh
    python3 reference_client.py --ssh -u neo eve 2222

Telnet mode puts your terminal in raw mode and forwards keystrokes (arrows,
etc.) straight through; it answers the server's option negotiation, reports
NAWS window size, and updates it on resize. Ctrl-] quits.
"""

from __future__ import annotations

import argparse
import os
import select
import shutil
import signal
import socket
import sys
import termios
import tty

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
OPT_BINARY, OPT_ECHO, OPT_SGA, OPT_TTYPE, OPT_NAWS = 0, 1, 3, 24, 31
TTYPE_IS, TTYPE_SEND = 0, 1
QUIT = 0x1D  # Ctrl-]


def _naws(sock: socket.socket) -> None:
    cols, rows = shutil.get_terminal_size((80, 24))
    payload = bytes([
        (cols >> 8) & 0xFF, cols & 0xFF, (rows >> 8) & 0xFF, rows & 0xFF,
    ]).replace(b"\xff", b"\xff\xff")
    sock.sendall(bytes([IAC, SB, OPT_NAWS]) + payload + bytes([IAC, SE]))


class TelnetClient:
    def __init__(self, sock: socket.socket) -> None:
        self.sock = sock
        self.state = "DATA"
        self.cmd = 0
        self.sb_opt = -1
        self.sb = bytearray()

    def feed(self, data: bytes) -> bytes:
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
                else:
                    self.sb.append(b)
            elif st == "SB_IAC":
                if b == IAC:
                    self.sb.append(IAC); self.state = "SB"
                else:  # SE or other -> end
                    if self.sb_opt == OPT_TTYPE and self.sb[:1] == bytes([TTYPE_SEND]):
                        self.sock.sendall(
                            bytes([IAC, SB, OPT_TTYPE, TTYPE_IS])
                            + os.environ.get("TERM", "xterm").encode()
                            + bytes([IAC, SE])
                        )
                    self.state = "DATA"
        return bytes(out)

    def _negotiate(self, cmd: int, opt: int) -> None:
        s = self.sock
        if cmd == DO:
            if opt in (OPT_NAWS, OPT_TTYPE, OPT_BINARY):
                s.sendall(bytes([IAC, WILL, opt]))
                if opt == OPT_NAWS:
                    _naws(s)
            else:
                s.sendall(bytes([IAC, WONT, opt]))
        elif cmd == WILL:
            if opt in (OPT_ECHO, OPT_SGA, OPT_BINARY):
                s.sendall(bytes([IAC, DO, opt]))
            else:
                s.sendall(bytes([IAC, DONT, opt]))


def run_telnet(host: str, port: int) -> int:
    sock = socket.create_connection((host, port))
    client = TelnetClient(sock)
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    tty.setraw(fd)

    def on_winch(_sig, _frm):
        try:
            _naws(sock)
        except OSError:
            pass

    signal.signal(signal.SIGWINCH, on_winch)
    try:
        while True:
            r, _, _ = select.select([sock, sys.stdin], [], [])
            if sock in r:
                data = sock.recv(4096)
                if not data:
                    break
                os.write(1, client.feed(data))
            if sys.stdin in r:
                keys = os.read(fd, 4096)
                if QUIT in keys:
                    break
                sock.sendall(keys.replace(b"\xff", b"\xff\xff"))
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        sock.close()
    print("\r\nDisconnected.")
    return 0


def run_ssh(host: str, port: int, user: str | None) -> int:
    target = f"{user}@{host}" if user else host
    os.execvp("ssh", ["ssh", "-p", str(port), target])
    return 1  # unreachable


def main() -> int:
    p = argparse.ArgumentParser(description="Pager BBS desktop client")
    p.add_argument("host", nargs="?", default="127.0.0.1")
    p.add_argument("port", nargs="?", type=int)
    p.add_argument("--ssh", action="store_true", help="use SSH (system ssh)")
    p.add_argument("-u", "--user", default=None)
    args = p.parse_args()
    port = args.port or (2222 if args.ssh else 2323)
    if args.ssh:
        return run_ssh(args.host, port, args.user)
    print(f"Connecting to {args.host}:{port} (telnet). Ctrl-] to quit.")
    return run_telnet(args.host, port)


if __name__ == "__main__":
    sys.exit(main())
