"""Entry point: ``python3 -m pagerbbs``.

Usage:
    python3 -m pagerbbs [--config PATH]

Config is loaded from --config, else ./config.toml, else built-in defaults.
"""

from __future__ import annotations

import argparse
import asyncio

from . import config as configmod
from .server import run


def main() -> None:
    parser = argparse.ArgumentParser(prog="pagerbbs", description="Pager BBS server")
    parser.add_argument("--config", "-c", default=None, help="path to config.toml")
    args = parser.parse_args()

    cfg = configmod.load(args.config)
    try:
        asyncio.run(run(cfg))
    except KeyboardInterrupt:  # pragma: no cover
        pass


if __name__ == "__main__":
    main()
