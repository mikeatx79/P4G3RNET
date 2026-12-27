"""Password hashing and handle validation.

Passwords are hashed with :func:`hashlib.scrypt` (memory-hard, in the stdlib).
Hashing is CPU-heavy, so it runs in a worker thread to avoid blocking the event
loop. Stored as hex ``hash`` + hex ``salt`` in the ``users`` table.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import os
import re

# scrypt cost parameters. n must be a power of two. These are a reasonable
# interactive-login tradeoff (~tens of ms) that still resists offline cracking.
_N = 2 ** 14
_R = 8
_P = 1
_DKLEN = 32
_SALT_BYTES = 16

_HANDLE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{1,15}$")
_RESERVED = {"sysop", "root", "admin", "all", "new", "guest", "system", "server"}


def validate_handle(handle: str) -> str | None:
    """Return an error message if the handle is invalid, else ``None``."""
    handle = handle.strip()
    if not _HANDLE_RE.match(handle):
        return "Handles are 2-16 chars: letters, digits, space, _ . -"
    if handle.strip().lower() in _RESERVED:
        return "That handle is reserved."
    return None


def _hash_sync(password: str, salt: bytes) -> str:
    dk = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=_DKLEN,
        maxmem=64 * 1024 * 1024,
    )
    return dk.hex()


async def hash_password(password: str) -> tuple[str, str]:
    """Return ``(hash_hex, salt_hex)`` for a new password."""
    salt = os.urandom(_SALT_BYTES)
    digest = await asyncio.to_thread(_hash_sync, password, salt)
    return digest, salt.hex()


async def verify_password(password: str, hash_hex: str, salt_hex: str) -> bool:
    if not hash_hex or not salt_hex:
        return False
    salt = bytes.fromhex(salt_hex)
    digest = await asyncio.to_thread(_hash_sync, password, salt)
    # constant-time comparison
    return hmac.compare_digest(digest, hash_hex)
