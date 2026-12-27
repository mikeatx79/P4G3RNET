"""Door registry: holds the installed games and runs their setup/maintenance."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .base import Door

if TYPE_CHECKING:
    from ..server import App


class DoorRegistry:
    def __init__(self) -> None:
        self._doors: list[Door] = []

    def register(self, door: Door) -> None:
        self._doors.append(door)

    def list(self) -> list[Door]:
        return list(self._doors)

    async def setup_all(self, app: "App") -> None:
        for d in self._doors:
            await d.setup(app)

    async def daily_maintenance(self, app: "App", day: str) -> None:
        for d in self._doors:
            await d.daily_maintenance(app, day)


def build_default_registry() -> DoorRegistry:
    reg = DoorRegistry()
    from .lorp.game import LorpDoor

    reg.register(LorpDoor())
    # Smaller games (also prove the plugin API).
    try:
        from .coinflip import CoinflipDoor
        from .hangman import HangmanDoor

        reg.register(HangmanDoor())
        reg.register(CoinflipDoor())
    except Exception:  # pragma: no cover - optional
        pass
    return reg
