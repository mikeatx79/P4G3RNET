"""Configuration loading for Pager BBS.

Layered configuration, lowest to highest precedence:

1. Built-in defaults (this file).
2. A TOML file (``config.toml`` by default; see ``config.example.toml``).
3. Environment variables ``PAGERBBS_<SECTION>_<KEY>`` (e.g.
   ``PAGERBBS_TELNET_PORT=2323``).

The result is a frozen :class:`Config` of typed, nested dataclasses so the rest
of the code gets attribute access and editor completion instead of dict digging.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class BBSConfig:
    name: str = "Pager BBS"
    sysop: str = "sysop"
    tagline: str = "Door games for your pocket."
    data_dir: str = "data"
    max_sessions: int = 500
    idle_timeout: int = 900  # seconds
    # Public host/IP others use to reach this board. If set, the board lists
    # itself in the BBS network directory so travelers can find it.
    public_host: str = ""
    # Handle that becomes sysop on registration. Set this to YOUR handle before
    # opening a public board, so "first caller" can't seize sysop. If empty,
    # the first registered user becomes sysop (fine for local/dev).
    sysop_handle: str = ""


@dataclass(frozen=True)
class TelnetConfig:
    enabled: bool = True
    host: str = "0.0.0.0"
    port: int = 2323


@dataclass(frozen=True)
class SSHConfig:
    enabled: bool = True
    host: str = "0.0.0.0"
    port: int = 2222
    host_key: str = "ssh_host_key"
    # NOTE: SSH is public-key ONLY, and only accepts keys already registered to
    # an account (so the server verifies possession, preventing impersonation
    # by merely *offering* someone's public key). Passwords are entered over
    # telnet only. There is deliberately no SSH password/keyboard-interactive
    # path, so there are no auth-method toggles here.


@dataclass(frozen=True)
class SecurityConfig:
    open_registration: bool = True
    per_ip_conn_limit: int = 8
    auth_attempts: int = 8
    auth_window_seconds: int = 300
    auth_block_seconds: int = 900
    max_line_length: int = 512
    # Per-user content-write throttle (mail, posts, payloads, one-liners…).
    writes_per_window: int = 30
    write_window_seconds: int = 60


@dataclass(frozen=True)
class GameConfig:
    forest_fights_per_day: int = 15
    player_kills_per_day: int = 3
    npc_standins: bool = True


@dataclass(frozen=True)
class MaintenanceConfig:
    daily_reset: str = "00:00"
    timezone: str = "America/Chicago"


@dataclass(frozen=True)
class LogConfig:
    level: str = "INFO"
    file: str = ""


@dataclass(frozen=True)
class Config:
    bbs: BBSConfig = field(default_factory=BBSConfig)
    telnet: TelnetConfig = field(default_factory=TelnetConfig)
    ssh: SSHConfig = field(default_factory=SSHConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    game: GameConfig = field(default_factory=GameConfig)
    maintenance: MaintenanceConfig = field(default_factory=MaintenanceConfig)
    log: LogConfig = field(default_factory=LogConfig)

    # Absolute path to the directory the config file lived in (or CWD), so
    # relative paths in the config resolve predictably regardless of CWD.
    base_dir: Path = field(default_factory=Path.cwd)

    @property
    def db_path(self) -> Path:
        return (self.base_dir / self.bbs.data_dir / "pagerbbs.db").resolve()

    @property
    def ssh_host_key_path(self) -> Path:
        return (self.base_dir / self.ssh.host_key).resolve()


# Map section name -> dataclass type, for generic construction.
_SECTION_TYPES = {
    "bbs": BBSConfig,
    "telnet": TelnetConfig,
    "ssh": SSHConfig,
    "security": SecurityConfig,
    "game": GameConfig,
    "maintenance": MaintenanceConfig,
    "log": LogConfig,
}


def _coerce(value: str, target_type: type) -> Any:
    """Coerce an environment-variable string to the field's declared type."""
    if target_type is bool:
        return value.strip().lower() in ("1", "true", "yes", "on")
    if target_type is int:
        return int(value)
    if target_type is float:
        return float(value)
    return value


def _build_section(section_type: type, data: dict[str, Any]) -> Any:
    """Construct a section dataclass, ignoring unknown keys in ``data``."""
    known = {f.name: f for f in fields(section_type)}
    kwargs: dict[str, Any] = {}
    for key, val in data.items():
        if key in known:
            kwargs[key] = val
    return section_type(**kwargs)


def _apply_env_overrides(merged: dict[str, dict[str, Any]]) -> None:
    """Overlay PAGERBBS_<SECTION>_<KEY> env vars onto the merged dict in place."""
    for section, section_type in _SECTION_TYPES.items():
        type_by_field = {f.name: f.type for f in fields(section_type)}
        for fname in type_by_field:
            env_key = f"PAGERBBS_{section.upper()}_{fname.upper()}"
            if env_key in os.environ:
                # Field types are strings under `from __future__ import
                # annotations`; resolve the common ones by name.
                declared = type_by_field[fname]
                pytype = {"bool": bool, "int": int, "float": float}.get(
                    declared if isinstance(declared, str) else declared.__name__,
                    str,
                )
                merged.setdefault(section, {})[fname] = _coerce(
                    os.environ[env_key], pytype
                )


def load(path: str | os.PathLike[str] | None = None) -> Config:
    """Load configuration.

    :param path: explicit path to a TOML file. If ``None``, looks for
        ``config.toml`` in the current directory; if that is missing, all
        defaults are used (handy for tests and quick starts).
    """
    merged: dict[str, dict[str, Any]] = {}
    base_dir = Path.cwd()

    config_path: Path | None = None
    if path is not None:
        config_path = Path(path)
    elif Path("config.toml").exists():
        config_path = Path("config.toml")

    if config_path is not None and config_path.exists():
        with open(config_path, "rb") as fh:
            file_data = tomllib.load(fh)
        for section, values in file_data.items():
            if section in _SECTION_TYPES and isinstance(values, dict):
                merged.setdefault(section, {}).update(values)
        base_dir = config_path.resolve().parent

    _apply_env_overrides(merged)

    sections = {
        name: _build_section(stype, merged.get(name, {}))
        for name, stype in _SECTION_TYPES.items()
    }
    return Config(base_dir=base_dir, **sections)


def _assert_dataclasses() -> None:
    # Cheap sanity net used by tests.
    for stype in _SECTION_TYPES.values():
        assert is_dataclass(stype)
    assert is_dataclass(Config)
