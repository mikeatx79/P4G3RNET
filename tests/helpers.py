"""Test helpers: an in-process fake terminal and app factory.

FakeTerminal drives a real :class:`Session` with a scripted list of keypresses
and captures all output, so the entire BBS + game can be tested at the logic
level without any sockets.
"""

from __future__ import annotations

from pathlib import Path

from pagerbbs import config
from pagerbbs.server import App
from pagerbbs.transport.base import BaseTerminal


class FakeTerminal(BaseTerminal):
    def __init__(self, script: list[str], encoding: str = "utf-8") -> None:
        super().__init__("127.0.0.1", encoding)
        self.set_size(80, 24)
        self.output = bytearray()
        self._script = list(script)
        self.pubkey_line = ""
        self.username_hint = ""

    async def _send(self, data: bytes) -> None:
        self.output.extend(data)

    async def _close(self) -> None:
        pass

    async def read_key(self, timeout: float | None = None) -> str | None:
        if self._script:
            return self._script.pop(0)
        return None  # exhausted -> session unwinds like a disconnect

    def text(self) -> str:
        return self.output.decode("utf-8", "replace")


def make_app(tmp_path: Path) -> App:
    cfg = config.Config(
        base_dir=tmp_path,
        bbs=config.BBSConfig(name="Test BBS", data_dir="data"),
        telnet=config.TelnetConfig(enabled=False),
        ssh=config.SSHConfig(enabled=False),
    )
    return App(cfg)
