"""Transport-agnostic terminal I/O.

A concrete transport (telnet, SSH) subclasses :class:`BaseTerminal` and calls
:meth:`feed_bytes` with raw input and implements :meth:`_send` / :meth:`_close`.
Screen and game code only ever sees this interface: ``await read_key()`` and
``await write(text)``, plus ``width``/``height``/``encoding``.

Key decoding (arrows, the lone-ESC timeout) and output encoding (UTF-8, CP437,
or ASCII with box-glyph downgrade) live here, once, for every transport.
"""

from __future__ import annotations

import asyncio
from typing import Callable

from .. import terminal
from ..keys import KeyDecoder

# Sentinel placed on the key queue to signal end-of-input to readers.
_EOF = object()

# Time to wait after a lone ESC before deciding it was a real Escape press
# (rather than the start of an arrow-key sequence). Tunable for laggy links.
ESC_TIMEOUT = 0.06

# Cap on unread decoded keystrokes held per session (input-flood protection).
MAX_PENDING_KEYS = 4096


class BaseTerminal:
    def __init__(self, remote_ip: str, encoding: str = "utf-8") -> None:
        self.remote_ip = remote_ip
        self._encoding = encoding
        self.width = 80
        self.height = 24
        self.term_type = "unknown"
        self.on_resize: Callable[[int, int], None] | None = None

        self._decoder = KeyDecoder(encoding)
        self._keyq: asyncio.Queue = asyncio.Queue()
        self._closed = False
        self._esc_timer: asyncio.TimerHandle | None = None

    # -- charset -----------------------------------------------------------

    @property
    def encoding(self) -> str:
        return self._encoding

    @encoding.setter
    def encoding(self, value: str) -> None:
        self._encoding = value
        self._decoder.encoding = value.lower()

    # -- input (called by the concrete transport) --------------------------

    def feed_bytes(self, data: bytes) -> None:
        """Feed raw input bytes; decoded keys land on the queue.

        The queue is capped: a client that floods input faster than the UI
        consumes it has excess keystrokes dropped rather than growing memory
        without bound (DoS protection).
        """
        if not data:
            return
        for key in self._decoder.feed(data):
            if self._keyq.qsize() >= MAX_PENDING_KEYS:
                break  # drop the rest of this flood
            self._keyq.put_nowait(key)
        self._reset_esc_timer()

    def feed_eof(self) -> None:
        self._closed = True
        if self._esc_timer:
            self._esc_timer.cancel()
            self._esc_timer = None
        self._keyq.put_nowait(_EOF)

    def _reset_esc_timer(self) -> None:
        if self._esc_timer:
            self._esc_timer.cancel()
            self._esc_timer = None
        if self._decoder.buffered():
            loop = asyncio.get_running_loop()
            self._esc_timer = loop.call_later(ESC_TIMEOUT, self._flush_pending)

    def _flush_pending(self) -> None:
        self._esc_timer = None
        for key in self._decoder.flush():
            self._keyq.put_nowait(key)

    def set_size(self, width: int, height: int) -> None:
        if width > 0 and height > 0 and (width, height) != (self.width, self.height):
            self.width, self.height = width, height
            if self.on_resize:
                self.on_resize(width, height)

    # -- public API used by screens/games ---------------------------------

    async def read_key(self, timeout: float | None = None) -> str | None:
        """Return the next logical key, or ``None`` on EOF/timeout."""
        if self._closed and self._keyq.empty():
            return None
        try:
            if timeout is None:
                item = await self._keyq.get()
            else:
                item = await asyncio.wait_for(self._keyq.get(), timeout)
        except asyncio.TimeoutError:
            return None
        if item is _EOF:
            return None
        return item

    async def write(self, text: str) -> None:
        if self._closed or not text:
            return
        await self._send(self._encode(text))

    async def writeln(self, text: str = "") -> None:
        await self.write(text + "\r\n")

    def _encode(self, text: str) -> bytes:
        enc = self._encoding.lower()
        if enc == "ascii":
            return terminal.to_ascii_box(text).encode("ascii", "replace")
        if enc == "cp437":
            return text.encode("cp437", "replace")
        return text.encode("utf-8", "replace")

    async def close(self) -> None:
        if not self._closed:
            self._closed = True
        if self._esc_timer:
            self._esc_timer.cancel()
            self._esc_timer = None
        await self._close()

    @property
    def closed(self) -> bool:
        return self._closed

    # -- to be implemented by concrete transports --------------------------

    async def _send(self, data: bytes) -> None:  # pragma: no cover - abstract
        raise NotImplementedError

    async def _close(self) -> None:  # pragma: no cover - abstract
        raise NotImplementedError
