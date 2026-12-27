"""Who's-online tracking and light user-to-user interaction (paging).

In-memory and therefore per-process. For multi-process / multi-host scale this
is the piece that moves to Redis pub/sub or Postgres LISTEN/NOTIFY (see
``docs/deployment.md``); the rest of the app stays unchanged because everyone
talks to this one object.
"""

from __future__ import annotations

import asyncio
import itertools
from dataclasses import dataclass, field
from datetime import datetime, timezone

_ids = itertools.count(1)

# Bound per-user message queues so a flood can't grow memory against a user who
# isn't draining them (e.g. parked inside a long game).
_INBOX_MAX = 200


def _put_drop(q: "asyncio.Queue", item) -> None:
    """Enqueue, dropping the oldest item if the queue is full."""
    try:
        q.put_nowait(item)
    except asyncio.QueueFull:
        try:
            q.get_nowait()
        except asyncio.QueueEmpty:
            pass
        try:
            q.put_nowait(item)
        except asyncio.QueueFull:
            pass


@dataclass
class Online:
    session_id: int
    user_id: int
    handle: str
    location: str = "Logging in"
    connected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    inbox: asyncio.Queue = field(
        default_factory=lambda: asyncio.Queue(maxsize=_INBOX_MAX))      # pages
    chat_inbox: asyncio.Queue = field(
        default_factory=lambda: asyncio.Queue(maxsize=_INBOX_MAX))  # chat room
    in_chat: bool = False


class Presence:
    def __init__(self) -> None:
        self._online: dict[int, Online] = {}

    def add(self, user_id: int, handle: str) -> Online:
        entry = Online(session_id=next(_ids), user_id=user_id, handle=handle)
        self._online[entry.session_id] = entry
        return entry

    def remove(self, entry: Online) -> None:
        self._online.pop(entry.session_id, None)

    def set_location(self, entry: Online, location: str) -> None:
        entry.location = location

    def who(self) -> list[Online]:
        return sorted(self._online.values(), key=lambda e: e.handle.lower())

    def count(self) -> int:
        return len(self._online)

    def find(self, handle: str) -> list[Online]:
        h = handle.strip().lower()
        return [e for e in self._online.values() if e.handle.lower() == h]

    def find_uid(self, user_id: int) -> list[Online]:
        return [e for e in self._online.values() if e.user_id == user_id]

    async def page(self, sender: str, target_handle: str, text: str) -> bool:
        """Deliver a one-line page to all sessions of ``target_handle``.

        Returns ``True`` if at least one session received it.
        """
        targets = self.find(target_handle)
        if not targets:
            return False
        stamp = datetime.now(timezone.utc).strftime("%H:%M")
        from .terminal import strip_pipes
        msg = f"|14[page {stamp}] |15{sender}|07: {strip_pipes(text)}"
        for t in targets:
            _put_drop(t.inbox, msg)
        return True

    def broadcast(self, text: str, exclude_session: int | None = None) -> None:
        for e in self._online.values():
            if e.session_id != exclude_session:
                _put_drop(e.inbox, text)

    # -- chat room (teleconference) ---------------------------------------

    def join_chat(self, entry: Online) -> None:
        entry.in_chat = True
        self._chat_notice(f"|10* {entry.handle} joined the chat.|07",
                          exclude=entry.session_id)

    def leave_chat(self, entry: Online) -> None:
        entry.in_chat = False
        self._chat_notice(f"|08* {entry.handle} left the chat.|07",
                          exclude=entry.session_id)

    def chat_members(self) -> list[Online]:
        return [e for e in self._online.values() if e.in_chat]

    def say_chat(self, entry: Online, text: str) -> None:
        from .terminal import strip_pipes
        line = f"|11<{entry.handle}>|07 {strip_pipes(text)}"
        for e in self.chat_members():
            _put_drop(e.chat_inbox, line)

    def _chat_notice(self, line: str, exclude: int | None = None) -> None:
        for e in self.chat_members():
            if e.session_id != exclude:
                _put_drop(e.chat_inbox, line)
