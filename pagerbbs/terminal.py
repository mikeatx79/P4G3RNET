"""ANSI terminal rendering for Pager BBS.

Everything here produces plain ``str`` (Unicode). The transport layer encodes
to bytes using the session's charset (UTF-8, CP437, or ASCII). Keeping this
module encoding-agnostic lets the same screen code serve a modern UTF-8 client,
a classic CP437 BBS terminal, and a dumb ASCII telnet all at once.

Two color conveniences:

* :func:`sgr` / :func:`color` build raw ANSI SGR sequences.
* :func:`render_pipes` expands classic BBS "pipe codes" (``|00``..``|23``,
  Renegade/Mystic style) so screen text can be authored portably and rendered
  (or stripped) depending on whether the client wants color.

Layout helpers (:func:`visible_len`, :func:`center`, :func:`wrap`, :func:`box`)
all measure *visible* width, ignoring pipe/ANSI codes, and target a configurable
width so the same screen reflows for an 80-column desktop or a ~53-column Pager.
"""

from __future__ import annotations

import re

ESC = "\x1b"
CSI = "\x1b["

RESET = CSI + "0m"
BOLD = CSI + "1m"

CLEAR_SCREEN = CSI + "2J" + CSI + "H"
CLEAR_LINE = CSI + "2K"
HIDE_CURSOR = CSI + "?25l"
SHOW_CURSOR = CSI + "?25h"
SAVE_CURSOR = ESC + "7"
RESTORE_CURSOR = ESC + "8"

# --- Colors ---------------------------------------------------------------

# DOS/CGA color index -> ANSI SGR foreground base code (30-37). Bright colors
# (index 8-15) add the bold attribute, which is how classic BBS ANSI worked.
_DOS_TO_ANSI = {0: 30, 1: 34, 2: 32, 3: 36, 4: 31, 5: 35, 6: 33, 7: 37}

# Named indices for readable screen code.
BLACK, BLUE, GREEN, CYAN, RED, MAGENTA, BROWN, GREY = range(8)
DARKGREY, LIGHTBLUE, LIGHTGREEN, LIGHTCYAN = 8, 9, 10, 11
LIGHTRED, LIGHTMAGENTA, YELLOW, WHITE = 12, 13, 14, 15


def sgr(*codes: int | str) -> str:
    """Build an ANSI SGR escape from numeric codes, e.g. ``sgr(1, 32)``."""
    return CSI + ";".join(str(c) for c in codes) + "m"


def color(fg: int | None = None, bg: int | None = None) -> str:
    """Return an SGR sequence for a DOS/CGA foreground (0-15) and background
    (0-7). ``fg``/``bg`` may be ``None`` to leave that channel unset.
    """
    codes: list[int] = []
    if fg is not None:
        n = fg & 0x07
        # Emit intensity explicitly: 1 (bold) for bright colors, 22 (normal)
        # otherwise. Without the explicit 22 a preceding bright color's bold
        # attribute bleeds into a following normal color.
        codes.append(1 if fg >= 8 else 22)
        codes.append(_DOS_TO_ANSI[n])
    if bg is not None:
        codes.append(40 + (_DOS_TO_ANSI[bg & 0x07] - 30))
    if not codes:
        return ""
    return sgr(*codes)


def move(row: int, col: int) -> str:
    """Cursor to (1-based) row, col."""
    return f"{CSI}{row};{col}H"


# --- Pipe codes -----------------------------------------------------------

_PIPE_RE = re.compile(r"\|(\d\d)")


def _pipe_to_ansi(code: int) -> str:
    if 0 <= code <= 15:  # foreground
        return color(fg=code)
    if 16 <= code <= 23:  # background 0-7
        return color(bg=code - 16)
    return ""  # unknown -> drop


def render_pipes(text: str, use_color: bool = True) -> str:
    """Expand ``|NN`` pipe codes to ANSI (``use_color=True``) or strip them."""

    def repl(m: re.Match[str]) -> str:
        if not use_color:
            return ""
        return _pipe_to_ansi(int(m.group(1)))

    return _PIPE_RE.sub(repl, text)


def strip_pipes(text: str) -> str:
    """Remove pipe color codes from text.

    Use on USER-authored free text before embedding it in a colored line, so a
    user can't inject ``|NN`` codes to recolor or spoof other users' screens.
    Raw control characters can't reach here (the line editor filters them at
    input), so removing pipe codes is sufficient.
    """
    return _PIPE_RE.sub("", text)


