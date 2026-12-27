import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "client", "pager")
)

from vt import VT  # noqa: E402


def _row_text(vt: VT, y: int) -> str:
    return "".join(c[0] for c in vt.grid[y]).rstrip()


def test_printable_and_wrap():
    vt = VT(10, 3)
    vt.feed(b"hello")
    assert _row_text(vt, 0) == "hello"
    assert (vt.cx, vt.cy) == (5, 0)


def test_crlf():
    vt = VT(10, 3)
    vt.feed(b"ab\r\ncd")
    assert _row_text(vt, 0) == "ab"
    assert _row_text(vt, 1) == "cd"


def test_cursor_position_and_overwrite():
    vt = VT(20, 5)
    vt.feed(b"\x1b[2;3Hhi")  # row 2 col 3 (1-based)
    assert vt.grid[1][2][0] == "h"
    assert vt.grid[1][3][0] == "i"


def test_sgr_color():
    vt = VT(20, 3)
    vt.feed(b"\x1b[31mR\x1b[0mN")
    assert vt.grid[0][0] == ("R", 1, 0)   # red fg
    assert vt.grid[0][1] == ("N", 7, 0)   # reset -> default fg


def test_bold_makes_bright():
    vt = VT(20, 3)
    vt.feed(b"\x1b[1;32mG")  # bold + green -> bright green (index 10)
    assert vt.grid[0][0] == ("G", 10, 0)


def test_erase_display_clears():
    vt = VT(10, 3)
    vt.feed(b"junk\x1b[2J")
    assert _row_text(vt, 0) == ""
    assert (vt.cx, vt.cy) == (0, 0)


def test_split_escape_across_feeds():
    vt = VT(20, 3)
    vt.feed(b"\x1b[2")     # incomplete
    vt.feed(b";3Hx")       # completes CUP then writes x
    assert vt.grid[1][2][0] == "x"
