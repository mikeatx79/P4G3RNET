from pagerbbs import terminal as t


def test_pipe_render_and_visible_len():
    s = "|04red|07 normal"
    assert t.visible_len(s) == len("red normal")
    rendered = t.render_pipes(s, use_color=True)
    assert "\x1b[" in rendered and "31" in rendered  # red -> ANSI 31
    stripped = t.render_pipes(s, use_color=False)
    assert stripped == "red normal"


def test_color_mapping_pc_to_ansi():
    # DOS blue (1) -> ANSI 34, red (4) -> 31; bright adds bold(1)
    assert "34" in t.color(fg=t.BLUE)
    assert "31" in t.color(fg=t.RED)
    assert t.color(fg=t.WHITE).startswith("\x1b[1;")  # bright -> bold


def test_center_and_wrap():
    assert t.visible_len(t.center("ab", 10)) == 10
    lines = t.wrap("one two three four five", 9)
    assert all(t.visible_len(x) <= 9 for x in lines)
    assert " ".join(lines).split() == ["one", "two", "three", "four", "five"]


def test_box():
    rows = t.box(["hi", "there"], width=10, style="single")
    assert rows[0].startswith("┌") and rows[-1].startswith("└")
    assert all(len(r) == len(rows[0]) for r in rows)


def test_ascii_downgrade():
    assert t.to_ascii_box("┌─┐│└┘") == "+-+|++"
