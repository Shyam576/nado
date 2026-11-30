"""
modules/nudges.py — State-based proactive nudges.

These fire because something in the user's data warrants a message: budget
crossing a threshold, or a day with no expenses logged. Each function returns
the message to send (or None), and the jobs in bot/scheduler.py deliver it via
notifier.broadcast().

De-duplication state lives in memory.py preferences so a nudge fires once per
trigger, not on every poll.
"""

import datetime
import logging

import memory
from modules import expenses
from store.db import get_connection

logger = logging.getLogger(__name__)

# Budget thresholds (fraction of monthly budget) that each fire one alert per month
BUDGET_ALERT_THRESHOLDS = (0.8, 1.0)


def budget_pacing_alert(chat_id: str) -> str | None:
    """Return an alert when month-to-date spend crosses a budget threshold.

    Fires once per threshold per budget cycle (state in memory preferences),
    so it can be polled frequently without spamming.

    Args:
        chat_id: The owner whose expenses are totalled.

    Returns:
        The alert message, or None if no new threshold was crossed.
    """
    budget = memory.get_preference("monthly_budget")
    if not budget:
        return None
    budget = float(budget)

    today = datetime.date.today()
    cycle_start, next_cycle_start = expenses.budget_cycle(today)
    month_start = cycle_start.isoformat()
    with get_connection() as conn:
        total = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM expenses "
            "WHERE chat_id = ? AND date(created_at) >= ? AND amount IS NOT NULL",
            (chat_id, month_start),
        ).fetchone()[0]

    state_key = f"budget_alerts_fired_{month_start}"
    fired: list = memory.get_preference(state_key, [])

    for threshold in BUDGET_ALERT_THRESHOLDS:
        if total >= budget * threshold and threshold not in fired:
            fired.append(threshold)
            memory.set_preference(state_key, fired)
            pct = int(threshold * 100)
            if threshold >= 1.0:
                days_left = (next_cycle_start - today).days - 1
                return (
                    f"Budget alert: you've hit your monthly budget — "
                    f"{total:,.2f} of {budget:,.2f} BTN spent with "
                    f"{days_left} days left in this budget cycle."
                )
            return (
                f"Heads up: you're at {pct}% of your monthly budget "
                f"({total:,.2f} of {budget:,.2f} BTN) and it's only day "
                f"{(today - cycle_start).days + 1} of your budget cycle."
            )
    return None


def evening_expense_nudge(chat_id: str) -> str | None:
    """Return a gentle nudge if no expense has been logged today.

    Intended to run once per evening via a daily job.

    Args:
        chat_id: The owner whose expenses are checked.

    Returns:
        The nudge message, or None if something was already logged today.
    """
    today = datetime.date.today().isoformat()
    with get_connection() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM expenses WHERE chat_id = ? AND date(created_at) = ?",
            (chat_id, today),
        ).fetchone()[0]

    if count > 0:
        return None
    return "No expenses logged today — nothing spent, or just forgot? A quick “spent 100 on …” keeps the budget honest."
