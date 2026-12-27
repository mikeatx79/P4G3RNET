"""Hangman — a classic word-guess door, hacker-themed.

Guess the word one letter at a time. Six misses and the shell dies. Self
-contained, single-keypress input — a good showcase of a non-RPG door and the
plugin API.
"""

from __future__ import annotations

import random

from .. import keys
from .base import Door

WORDS = [
    "payload", "pineapple", "wardrive", "handshake", "exploit", "firmware",
    "antenna", "packet", "rootkit", "botnet", "phishing", "keylogger",
    "beacon", "deauth", "kismet", "aircrack", "bluetooth", "telnet",
]

STAGES = 6  # allowed wrong guesses


class HangmanDoor(Door):
    key = "hangman"
    title = "Hangman"
    description = "guess the hacker word before the shell dies"

    async def run(self, s) -> None:
        while True:
            await self._play(s)
            if not await s.confirm("\r\nPlay again?", default=True):
                return

    async def _play(self, s) -> None:
        word = random.choice(WORDS)
        guessed: set[str] = set()
        misses = 0
        while True:
            shown = " ".join(c if c in guessed else "_" for c in word)
            await s.cls()
            await s.out("|11═══ HANGMAN ═══|07")
            await s.out(f"|08misses: |12{misses}/{STAGES}   "
                        f"|08used: |07{' '.join(sorted(guessed)) or '-'}")
            await s.out("")
            await s.out(f"   |15{shown}")
            await s.out("")
            if all(c in guessed for c in word):
                await s.out("|10*** You cracked it! ***|07")
                return
            if misses >= STAGES:
                await s.out(f"|12Shell died. The word was: |15{word}|07")
                return
            await s.out("|08Guess a letter (Q to quit): |07", newline=False)
            k = await s.choose([(ch, "Guess " + ch) for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"] + [("ESC", "Quit")])
            if k in (keys.ESC, None) or (k == "Q" and not s.pager_mode):
                return
            if len(k) != 1 or not k.isalpha():
                continue
            ch = k.lower()
            if ch in guessed:
                continue
            guessed.add(ch)
            if ch not in word:
                misses += 1
