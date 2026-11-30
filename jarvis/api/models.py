"""
api/models.py — Pydantic request/response models for the dashboard API.
"""

from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Money (budget cycle spend + gold/TER prices)
# ---------------------------------------------------------------------------


class SpendCategoryOut(BaseModel):
    category: str
    total: float


class GoldPriceOut(BaseModel):
    price: float
    change_24h_pct: Optional[float] = None


class TerCurrencyOut(BaseModel):
    ask: float
    bid: float
    change_24h_pct: Optional[float] = None


class TerTickerOut(BaseModel):
    usd: Optional[TerCurrencyOut] = None
    inr: Optional[TerCurrencyOut] = None
    btn: Optional[TerCurrencyOut] = None


class MoneyOut(BaseModel):
    month_total: float
    month_count: int
    budget: Optional[float] = None
    remaining: Optional[float] = None
    pct_used: Optional[float] = None
    by_category: list[SpendCategoryOut]
    gold: Optional[GoldPriceOut] = None
    ter: TerTickerOut


# ---------------------------------------------------------------------------
# Life clock
# ---------------------------------------------------------------------------


class LifeClockOut(BaseModel):
    date_of_birth: str
    assumed_lifespan_years: float


class LifeClockIn(BaseModel):
    assumed_lifespan_years: float = Field(gt=0)
