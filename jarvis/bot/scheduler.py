"""
bot/scheduler.py — Background jobs that push proactive messages to the owner.

Transport-neutral: each job computes its message and delivers it via
notifier.broadcast(), so it works for whichever chat transport is running.
Runs inside the bot's asyncio loop (see main.py's _run_bot_transports()).

Jobs:
  - hourly gold/TER price snapshot (feeds the 24h change on the dashboard)
  - gold and TER price-target alerts, plus re-arming TER level-crossing alerts
  - hourly budget-pacing check (alerts once per threshold per budget cycle)
  - 9 PM "no expenses logged today" nudge
  - 8 AM life-clock notification
"""

import asyncio
import datetime
import logging
from typing import Callable, Optional
from zoneinfo import ZoneInfo

from bot import notifier
from config import OWNER_ID, TIMEZONE
from modules import finance, life_clock, nudges

logger = logging.getLogger(__name__)

PRICE_SNAPSHOT_POLL_SECONDS = 3600  # hourly — gives the dashboard a 24h-change baseline
PRICE_TARGET_POLL_SECONDS = 300
BUDGET_PACING_POLL_SECONDS = 3600  # hourly — threshold state in nudges.py prevents repeats
EVENING_NUDGE_HOUR = 21  # 9 PM — late enough that "no expenses today" is meaningful
LIFE_CLOCK_HOUR = 8  # early morning


async def _record_price_snapshots() -> None:
    await asyncio.to_thread(finance.record_price_snapshots)


async def _check_gold_target() -> None:
    alert = await asyncio.to_thread(finance.check_price_target)
    if alert:
        await notifier.broadcast(alert)


async def _check_ter_targets() -> None:
    for alert in await asyncio.to_thread(finance.check_ter_targets):
        await notifier.broadcast(alert)
    for alert in await asyncio.to_thread(finance.check_ter_level_crossings):
        await notifier.broadcast(alert)


async def _check_budget_pacing() -> None:
    alert = await asyncio.to_thread(nudges.budget_pacing_alert, OWNER_ID)
    if alert:
        await notifier.broadcast(alert)


async def _send_evening_expense_nudge() -> None:
    nudge = await asyncio.to_thread(nudges.evening_expense_nudge, OWNER_ID)
    if nudge:
        await notifier.broadcast(nudge)


async def _send_life_clock_notification() -> None:
    await notifier.broadcast(life_clock.describe_countdown())


async def _run_safely(name: str, job: Callable[[], "asyncio.Future"]) -> None:
    """Run one job; a failure is logged and never stops the schedule."""
    try:
        await job()
    except Exception:  # noqa: BLE001
        logger.exception("Scheduled job '%s' failed", name)


async def _run_every(
    seconds: int, name: str, job: Callable[[], "asyncio.Future"], first_delay: Optional[int] = None
) -> None:
    await asyncio.sleep(seconds if first_delay is None else first_delay)
    while True:
        await _run_safely(name, job)
        await asyncio.sleep(seconds)


def _seconds_until(hour: int, now: datetime.datetime) -> float:
    """Seconds from `now` until the next occurrence of `hour`:00 in now's timezone."""
    target = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if target <= now:
        target += datetime.timedelta(days=1)
    return (target - now).total_seconds()


async def _run_daily(hour: int, name: str, job: Callable[[], "asyncio.Future"]) -> None:
    tz = ZoneInfo(TIMEZONE)
    while True:
        await asyncio.sleep(_seconds_until(hour, datetime.datetime.now(tz)))
        await _run_safely(name, job)
        await asyncio.sleep(1)  # step past the trigger second so we don't fire twice


async def run() -> None:
    """Run every scheduled job concurrently. Blocks until cancelled."""
    await asyncio.gather(
        _run_every(PRICE_SNAPSHOT_POLL_SECONDS, "price snapshots", _record_price_snapshots, first_delay=10),
        _run_every(PRICE_TARGET_POLL_SECONDS, "gold target", _check_gold_target),
        _run_every(PRICE_TARGET_POLL_SECONDS, "TER targets", _check_ter_targets),
        _run_every(BUDGET_PACING_POLL_SECONDS, "budget pacing", _check_budget_pacing),
        _run_daily(EVENING_NUDGE_HOUR, "evening expense nudge", _send_evening_expense_nudge),
        _run_daily(LIFE_CLOCK_HOUR, "life clock", _send_life_clock_notification),
    )
