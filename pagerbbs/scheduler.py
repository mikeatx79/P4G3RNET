"""Nightly maintenance scheduler.

Per-player daily turn resets happen lazily inside each game (robust to downtime).
This scheduler handles the *world* tick: NPC simulation and news publishing, run
once per local day at the configured time. On startup it catches up if a daily
tick was missed while the server was down.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo

from . import news

log = logging.getLogger(__name__)

_LAST_RESET_KEY = "scheduler.last_reset_day"


def _tz(app) -> tzinfo:
    try:
        return ZoneInfo(app.config.maintenance.timezone)
    except Exception:
        log.warning("Timezone %s unavailable; using UTC (install tzdata for local time)", app.config.maintenance.timezone)
        return timezone.utc


def seconds_until_next(hhmm: str, tz: tzinfo) -> float:
    try:
        hh, mm = (int(x) for x in hhmm.split(":"))
    except Exception:
        hh, mm = 0, 0
    now = datetime.now(tz)
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return max(1.0, (target - now).total_seconds())


async def _run_maintenance(app, day: str) -> None:
    # Idempotent per day: if this day was already ticked (e.g. startup catch-up
    # already ran, or a non-midnight reset would otherwise double-fire), skip.
    if await app.db.meta_get(_LAST_RESET_KEY) == day:
        return
    log.info("running daily maintenance for %s", day)
    await app.doors.daily_maintenance(app, day)
    await news.purge_old(app.db, keep_days=30)
    await app.db.meta_set(_LAST_RESET_KEY, day)


async def startup_catch_up(app) -> None:
    tz = _tz(app)
    today = datetime.now(tz).strftime("%Y-%m-%d")
    last = await app.db.meta_get(_LAST_RESET_KEY)
    if last != today:
        # Missed at least one daily tick (or first run) — run it now so NPCs
        # advance and news is published even after downtime.
        await _run_maintenance(app, today)


async def run_scheduler(app) -> None:
    tz = _tz(app)
    while True:
        delay = seconds_until_next(app.config.maintenance.daily_reset, tz)
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:  # pragma: no cover
            break
        day = datetime.now(tz).strftime("%Y-%m-%d")
        try:
            await _run_maintenance(app, day)
        except Exception:  # pragma: no cover - never let the loop die
            log.exception("daily maintenance failed")
