"""A tiny ANSI screen-buffer emulator for the Pager client.

Maintains a cols x rows grid of (char, fg, bg) cells plus a cursor, and applies
the escape sequences the Pager BBS server actually emits: cursor positioning
(CUP), relative moves, erase-display / erase-line, SGR 16-colour, and CR/LF/BS.
That bounded scope keeps it small and reliable — we control the server output.

Colours are stored as (index 0..15, bg 0..7). The renderer maps them to RGB.
"""

from __future__ import annotations

import codecs

DEFAULT_FG = 7
DEFAULT_BG = 0

# DOS/ANSI-order 16-colour palette (RGB), index 0..15.
PALETTE = [
    (0, 0, 0), (170, 0, 0), (0, 170, 0), (170, 85, 0),
    (0, 0, 170), (170, 0, 170), (0, 170, 170), (170, 170, 170),
    (85, 85, 85), (255, 85, 85), (85, 255, 85), (255, 255, 85),
    (85, 85, 255), (255, 85, 255), (85, 255, 255), (255, 255, 255),
]
# SGR foreground code (30..37) -> palette base index (DOS order).
_SGR_FG = {30: 0, 31: 1, 32: 2, 33: 3, 34: 4, 35: 5, 36: 6, 37: 7}


class VT:
    def __init__(self, cols: int = 80, rows: int = 24) -> None:
        self.cols = cols
        self.rows = rows
        self.cx = 0
        self.cy = 0
        self.fg = DEFAULT_FG
        self.bg = DEFAULT_BG
        self.bold = False
        self.dirty = True
        self.text_entry = False
        self.controls = 9002  # default menu; old servers remain usable
        self._blank()
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._pending = ""

    def _blank(self) -> None:
        self.grid = [[(" ", DEFAULT_FG, DEFAULT_BG) for _ in range(self.cols)]
                     for _ in range(self.rows)]

    # -- feeding bytes -----------------------------------------------------

    def feed(self, data: bytes) -> None:
        text = self._pending + self._decoder.decode(data)
        self._pending = ""
        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            if ch == "\x1b":
                consumed = self._escape(text, i)
                if consumed == 0:
                    break  # incomplete sequence; wait for more
                i += consumed
                continue
            self._putc(ch)
            i += 1
        if i < n:
            # re-buffer the unconsumed tail (e.g. a split escape sequence)
            self._pending = text[i:]
        self.dirty = True

    def _putc(self, ch: str) -> None:
        o = ord(ch)
        if ch == "\r":
            self.cx = 0
        elif ch == "\n":
            self._newline()
        elif ch == "\b":
            self.cx = max(0, self.cx - 1)
        elif o < 32:
            return
        else:
            if self.cx >= self.cols:
                self.cx = 0
                self._newline()
            fg = self.fg + 8 if (self.bold and self.fg < 8) else self.fg
            self.grid[self.cy][self.cx] = (ch, fg, self.bg)
            self.cx += 1

    def _newline(self) -> None:
        self.cy += 1
        if self.cy >= self.rows:
            self.cy = self.rows - 1
            self.grid.pop(0)
            self.grid.append([(" ", DEFAULT_FG, DEFAULT_BG)
                              for _ in range(self.cols)])

    def _escape(self, text: str, i: int) -> int:
        # returns bytes consumed, or 0 if incomplete
        if i + 1 >= len(text):
            return 0
        c1 = text[i + 1]
        if c1 == "[":
            j = i + 2
            while j < len(text) and not ("@" <= text[j] <= "~"):
                j += 1
            if j >= len(text):
                return 0  # incomplete
            self._csi(text[i + 2:j], text[j])
            return (j - i) + 1
        if c1 in "78":  # save/restore cursor — ignore
            return 2
        return 2  # unknown 2-char escape; skip

    def _csi(self, params: str, final: str) -> None:
        # Private P4G3RNET mode: server is waiting for actual text, not a menu.
        if params == "?9001" and final in ("h", "l"):
            self.text_entry = final == "h"
            return
        # Private, bounded control profiles (not arbitrary remote footer text).
        if final == "h" and params in {"?9002", "?9003", "?9004", "?9005", "?9006", "?9007"}:
            self.controls = int(params[1:])
            return
        nums = [int(x) for x in params.split(";") if x.isdigit()] if params else []
        if final == "H" or final == "f":
            row = (nums[0] if len(nums) > 0 else 1) - 1
            col = (nums[1] if len(nums) > 1 else 1) - 1
            self.cy = max(0, min(self.rows - 1, row))
            self.cx = max(0, min(self.cols - 1, col))
        elif final == "A":
            self.cy = max(0, self.cy - (nums[0] if nums else 1))
        elif final == "B":
            self.cy = min(self.rows - 1, self.cy + (nums[0] if nums else 1))
        elif final == "C":
            self.cx = min(self.cols - 1, self.cx + (nums[0] if nums else 1))
        elif final == "D":
            self.cx = max(0, self.cx - (nums[0] if nums else 1))
        elif final == "J":
            self._erase_display(nums[0] if nums else 0)
        elif final == "K":
            self._erase_line(nums[0] if nums else 0)
        elif final == "m":
            self._sgr(nums or [0])

    def _erase_display(self, mode: int) -> None:
        if mode == 2:
            self._blank()
            self.cx = self.cy = 0

    def _erase_line(self, mode: int) -> None:
        row = self.grid[self.cy]
        if mode == 0:
            for x in range(self.cx, self.cols):
                row[x] = (" ", self.fg, self.bg)
        elif mode == 2:
            self.grid[self.cy] = [(" ", DEFAULT_FG, DEFAULT_BG)
                                  for _ in range(self.cols)]

    def _sgr(self, codes: list[int]) -> None:
        for c in codes:
            if c == 0:
                self.fg, self.bg, self.bold = DEFAULT_FG, DEFAULT_BG, False
            elif c == 1:
                self.bold = True
            elif c == 22:
                self.bold = False
            elif c in _SGR_FG:
                self.fg = _SGR_FG[c]
            elif 40 <= c <= 47:
                self.bg = _SGR_FG[c - 10]
            elif 90 <= c <= 97:
                self.fg = _SGR_FG[c - 60] + 8

