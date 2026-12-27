"""Host-side regressions; no hardware needed."""
import os
import socket
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "client", "pager"))

from pagerbbs_client import TelnetConn, IAC, DO, OPT_NAWS
from bitmap import draw_text
from vt import VT


def test_negotiation_only_is_not_eof(monkeypatch):
    local, peer = socket.socketpair()
    try:
        monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: local)
        conn = TelnetConn("test", 2323)
        peer.sendall(bytes([IAC, DO, OPT_NAWS]))
        assert conn.recv() == b""
        assert peer.recv(64).startswith(bytes([IAC, 251, OPT_NAWS]))
        peer.sendall(b"Handle")
        assert conn.recv() == b"Handle"
        peer.close()
        assert conn.recv() is None
    finally:
        local.close()
        peer.close()


def test_split_utf8_and_escape():
    vt = VT(10, 2)
    data = "┌".encode()
    vt.feed(data[:1])
    vt.feed(data[1:])
    assert vt.grid[0][0][0] == "┌"
    vt.feed(b"\x1b[2;")
    vt.feed(b"3H!")
    assert vt.grid[1][2][0] == "!"


def test_bitmap_fits_fixed_cells():
    class FakePager:
        def __init__(self):
            self.rectangles = []
        def fill_rect(self, x, y, w, h, color):
            self.rectangles.append((x, y, w, h, color))

    p = FakePager()
    draw_text(p, 0, 0, "Ab┌", 5)
    assert p.rectangles
    assert all(0 <= x and x + w <= 18 and 0 <= y and y + h <= 7
               for x, y, w, h, color in p.rectangles)


def test_pager_terminal_type_negotiation(monkeypatch):
    from pagerbbs_client import OPT_TTYPE, SB, SE
    local, peer = socket.socketpair()
    try:
        monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: local)
        conn = TelnetConn("test", 2323)
        peer.sendall(bytes([IAC, DO, OPT_TTYPE]))
        assert conn.recv() == b""
        assert peer.recv(3) == bytes([IAC, 251, OPT_TTYPE])
        peer.sendall(bytes([IAC, SB, OPT_TTYPE, 1, IAC, SE]))
        assert conn.recv() == b""
        assert peer.recv(64) == bytes([IAC, SB, OPT_TTYPE, 0]) + b"P4G3RNET" + bytes([IAC, SE])
    finally:
        local.close()
        peer.close()
