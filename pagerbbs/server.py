"""The Pager BBS application: wires config, database, presence, door games, and
the telnet/SSH transports together, with per-IP connection gating and graceful
shutdown.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import time
from collections import defaultdict
from importlib import resources

from . import accounts
from . import boards
from . import directory
from . import log as logmod
from . import news
from . import payloads
from . import scheduler
from .config import Config
from .db import Database
from .doors.registry import DoorRegistry, build_default_registry
from .presence import Presence
from .session import Session
from .transport import telnet
from .transport import ssh as sshmod

log = logging.getLogger(__name__)


class Gate:
    """Per-IP concurrent-connection cap plus a global session cap."""

    def __init__(self, per_ip: int, max_total: int) -> None:
        self.per_ip = per_ip
        self.max_total = max_total
        self._ip: dict[str, int] = defaultdict(int)
        self._total = 0

    def acquire(self, ip: str) -> bool:
        if self._total >= self.max_total:
            return False
        if self._ip[ip] >= self.per_ip:
            return False
        self._ip[ip] += 1
        self._total += 1
        return True

    def release(self, ip: str) -> None:
        self._total = max(0, self._total - 1)
        if ip in self._ip:
            self._ip[ip] -= 1
            if self._ip[ip] <= 0:
                del self._ip[ip]


class AuthLimiter:
    """Sliding-window failed-login limiter per IP, with a temporary block.

    Enforces config [security] auth_attempts / auth_window_seconds /
    auth_block_seconds across reconnects (a single connection only allows a few
    tries, but an attacker can reconnect — this bounds that).
    """

    def __init__(self, attempts: int, window: int, block: int) -> None:
        self.attempts = attempts
        self.window = window
        self.block = block
        self._fails: dict[str, list[float]] = defaultdict(list)
        self._blocked: dict[str, float] = {}

    def blocked(self, ip: str) -> bool:
        until = self._blocked.get(ip)
        if until is None:
            return False
        if time.monotonic() < until:
            return True
        del self._blocked[ip]
        return False

    def record_failure(self, ip: str) -> None:
        now = time.monotonic()
        xs = [t for t in self._fails.get(ip, []) if now - t < self.window]
        xs.append(now)
        self._fails[ip] = xs
        if len(xs) >= self.attempts:
            self._blocked[ip] = now + self.block
            self._fails.pop(ip, None)

    def reset(self, ip: str) -> None:
        self._fails.pop(ip, None)
        self._blocked.pop(ip, None)


class RateLimiter:
    """Generic sliding-window action limiter keyed by an arbitrary string
    (e.g. per user), for throttling content writes (anti-spam / disk-fill).
    """

    def __init__(self, max_actions: int, window: int) -> None:
        self.max_actions = max_actions
        self.window = window
        self._events: dict[str, list[float]] = defaultdict(list)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        xs = [t for t in self._events.get(key, []) if now - t < self.window]
        if len(xs) >= self.max_actions:
            self._events[key] = xs
            return False
        xs.append(now)
        self._events[key] = xs
        return True


class App:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.db = Database(config.db_path)
        self.presence = Presence()
        self.doors: DoorRegistry = build_default_registry()
        self.gate = Gate(config.security.per_ip_conn_limit, config.bbs.max_sessions)
        self.auth_limiter = AuthLimiter(
            config.security.auth_attempts,
            config.security.auth_window_seconds,
            config.security.auth_block_seconds,
        )
        # Throttle content writes (mail/posts/payloads/etc.) per user.
        self.write_limiter = RateLimiter(
            config.security.writes_per_window,
            config.security.write_window_seconds,
        )
        self._servers: list = []
        self._scheduler_task: asyncio.Task | None = None

    async def key_registered(self, line: str) -> bool:
        """True if this OpenSSH public-key line is bound to an account."""
        return await accounts.find_user_by_pubkey(self.db, line) is not None

    async def setup(self) -> None:
        await self.db.connect()
        # core schema ships inside the package
        schema = resources.files("pagerbbs").joinpath("schema.sql").read_text(
            encoding="utf-8"
        )
        await self.db.apply_schema(schema)
        await boards.seed_areas(self.db)
        await news.seed_bulletins(self.db, self.config.bbs.name)
        await payloads.seed_sample(self.db)
        if self.config.bbs.public_host:
            await directory.seed_self(
                self.db, self.config.bbs.name, self.config.bbs.public_host,
                self.config.telnet.port, self.config.ssh.port,
                self.config.bbs.tagline,
            )
        await self.doors.setup_all(self)
        await scheduler.startup_catch_up(self)

    async def _handle(self, term) -> None:
        ip = term.remote_ip
        if not self.gate.acquire(ip):
            try:
                await term.write(
                    "\r\nToo many connections from your address. Try later.\r\n"
                )
            except Exception:
                pass
            return
        try:
            await Session(self, term).run()
        finally:
            self.gate.release(ip)

    async def serve(self) -> None:
        cfg = self.config
        if cfg.telnet.enabled:
            self._servers.append(
                await telnet.start_telnet_server(
                    cfg.telnet.host, cfg.telnet.port, self._handle
                )
            )
        if cfg.ssh.enabled:
            if sshmod.ssh_available():
                self._servers.append(
                    await sshmod.start_ssh_server(
                        cfg.ssh.host, cfg.ssh.port,
                        str(cfg.ssh_host_key_path), self._handle,
                        self.key_registered, cfg.security.per_ip_conn_limit,
                        allow_registration=(cfg.ssh.allow_key_registration and cfg.security.open_registration),
                    )
                )
            else:
                log.warning(
                    "SSH enabled in config but 'asyncssh' is not installed; "
                    "running telnet only. Install with: pip install asyncssh"
                )
        if not self._servers:
            raise RuntimeError("No transports enabled/available; nothing to serve.")

        self._scheduler_task = asyncio.ensure_future(scheduler.run_scheduler(self))

        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop.set)
            except NotImplementedError:  # pragma: no cover - Windows
                pass
        log.info("Pager BBS is up. Ctrl-C to stop.")
        await stop.wait()
        await self.shutdown()

    async def shutdown(self) -> None:
        log.info("shutting down...")
        if self._scheduler_task:
            self._scheduler_task.cancel()
        for srv in self._servers:
            try:
                srv.close()
                await srv.wait_closed()
            except Exception:  # pragma: no cover
                pass
        await self.db.close()


async def run(config: Config) -> None:
    logmod.setup(config.log.level, config.log.file)
    app = App(config)
    await app.setup()
    await app.serve()
