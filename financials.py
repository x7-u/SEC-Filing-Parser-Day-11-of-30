"""Day 11. Key ratios computed from the XBRL parsed history.

Brief lists "automated ratio computation" as post-30, but XBRL gives us
all the inputs so we ship the ten textbook ratios as part of the MVP.
Pure functions, no IO.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from xbrl_parser import FinancialHistory, StatementYear


@dataclass
class YearRatios:
    fiscal_year: int
    # Profitability
    gross_margin: float | None = None
    operating_margin: float | None = None
    net_margin: float | None = None
    return_on_equity: float | None = None
    return_on_assets: float | None = None
    # Liquidity
    current_ratio: float | None = None
    cash_ratio: float | None = None
    # Leverage
    debt_to_equity: float | None = None
    long_term_debt_to_assets: float | None = None
    # Cash quality
    free_cash_flow: float | None = None     # OCF - CapEx
    fcf_margin: float | None = None
    ocf_to_net_income: float | None = None  # quality of earnings

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class FinancialReadout:
    history: FinancialHistory
    ratios: list[YearRatios] = field(default_factory=list)
    yoy_growth: dict[str, float | None] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "history": self.history.to_dict(),
            "ratios": [r.to_dict() for r in self.ratios],
            "yoy_growth": dict(self.yoy_growth),
        }


def _safe_div(a: float | None, b: float | None) -> float | None:
    if a is None or b is None or b == 0:
        return None
    return a / b


def compute_ratios(year: StatementYear) -> YearRatios:
    """Per-year ratios. None where the inputs are missing."""
    r = YearRatios(fiscal_year=year.fiscal_year)
    rev = year.revenue
    cogs = year.cost_of_revenue
    gross = year.gross_profit
    if gross is None and rev is not None and cogs is not None:
        gross = rev - cogs

    r.gross_margin = _safe_div(gross, rev)
    r.operating_margin = _safe_div(year.operating_income, rev)
    r.net_margin = _safe_div(year.net_income, rev)
    r.return_on_equity = _safe_div(year.net_income, year.equity)
    r.return_on_assets = _safe_div(year.net_income, year.total_assets)
    r.current_ratio = _safe_div(year.current_assets, year.current_liabilities)
    r.cash_ratio = _safe_div(year.cash, year.current_liabilities)
    r.debt_to_equity = _safe_div(year.long_term_debt, year.equity)
    r.long_term_debt_to_assets = _safe_div(year.long_term_debt, year.total_assets)
    if year.operating_cash_flow is not None and year.capex is not None:
        r.free_cash_flow = year.operating_cash_flow - year.capex
        r.fcf_margin = _safe_div(r.free_cash_flow, rev)
    r.ocf_to_net_income = _safe_div(year.operating_cash_flow, year.net_income)
    return r


def yoy_growth(history: FinancialHistory) -> dict[str, float | None]:
    """Year-over-year growth on the headline figures from the most recent
    fiscal year vs the one before. Returns ``None`` per metric if either
    year is missing the value or the prior year is zero."""
    if len(history.years) < 2:
        return {}
    a = history.years[0]   # most recent
    b = history.years[1]   # prior
    out: dict[str, float | None] = {}
    for attr in ("revenue", "operating_income", "net_income",
                 "operating_cash_flow", "total_assets", "equity"):
        cur, prv = getattr(a, attr), getattr(b, attr)
        if cur is None or prv is None or prv == 0:
            out[attr] = None
        else:
            out[attr] = (cur - prv) / abs(prv)
    return out


def build_readout(history: FinancialHistory) -> FinancialReadout:
    return FinancialReadout(
        history=history,
        ratios=[compute_ratios(y) for y in history.years],
        yoy_growth=yoy_growth(history),
    )
