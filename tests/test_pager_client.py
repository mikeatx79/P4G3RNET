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



def test_text_entry_mode_is_explicit_and_split_safe():
    vt = VT(40, 13)
    vt.feed(b"Press any button to continue.")
    assert not vt.text_entry
    vt.feed(b"\x1b[?90")
    vt.feed(b"01h")
    assert vt.text_entry
    vt.feed(b"\x1b[?9001l")
    assert not vt.text_entry


def test_startup_and_help_use_buttons_not_keyboard():
    import types
    from unittest.mock import patch
    import pagerbbs_client as client
    class FakePager:
        BTN_A, BTN_B, BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT = 16, 32, 1, 2, 4, 8
        def __init__(self):
            self.inputs = iter([
                (16, 16, 0),  # Green selects main menu
                (32, 32, 0),  # start holding Red
                (32, 0, 0),   # Red held: open help
                (0, 0, 32),   # release Red: stay in help
                (16, 16, 0),  # Green dismisses help, not sent to server
                (16, 16, 0),  # Green selects again
                (16, 16, 0),  # dismiss disconnect notice
            ])
        def init(self): return 0
        def set_rotation(self, rotation): pass
        def cleanup(self): pass
        def poll_input(self): return next(self.inputs)
    class Conn:
        def __init__(self):
            self.chunks = iter([b"MAIN MENU", b"", b"", b"", b"", b"", None])
            self.sent = []
        def recv(self): return next(self.chunks)
        def send(self, b): self.sent.append(b)
        def close(self): pass
    conn = Conn()
    with patch.dict(sys.modules, {"pagerctl": types.SimpleNamespace(Pager=FakePager)}), \
         patch.object(client, "HOST", "test"), \
         patch.object(client, "SSHConn", return_value=conn), \
         patch.object(client.select, "select", return_value=([conn], [], [])), \
         patch.object(client.time, "monotonic", side_effect=[0, 1, 2, 3, 4, 5]), \
         patch.object(client.time, "sleep"), \
         patch.object(client, "render"), \
         patch.object(client, "render_help") as help_view, \
         patch.object(client, "render_osk") as keyboard:
        assert client.main() == 0
        assert conn.sent == [b"\r", b"\r"]
        assert help_view.call_count == 1
        assert keyboard.call_count == 0
