from pagerbbs.doors import dropfiles


def _lines(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    assert raw.count(b"\r\n") >= 1  # CRLF endings
    return raw.decode("ascii").split("\r\n")[:-1]  # drop trailing empty


def test_door32(tmp_path):
    p = tmp_path / "door32.sys"
    dropfiles.write_door32(p, socket_handle=7, handle="neo", real_name="Thomas",
                           security=255, minutes_left=58, node=3)
    lines = _lines(p)
    assert len(lines) == 11
    assert lines[0] == "2"        # telnet
    assert lines[1] == "7"        # socket handle
    assert lines[6] == "neo"      # handle
    assert lines[10] == "3"       # node


def test_dorinfo1(tmp_path):
    p = tmp_path / "dorinfo1.def"
    dropfiles.write_dorinfo1(p, user_first="NEO", user_last="", location="MTX")
    lines = _lines(p)
    assert len(lines) == 12
    assert lines[6] == "NEO"


def test_doorsys(tmp_path):
    p = tmp_path / "door.sys"
    dropfiles.write_doorsys(p, handle="neo", full_name="Thomas A", security=100,
                            minutes_left=45)
    lines = _lines(p)
    assert len(lines) == 52
    assert lines[14] == "100"     # security
    assert lines[35] == "neo"     # alias
    assert lines[19] == "GR"      # ansi graphics