_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b[78]")


def visible_len(text: str) -> int:
    """Length of ``text`` as seen on screen: excludes pipe and ANSI codes."""
    return len(_ANSI_RE.sub("", _PIPE_RE.sub("", text)))


def _visible(text: str) -> str:
    return _ANSI_RE.sub("", _PIPE_RE.sub("", text))


# --- Box drawing ----------------------------------------------------------

_BOX = {
    "single": dict(tl="┌", tr="┐", bl="└", br="┘",
                   h="─", v="│", lt="├", rt="┤"),
    "double": dict(tl="╔", tr="╗", bl="╚", br="╝",
                   h="═", v="║", lt="╠", rt="╣"),
    "ascii": dict(tl="+", tr="+", bl="+", br="+", h="-", v="|", lt="+", rt="+"),
}


def hline(width: int, style: str = "single") -> str:
    b = _BOX.get(style, _BOX["single"])
    return b["h"] * max(0, width)


def center(text: str, width: int, fill: str = " ") -> str:
    """Center ``text`` in ``width`` visible columns (pipe/ANSI-aware)."""
    pad = width - visible_len(text)
    if pad <= 0:
        return text
    left = pad // 2
    right = pad - left
    return fill * left + text + fill * right


def ljust(text: str, width: int, fill: str = " ") -> str:
    pad = width - visible_len(text)
    return text + (fill * pad if pad > 0 else "")


def rjust(text: str, width: int, fill: str = " ") -> str:
    pad = width - visible_len(text)
    return (fill * pad if pad > 0 else "") + text


def wrap(text: str, width: int) -> list[str]:
    """Word-wrap to ``width`` visible columns. Preserves explicit newlines.

    Pipe/ANSI codes do not count toward width. Very long single words are hard
    broken.
    """
    out: list[str] = []
    for para in text.split("\n"):
        if not para:
            out.append("")
            continue
        line = ""
        for word in para.split(" "):
            candidate = word if not line else f"{line} {word}"
            if visible_len(candidate) <= width:
                line = candidate
            else:
                if line:
                    out.append(line)
                # hard-break an over-long word
                while visible_len(word) > width:
                    out.append(word[:width])
                    word = word[width:]
                line = word
        out.append(line)
    return out


def box(
    lines: list[str],
    width: int | None = None,
    style: str = "single",
    title: str | None = None,
    pad: int = 1,
) -> list[str]:
    """Wrap ``lines`` in a bordered box, returning the rendered rows.

    :param width: inner content width; if ``None`` it fits the longest line.
    :param style: ``"single"``, ``"double"`` or ``"ascii"``.
    :param title: optional title drawn into the top border.
    :param pad: spaces of left/right padding inside the border.
    """
    b = _BOX.get(style, _BOX["single"])
    content_w = width if width is not None else max(
        (visible_len(x) for x in lines), default=0
    )
    inner = content_w + pad * 2

    top = b["tl"] + b["h"] * inner + b["tr"]
    if title:
        t = f" {title} "
        if visible_len(t) <= inner:
            # embed the title starting a couple cells in
            start = 2
            bar = list(b["h"] * inner)
            for i, ch in enumerate(t):
                if start + i < len(bar):
                    bar[start + i] = ch
            top = b["tl"] + "".join(bar) + b["tr"]

    rows = [top]
    padding = " " * pad
    for ln in lines:
        rows.append(b["v"] + padding + ljust(ln, content_w) + padding + b["v"])
    rows.append(b["bl"] + b["h"] * inner + b["br"])
    return rows


def to_ascii_box(text: str) -> str:
    """Downgrade Unicode box-drawing glyphs to ASCII for dumb terminals."""
    trans = {
        "┌": "+", "┐": "+", "└": "+", "┘": "+",
        "─": "-", "│": "|", "├": "+", "┤": "+",
        "╔": "+", "╗": "+", "╚": "+", "╝": "+",
        "═": "=", "║": "|", "╠": "+", "╣": "+",
        "░": "#", "▒": "#", "▓": "#", "█": "#",
    }
    return text.translate({ord(k): v for k, v in trans.items()})
