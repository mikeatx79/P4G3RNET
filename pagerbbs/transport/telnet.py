"""Telnet transport (Python standard library only).

Implements the option negotiation a BBS needs:

* server-side **ECHO** and **SUPPRESS-GO-AHEAD** so we control echo and get
  character-at-a-time input,
* **BINARY** both ways for an 8-bit-clean channel (UTF-8 / CP437),
* **NAWS** (RFC 1073) to learn the window size, and
* **TERMINAL-TYPE** (RFC 1091) to learn the client's terminal.

The negotiation responder only replies when an option's state actually changes,
which avoids the classic infinite negotiation loop. ``0xFF`` (IAC) is doubled on
output and un-doubled on input, including inside subnegotiations.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

from .base import BaseTerminal

log = logging.getLogger(__name__)

# Telnet commands
IAC = 255
DONT, DO, WONT, WILL = 254, 253, 252, 251
SB, SE = 250, 240
# Options
OPT_BINARY, OPT_ECHO, OPT_SGA, OPT_TTYPE, OPT_NAWS = 0, 1, 3, 24, 31
TTYPE_IS, TTYPE_SEND = 0, 1

SessionHandler = Callable[["TelnetTerminal"], Awaitable[None]]

# Parser states
_DATA, _IAC, _OPT, _SB, _SB_IAC = range(5)

# Max bytes buffered for a single subnegotiation before we abandon it.
_MAX_SB = 256


class TelnetTerminal(BaseTerminal):
    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        remote_ip: str,
    ) -> None:
        super().__init__(remote_ip, encoding="utf-8")
        self._reader = reader
        self._writer = writer
        # Options we have agreed to (avoid re-acking -> no negotiation loops).
        self._will: set[int] = set()
        self._do: set[int] = set()
        # Parser state
        self._state = _DATA
        self._data = bytearray()
        self._cmd = 0
        self._sb_opt = 0
        self._sb = bytearray()

    # -- output ------------------------------------------------------------

    async def _send(self, data: bytes) -> None:
        # Double any IAC byte in the data stream.
        if b"\xff" in data:
            data = data.replace(b"\xff", b"\xff\xff")
        self._writer.write(data)
        await self._writer.drain()

    async def _send_raw(self, data: bytes) -> None:
        self._writer.write(data)
        await self._writer.drain()

    async def _close(self) -> None:
        try:
            self._writer.close()
        except Exception:  # pragma: no cover - best-effort close
            pass

    # -- negotiation -------------------------------------------------------

    async def negotiate(self) -> None:
        cmds = bytearray()
        for opt in (OPT_ECHO, OPT_SGA, OPT_BINARY):
            cmds += bytes([IAC, WILL, opt])
            self._will.add(opt)
        for opt in (OPT_BINARY, OPT_NAWS, OPT_TTYPE):
            cmds += bytes([IAC, DO, opt])
            self._do.add(opt)
        await self._send_raw(bytes(cmds))

    def _respond(self, verb: int, opt: int) -> None:
        # Negotiation replies are written synchronously (StreamWriter.write
        # buffers; the drain happens with the next output). This keeps replies
        # correctly ordered relative to data and avoids scheduling churn.
        self._writer.write(bytes([IAC, verb, opt]))

    def _handle_negotiation(self, cmd: int, opt: int) -> None:
        if cmd == DO:
            if opt in (OPT_ECHO, OPT_SGA, OPT_BINARY):
                if opt not in self._will:
                    self._will.add(opt)
                    self._respond(WILL, opt)
            else:
                self._respond(WONT, opt)
        elif cmd == DONT:
            if opt in self._will:
                self._will.discard(opt)
                self._respond(WONT, opt)
        elif cmd == WILL:
            if opt in (OPT_NAWS, OPT_TTYPE, OPT_BINARY):
                if opt not in self._do:
                    self._do.add(opt)
                    self._respond(DO, opt)
                if opt == OPT_TTYPE:
                    # Ask the client to send its terminal type.
                    self._writer.write(
                        bytes([IAC, SB, OPT_TTYPE, TTYPE_SEND, IAC, SE])
                    )
            else:
                self._respond(DONT, opt)
        elif cmd == WONT:
            if opt in self._do:
                self._do.discard(opt)
                self._respond(DONT, opt)

    def _handle_subnegotiation(self, opt: int, payload: bytes) -> None:
        if opt == OPT_NAWS and len(payload) >= 4:
            width = (payload[0] << 8) | payload[1]
            height = (payload[2] << 8) | payload[3]
            self.set_size(width, height)
        elif opt == OPT_TTYPE and payload and payload[0] == TTYPE_IS:
            raw = payload[1:].decode("ascii", "replace")
            # term_type is attacker-controlled and gets logged: keep only safe
            # printable chars (no CR/LF/ESC log injection) and cap the length.
            self.term_type = "".join(
                c for c in raw if 0x20 < ord(c) < 0x7F
            )[:32] or "unknown"

    # -- input loop --------------------------------------------------------

    async def reader_loop(self) -> None:
        try:
            while True:
                chunk = await self._reader.read(4096)
                if not chunk:
                    break
                self._process(chunk)
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            self.feed_eof()

    def _process(self, chunk: bytes) -> None:
        for b in chunk:
            st = self._state
            if st == _DATA:
                if b == IAC:
                    self._flush_data()
                    self._state = _IAC
                else:
                    self._data.append(b)
            elif st == _IAC:
                if b == IAC:  # escaped 0xFF in data
                    self._data.append(0xFF)
                    self._state = _DATA
                elif b in (DO, DONT, WILL, WONT):
                    self._cmd = b
                    self._state = _OPT
                elif b == SB:
                    self._state = _SB
                    self._sb_opt = -1
                    self._sb.clear()
                else:  # GA, NOP, other 2-byte commands -> ignore
                    self._state = _DATA
            elif st == _OPT:
                self._handle_negotiation(self._cmd, b)
                self._state = _DATA
            elif st == _SB:
                if b == IAC:
                    self._state = _SB_IAC
                elif self._sb_opt == -1:
                    self._sb_opt = b
                elif len(self._sb) < _MAX_SB:
                    self._sb.append(b)
                else:
                    # Oversized subnegotiation (never terminated) -> abandon it,
                    # so a client can't grow this buffer without bound (DoS).
                    self._sb.clear()
                    self._sb_opt = -1
                    self._state = _DATA
            elif st == _SB_IAC:
                if b == IAC:  # escaped 0xFF inside subnegotiation
                    self._sb.append(0xFF)
                    self._state = _SB
                elif b == SE:  # end of subnegotiation
                    self._handle_subnegotiation(self._sb_opt, bytes(self._sb))
                    self._sb.clear()
                    self._state = _DATA
                else:  # unexpected; treat as end
                    self._state = _DATA
        self._flush_data()

    def _flush_data(self) -> None:
        if self._data:
            self.feed_bytes(bytes(self._data))
            self._data.clear()


async def start_telnet_server(
    host: str,
    port: int,
    handler: SessionHandler,
) -> asyncio.AbstractServer:
    """Start the telnet listener. ``handler`` is awaited once per connection
    with a negotiated :class:`TelnetTerminal`.
    """

    async def on_connect(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        peer = writer.get_extra_info("peername")
        ip = peer[0] if peer else "?"
        term = TelnetTerminal(reader, writer, ip)
        reader_task = asyncio.ensure_future(term.reader_loop())
        try:
            await term.negotiate()
            # Give the client a beat to answer NAWS/TTYPE before first paint.
            await asyncio.sleep(0.15)
            await handler(term)
        except Exception:  # pragma: no cover - per-connection isolation
            log.exception("telnet session error from %s", ip)
        finally:
            await term.close()
            reader_task.cancel()

    # limit= bounds the per-connection read buffer (input-flood protection);
    # reuse_port lets one process-per-core share the port for scale.
    try:
        server = await asyncio.start_server(
            on_connect, host, port, limit=8192, reuse_port=True
        )
    except (OSError, ValueError):
        # reuse_port unsupported on some platforms; retry without it.
        server = await asyncio.start_server(on_connect, host, port, limit=8192)
    log.info("telnet listening on %s:%d", host, port)
    return server
