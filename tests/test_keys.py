from pagerbbs import keys
from pagerbbs.keys import KeyDecoder


def test_arrows_and_specials():
    d = KeyDecoder()
    assert d.feed(b"\x1b[A") == [keys.UP]
    assert d.feed(b"\x1b[B") == [keys.DOWN]
    assert d.feed(b"\x1b[C") == [keys.RIGHT]
    assert d.feed(b"\x1b[D") == [keys.LEFT]
    assert d.feed(b"\x1b[3~") == [keys.DELETE]


def test_enter_backspace_tab():
    d = KeyDecoder()
    assert d.feed(b"\r\n") == [keys.ENTER]   # CR swallows following LF
    assert d.feed(b"\x7f") == [keys.BACKSPACE]
    assert d.feed(b"\t") == [keys.TAB]


def test_printable_and_utf8():
    d = KeyDecoder()
    assert d.feed(b"abc") == ["a", "b", "c"]
    assert d.feed("é".encode("utf-8")) == ["é"]


def test_lone_escape_needs_flush():
    d = KeyDecoder()
    assert d.feed(b"\x1b") == []       # ambiguous, buffered
    assert d.buffered() is True
    assert d.flush() == [keys.ESC]     # timeout -> real Escape


def test_split_arrow_across_feeds():
    d = KeyDecoder()
    assert d.feed(b"\x1b[") == []
    assert d.feed(b"A") == [keys.UP]


def test_cp437_mode():
    d = KeyDecoder(encoding="cp437")
    # 0xDB is the full block in CP437
    assert d.feed(b"\xdb") == ["█"]
