"""
api/routes.py — JSON API for the web dashboard.

Thin HTTP wrapper around modules/expenses.py, modules/finance.py and
modules/life_clock.py — every handler here does request validation (via
api/models.py) and response shaping, nothing else. No business logic lives in
this file; it belongs in the modules so the Discord bot and the dashboard call
the exact same functions against the exact same tables.

All routes are scoped to config.OWNER_ID, same as the bot — the dashboard is
a single-user surface onto the same one owner's data.
"""

from fastapi import APIRouter, Depends, HTTPException

from api.auth import require_session
from api.models import LifeClockIn, LifeClockOut, MoneyOut
from config import OWNER_ID
from modules import expenses, finance, life_clock

router = APIRouter(prefix="/api", dependencies=[Depends(require_session)])


# ---------------------------------------------------------------------------
# Money — read-only: budget-cycle spend and gold/TER prices
# ---------------------------------------------------------------------------


@router.get("/money", response_model=MoneyOut)
def get_money():
    budget = expenses.get_budget_summary(OWNER_ID)
    ticker = finance.get_price_ticker()
    return {
        "month_total": budget["total"],
        "month_count": budget["count"],
        "budget": budget["budget"],
        "remaining": budget["remaining"],
        "pct_used": budget["pct_used"],
        "by_category": budget["by_category"],
        "gold": ticker["gold"],
        "ter": ticker["ter"],
    }


# ---------------------------------------------------------------------------
# Life clock (dashboard landing page)
# ---------------------------------------------------------------------------


@router.get("/life-clock", response_model=LifeClockOut)
def get_life_clock():
    return life_clock.get_config()


@router.post("/life-clock", response_model=LifeClockOut)
def set_life_clock(body: LifeClockIn):
    try:
        return life_clock.set_assumed_lifespan(body.assumed_lifespan_years)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
