"""SSH transport (optional; requires the ``asyncssh`` package).

If ``asyncssh`` is not installed, :func:`ssh_available` returns ``False`` and the
server runs telnet only.

SSH is **public-key only** and, crucially, only accepts keys already registered
to a BBS account. That lets asyncssh require and verify the client's signature
(proving possession of the private key) before we trust it — so a returning user
is auto-logged-in with no typing, and an attacker who merely *offers* someone
else's public key (a public value) cannot get in. New or keyless users connect
over telnet to register and add their key (Account -> SSH keys); after that, SSH
auto-logs them in.

Design notes (from asyncssh):
* the server is created with ``encoding=None`` so stdin/stdout are raw bytes and
  asyncssh's line editor is disabled — we get one keystroke at a time,
* a window resize surfaces as an ``asyncssh.TerminalSizeChanged`` exception
  raised by ``stdin.read()``.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

from .base import BaseTerminal

log = logging.getLogger(__name__)

try:
    import asyncssh

    _HAVE_ASYNCSSH = True
except ImportError:  # pragma: no cover - optional dependency
    asyncssh = None  # type: ignore
    _HAVE_ASYNCSSH = False

SessionHandler = Callable[["SSHTerminal"], Awaitable[None]]
KeyLookup = Callable[[str], Awaitable[bool]]  # is this openssh key line registered?

# Pre-auth per-IP connection counter (bounds SSH handshake floods before a
# session even exists — the session Gate only applies after auth).
_preauth: dict[str, int] = {}


def _preauth_acquire(ip: str, limit: int) -> bool:
    n = _preauth.get(ip, 0)
    if n >= limit:
        return False
    _preauth[ip] = n + 1
    return True


def _preauth_release(ip: str) -> None:
    if ip in _preauth:
        _preauth[ip] -= 1
        if _preauth[ip] <= 0:
            del _preauth[ip]


def ssh_available() -> bool:
    return _HAVE_ASYNCSSH


class SSHTerminal(BaseTerminal):
    def __init__(self, process) -> None:  # process: asyncssh.SSHServerProcess
        peer = process.get_extra_info("peername")
        ip = peer[0] if peer else "?"
        super().__init__(ip, encoding="utf-8")
        self._p = process
        try:
            w, h, *_ = process.get_terminal_size()
            self.set_size(w or 80, h or 24)
        except Exception:  # pragma: no cover
            pass
        self.term_type = process.get_terminal_type() or "unknown"
        # Identity hints captured at the SSH layer (best-effort).
        # The SSH username is attacker-controlled and only a prefill hint; keep
        # just safe printable chars so it can't inject escapes when echoed.
        raw_user = process.get_extra_info("username") or ""
        self.username_hint: str = "".join(
            c for c in raw_user if c.isalnum() or c in "_-. "
        )[:16]
        self.pubkey_line: str = ""
        conn = process.get_extra_info("connection")
        if conn is not None:
            self.pubkey_line = getattr(conn, "_bbs_pubkey_line", "") or ""

    async def _send(self, data: bytes) -> None:
        self._p.stdout.write(data)
        await self._p.stdout.drain()

    async def _close(self) -> None:
        try:
            if not self._p.channel.is_closing():
                self._p.exit(0)
        except Exception:  # pragma: no cover - best-effort close
            pass

    async def reader_loop(self) -> None:
        stdin = self._p.stdin
        try:
            while not stdin.at_eof():
                try:
                    data = await stdin.read(4096)
                except asyncssh.TerminalSizeChanged as exc:  # type: ignore
                    self.set_size(exc.width, exc.height)
                    continue
                if not data:
                    break
                if isinstance(data, str):  # safety if encoding wasn't None
                    data = data.encode("utf-8", "replace")
                self.feed_bytes(data)
        except (ConnectionError, Exception):  # pragma: no cover
            pass
        finally:
            self.feed_eof()


def _make_server_class(key_lookup: KeyLookup, per_ip_limit: int):
    class BBSSSHServer(asyncssh.SSHServer):  # type: ignore
        def connection_made(self, conn) -> None:
            self._conn = conn
            peer = conn.get_extra_info("peername")
            self._ip = peer[0] if peer else "?"
            self._counted = _preauth_acquire(self._ip, per_ip_limit)
            if not self._counted:
                conn.close()  # too many concurrent SSH handshakes from this IP

        def connection_lost(self, exc) -> None:
            if getattr(self, "_counted", False):
                _preauth_release(self._ip)

        def begin_auth(self, username: str) -> bool:
            return True  # require auth (public key)

        # -- public key ONLY, and only keys already registered to an account.
        # Returning True makes asyncssh demand + verify the client's signature,
        # so a merely-offered public key (a public value) can't impersonate.
        def public_key_auth_supported(self) -> bool:
            return True

        async def validate_public_key(self, username: str, key) -> bool:
            try:
                line = key.export_public_key().decode("ascii", "replace").strip()
            except Exception:  # pragma: no cover
                return False
            if await key_lookup(line):
                # Recorded only for a registered key; asyncssh will still verify
                # the signature before the session is allowed to start.
                setattr(self._conn, "_bbs_pubkey_line", line)
                return True
            return False

        # No password / keyboard-interactive: SSH is key-only. New or keyless
        # users connect over telnet to register and add a key first.

    return BBSSSHServer


async def start_ssh_server(
    host: str,
    port: int,
    host_key_path: str,
    handler: SessionHandler,
    key_lookup: KeyLookup,
    per_ip_limit: int = 8,
):
    """Start the SSH listener. Returns an ``SSHAcceptor`` (has close/wait_closed).

    Raises ``RuntimeError`` if asyncssh is not installed — callers should check
    :func:`ssh_available` first.
    """
    if not _HAVE_ASYNCSSH:
        raise RuntimeError("asyncssh is not installed; SSH transport unavailable")

    _ensure_host_key(host_key_path)

    async def process_factory(process) -> None:
        if process.get_terminal_type() is None:
            process.stdout.write(b"This service requires an interactive terminal.\r\n")
            process.exit(1)
            return
        term = SSHTerminal(process)
        reader_task = asyncio.ensure_future(term.reader_loop())
        try:
            await handler(term)
        except Exception:  # pragma: no cover - per-connection isolation
            log.exception("ssh session error from %s", term.remote_ip)
        finally:
            await term.close()
            reader_task.cancel()

    server = await asyncssh.create_server(
        _make_server_class(key_lookup, per_ip_limit),
        host,
        port,
        server_host_keys=[host_key_path],
        process_factory=process_factory,
        encoding=None,  # raw bytes both ways; disables the line editor
        login_timeout=30,
        keepalive_interval=60,
        reuse_port=True,
    )
    log.info("ssh listening on %s:%d", host, port)
    return server


def _ensure_host_key(path: str) -> None:
    import os

    if os.path.exists(path):
        return
    key = asyncssh.generate_private_key("ssh-ed25519")
    key.write_private_key(path)
    try:
        os.chmod(path, 0o600)
    except OSError:  # pragma: no cover
        pass
    log.info("generated SSH host key at %s", path)
