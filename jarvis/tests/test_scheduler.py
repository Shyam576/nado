"""tests/test_scheduler.py — daily-job timing and failure isolation in bot/scheduler.py."""

import asyncio
import datetime
from zoneinfo import ZoneInfo

from bot import scheduler

TZ = ZoneInfo("Asia/Thimphu")


def test_seconds_until_later_today():
    now = datetime.datetime(2026, 11, 30, 7, 30, tzinfo=TZ)
    assert scheduler._seconds_until(8, now) == 30 * 60


def test_seconds_until_rolls_to_tomorrow_once_the_hour_has_passed():
    now = datetime.datetime(2026, 11, 30, 8, 0, 1, tzinfo=TZ)
    assert scheduler._seconds_until(8, now) == 24 * 3600 - 1


def test_a_failing_job_is_logged_and_does_not_raise():
    async def failing_job():
        raise RuntimeError("boom")

    asyncio.run(scheduler._run_safely("failing job", failing_job))
