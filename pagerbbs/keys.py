"""Keypress decoding for Pager BBS.

Terminals deliver input as a byte stream where a single logical key can be one
byte (``a``, Enter) or a multi-byte escape sequence (arrow keys are
``ESC [ A``). :class:`KeyDecoder` consumes bytes and yields logical keys,
buffering incomplete sequences. A lone ``ESC`` is ambiguous until either more
bytes arrive or a short timeout elapses; the session calls :meth:`flush` on
timeout to emit the pending ESC.

Special keys are returned as the named string constants below. Printable input
is returned as a single-character string decoded with the session's charset.
"""

from __future__ import annotations

# Special key tokens (multi-character so they never collide with a printable
# single character).
UP = "UP"
DOWN = "DOWN"
LEFT = "LEFT"
RIGHT = "RIGHT"
ENTER = "ENTER"
ESC = "ESC"
BACKSPACE = "BACKSPACE"
TAB = "TAB"
DELETE = "DELETE"
INSERT = "INSERT"
HOME = "HOME"
END = "END"
PGUP = "PGUP"
PGDN = "PGDN"
CTRL_C = "CTRL_C"
CTRL_D = "CTRL_D"

_ARROW = {0x41: UP, 0x42: DOWN, 0x43: RIGHT, 0x44: LEFT, 0x48: HOME, 0x46: END}
_TILDE = {1: HOME, 2: INSERT, 3: DELETE, 4: END, 5: PGUP, 6: PGDN}

_MAX_SEQ = 12  # give up on an escape sequence longer than this


class KeyDecoder:
    """Incremental byte-stream -> logical-key decoder."""

    def __init__(self, encoding: str = "utf-8") -> None:
        self.encoding = encoding.lower()
        self._buf = bytearray()

    def feed(self, data: bytes) -> list[str]:
        """Add bytes and return any complete keys decoded so far."""
        self._buf.extend(data)
        return self._parse(final=False)

    def flush(self) -> list[str]:
        """Emit a pending lone ESC / leftover after an input-timeout."""
        return self._parse(final=True)

    def buffered(self) -> bool:
        """True if bytes are held awaiting more input (e.g. a lone ESC)."""
        return len(self._buf) > 0

    # -- internals ---------------------------------------------------------

    def _parse(self, final: bool) -> list[str]:
        keys: list[str] = []
        buf = self._buf
        while buf:
            b = buf[0]
            if b == 0x1B:  # ESC
                if len(buf) == 1:
                    if final:
                        keys.append(ESC)
                        del buf[0]
                        continue
                    break  # wait for more bytes to disambiguate
                nxt = buf[1]
                if nxt in (0x5B, 0x4F):  # '[' (CSI) or 'O' (SS3)
                    key, consumed = self._parse_escape(buf, final)
                    if consumed == 0:  # incomplete, wait for more
                        break
                    if key:
                        keys.append(key)
                    del buf[:consumed]
                    continue
                # ESC followed by a normal key (Alt-x): treat ESC alone.
                keys.append(ESC)
                del buf[0]
                continue
            if b == 0x0D:  # CR
                del buf[0]
                if buf and buf[0] in (0x0A, 0x00):  # swallow trailing LF/NUL
                    del buf[0]
                keys.append(ENTER)
                continue
            if b == 0x0A:  # bare LF
                del buf[0]
                keys.append(ENTER)
                continue
            if b in (0x7F, 0x08):
                del buf[0]
                keys.append(BACKSPACE)
                continue
            if b == 0x09:
                del buf[0]
                keys.append(TAB)
                continue
            if b == 0x03:
                del buf[0]
                keys.append(CTRL_C)
                continue
            if b == 0x04:
                del buf[0]
                keys.append(CTRL_D)
                continue
            if b < 0x20:  # other control bytes: ignore
                del buf[0]
                continue
            # printable
            ch, consumed = self._decode_char(buf, final)
            if consumed == 0:  # incomplete multibyte char, wait
                break
            if ch:
                keys.append(ch)
            del buf[:consumed]
        return keys

    def _parse_escape(self, buf: bytearray, final: bool) -> tuple[str, int]:
        """Parse a CSI/SS3 sequence at the front of ``buf``.

        Returns ``(key, consumed)``. ``consumed == 0`` means the sequence is
        incomplete (need more bytes). ``key == ""`` means recognized-but-ignored
        (consume and emit nothing).
        """
        introducer = buf[1]  # '[' or 'O'
        # Find the final byte (0x40-0x7e) after the introducer.
        i = 2
        while i < len(buf):
            c = buf[i]
            if 0x40 <= c <= 0x7E:
                params = bytes(buf[2:i])
                final_byte = c
                consumed = i + 1
                return self._map_escape(introducer, params, final_byte), consumed
            if i - 1 >= _MAX_SEQ:  # runaway: give up, drop the ESC
                return "", 2
            i += 1
        # No final byte yet.
        if final or len(buf) > _MAX_SEQ:
            return "", min(len(buf), _MAX_SEQ)
        return "", 0

    @staticmethod
    def _map_escape(introducer: int, params: bytes, final_byte: int) -> str:
        if final_byte in _ARROW:
            return _ARROW[final_byte]
        if final_byte == 0x7E:  # '~' style, e.g. ESC[3~ = DELETE
            try:
                num = int(params.decode("ascii")) if params else 0
            except ValueError:
                return ""
            return _TILDE.get(num, "")
        return ""  # unrecognized

    def _decode_char(self, buf: bytearray, final: bool) -> tuple[str, int]:
        b0 = buf[0]
        if self.encoding in ("cp437", "latin-1", "latin1", "iso-8859-1", "ascii"):
            enc = "cp437" if self.encoding == "cp437" else "latin-1"
            return bytes([b0]).decode(enc, "replace"), 1
        # UTF-8 (default)
        if b0 < 0x80:
            need = 1
        elif 0xC0 <= b0 <= 0xDF:
            need = 2
        elif 0xE0 <= b0 <= 0xEF:
            need = 3
        elif 0xF0 <= b0 <= 0xF7:
            need = 4
        else:  # invalid lead byte
            return "�", 1
        if len(buf) < need:
            if final:
                return "�", 1
            return "", 0
        try:
            return bytes(buf[:need]).decode("utf-8"), need
        except UnicodeDecodeError:
            return "�", 1
