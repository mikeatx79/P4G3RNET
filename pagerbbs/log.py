"""Logging setup for Pager BBS.

A single helper configures the root logger to stderr (or a file). Module code
just does ``log = logging.getLogger(__name__)``.
"""

from __future__ import annotations

import logging
import sys


def setup(level: str = "INFO", file: str = "") -> None:
    """Configure root logging once.

    :param level: e.g. ``"DEBUG"``, ``"INFO"``, ``"WARNING"``.
    :param file: path to a log file; empty string logs to stderr.
    """
    handler: logging.Handler
    if file:
        handler = logging.FileHandler(file, encoding="utf-8")
    else:
        handler = logging.StreamHandler(sys.stderr)

    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)-7s %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
