"""The Door interface.

A door game is a self-contained module the BBS hands a live :class:`Session` to.
Games get the full session I/O API (``out``, ``prompt``, ``hotkey``, ``cls`` …)
and the shared services on ``session.app`` (db, presence, config, news).

To add a game: subclass :class:`Door`, implement :meth:`run` (and optionally
:meth:`setup` to create tables / seed data), and register it in
``registry.build_default_registry``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..server import App
    from ..session import Session


class Door:
    #: single-letter/number is assigned by menu position; these are metadata
    key: str = ""
    title: str = "Untitled Door"
    description: str = ""

    async def setup(self, app: "App") -> None:
        """Called once at startup — create schema, seed content, etc."""

    async def run(self, session: "Session") -> None:  # pragma: no cover - abstract
        raise NotImplementedError

    async def daily_maintenance(self, app: "App", day: str) -> None:
        """Called by the scheduler at the daily reset (optional)."""
