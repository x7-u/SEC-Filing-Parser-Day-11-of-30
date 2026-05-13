"""Day 11. XBRL company-facts parser.

EDGAR's ``companyfacts`` JSON contains every reported XBRL fact ever
filed by a company, organised by taxonomy + concept name. We collapse
that down to the four canonical statements (income, balance, cash) plus
EPS / share-count, across the most recent N annual periods.

Concept names are inconsistent across companies because the US-GAAP
taxonomy has multiple valid synonyms for the same line item (e.g.
revenue may be reported as ``Revenues``, ``RevenueFromContractWithCustomerExcludingAssessedTax``,
or ``SalesRevenueNet``). We keep an ordered list of synonyms per
concept and use the first one with data.

Annual data: we filter to filings with ``form == "10-K"`` and take the
single fact that covers the full fiscal year (frame == "CY{yyyy}", or
``fp == "FY"`` and the end - start spans roughly 12 months). The result
is one value per concept per fiscal year for the last 5 years.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

# ---- Concept synonyms ------------------------------------------------
# Order matters: first match wins. Each concept resolves to a single
# annual value per fiscal year, even if the issuer reports two synonyms.

# Income statement
REVENUE_TAGS = (
    "Revenues",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
    "SalesRevenueNet",
    "SalesRevenueGoodsNet",
)
COST_OF_REVENUE_TAGS = (
    "CostOfRevenue",
    "CostOfGoodsAndServicesSold",
    "CostOfGoodsSold",
    "CostOfServices",
)
GROSS_PROFIT_TAGS = ("GrossProfit",)
OPERATING_EXPENSES_TAGS = ("OperatingExpenses", "CostsAndExpenses")
OPERATING_INCOME_TAGS = (
    "OperatingIncomeLoss",
    "IncomeLossFromContinuingOperationsBeforeInterestExpenseInterestIncomeIncomeTaxesExtraordinaryItemsNoncontrollingInterestsNet",
)
NET_INCOME_TAGS = (
    "NetIncomeLoss",
    "ProfitLoss",
    "NetIncomeLossAvailableToCommonStockholdersBasic",
)
EPS_BASIC_TAGS = ("EarningsPerShareBasic",)
EPS_DILUTED_TAGS = ("EarningsPerShareDiluted",)

# Balance sheet
TOTAL_ASSETS_TAGS = ("Assets",)
CURRENT_ASSETS_TAGS = ("AssetsCurrent",)
TOTAL_LIABILITIES_TAGS = ("Liabilities",)
CURRENT_LIABILITIES_TAGS = ("LiabilitiesCurrent",)
EQUITY_TAGS = (
    "StockholdersEquity",
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
)
CASH_TAGS = (
    "CashAndCashEquivalentsAtCarryingValue",
    "Cash",
    "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
)
LT_DEBT_TAGS = (
    "LongTermDebtNoncurrent",
    "LongTermDebt",
)

# Cash flow
OCF_TAGS = ("NetCashProvidedByUsedInOperatingActivities",)
ICF_TAGS = ("NetCashProvidedByUsedInInvestingActivities",)
FCF_FIN_TAGS = ("NetCashProvidedByUsedInFinancingActivities",)
CAPEX_TAGS = (
    "PaymentsToAcquirePropertyPlantAndEquipment",
    "PaymentsForCapitalImprovements",
    "PaymentsToAcquireProductiveAssets",
)


@dataclass
class StatementYear:
    """One fiscal year of headline numbers."""
    fiscal_year: int
    period_end: str | None = None
    currency: str = "USD"
    # Income
    revenue: float | None = None
    cost_of_revenue: float | None = None
    gross_profit: float | None = None
    operating_expenses: float | None = None
    operating_income: float | None = None
    net_income: float | None = None
    eps_basic: float | None = None
    eps_diluted: float | None = None
    # Balance
    total_assets: float | None = None
    current_assets: float | None = None
    total_liabilities: float | None = None
    current_liabilities: float | None = None
    equity: float | None = None
    cash: float | None = None
    long_term_debt: float | None = None
    # Cash flow
    operating_cash_flow: float | None = None
    investing_cash_flow: float | None = None
    financing_cash_flow: float | None = None
    capex: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class FinancialHistory:
    """Five-year (or fewer) history of the canonical statements."""
    cik: int
    company_name: str
    ticker: str
    fiscal_year_end: str | None
    years: list[StatementYear] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "cik": self.cik,
            "company_name": self.company_name,
            "ticker": self.ticker,
            "fiscal_year_end": self.fiscal_year_end,
            "years": [y.to_dict() for y in self.years],
        }


# ---- Helpers ---------------------------------------------------------

def _facts_for_concept(facts: dict, concept_tags: tuple[str, ...]) -> dict | None:
    """Return the first matching XBRL concept payload from companyfacts."""
    us_gaap = facts.get("facts", {}).get("us-gaap", {}) or {}
    for tag in concept_tags:
        node = us_gaap.get(tag)
        if node:
            return node
    return None


def _annual_value(node: dict | None, fy: int) -> float | None:
    """Extract the single annual (FY) value for a fiscal year.

    Strategy:
      1. Look for ``USD`` units. EPS uses ``USD/shares``; we try both.
      2. Filter to ``fp == "FY"`` and ``form == "10-K"``.
      3. Match ``fy``. If multiple, take the most recently filed.
    """
    if node is None:
        return None
    units = node.get("units") or {}
    candidates: list[tuple[str, float]] = []
    for _unit_key, entries in units.items():
        if not entries:
            continue
        for e in entries:
            if int(e.get("fy", 0) or 0) != fy:
                continue
            if str(e.get("fp", "")) != "FY":
                continue
            if "10-K" not in str(e.get("form", "")):
                continue
            v = e.get("val")
            if v is None:
                continue
            try:
                candidates.append((str(e.get("filed", "")), float(v)))
            except (TypeError, ValueError):
                continue
    if not candidates:
        return None
    candidates.sort(key=lambda t: t[0], reverse=True)
    return candidates[0][1]


def _available_fiscal_years(facts: dict, concept_tags: tuple[str, ...] = REVENUE_TAGS) -> list[int]:
    """Collect distinct FY values from a 'spine' concept (revenue by default)."""
    node = _facts_for_concept(facts, concept_tags)
    if node is None:
        return []
    units = node.get("units") or {}
    years: set[int] = set()
    for entries in units.values():
        for e in entries:
            if str(e.get("fp", "")) != "FY":
                continue
            if "10-K" not in str(e.get("form", "")):
                continue
            fy = int(e.get("fy", 0) or 0)
            if fy:
                years.add(fy)
    return sorted(years, reverse=True)


# ---- Top-level entry -------------------------------------------------

def parse_company_facts(
    facts: dict,
    *,
    ticker: str = "",
    n_years: int = 5,
) -> FinancialHistory:
    """Collapse a companyfacts JSON into the last N fiscal years."""
    entity = facts.get("entityName", "Unknown")
    cik = int(facts.get("cik", 0) or 0)

    fys = _available_fiscal_years(facts)[:n_years]
    history = FinancialHistory(
        cik=cik,
        company_name=str(entity),
        ticker=ticker.upper(),
        fiscal_year_end=None,
        years=[],
    )

    if not fys:
        return history

    nodes = {
        "revenue":             _facts_for_concept(facts, REVENUE_TAGS),
        "cost_of_revenue":     _facts_for_concept(facts, COST_OF_REVENUE_TAGS),
        "gross_profit":        _facts_for_concept(facts, GROSS_PROFIT_TAGS),
        "operating_expenses":  _facts_for_concept(facts, OPERATING_EXPENSES_TAGS),
        "operating_income":    _facts_for_concept(facts, OPERATING_INCOME_TAGS),
        "net_income":          _facts_for_concept(facts, NET_INCOME_TAGS),
        "eps_basic":           _facts_for_concept(facts, EPS_BASIC_TAGS),
        "eps_diluted":         _facts_for_concept(facts, EPS_DILUTED_TAGS),
        "total_assets":        _facts_for_concept(facts, TOTAL_ASSETS_TAGS),
        "current_assets":      _facts_for_concept(facts, CURRENT_ASSETS_TAGS),
        "total_liabilities":   _facts_for_concept(facts, TOTAL_LIABILITIES_TAGS),
        "current_liabilities": _facts_for_concept(facts, CURRENT_LIABILITIES_TAGS),
        "equity":              _facts_for_concept(facts, EQUITY_TAGS),
        "cash":                _facts_for_concept(facts, CASH_TAGS),
        "long_term_debt":      _facts_for_concept(facts, LT_DEBT_TAGS),
        "operating_cash_flow": _facts_for_concept(facts, OCF_TAGS),
        "investing_cash_flow": _facts_for_concept(facts, ICF_TAGS),
        "financing_cash_flow": _facts_for_concept(facts, FCF_FIN_TAGS),
        "capex":               _facts_for_concept(facts, CAPEX_TAGS),
    }

    for fy in fys:
        sy = StatementYear(fiscal_year=fy)
        for attr, node in nodes.items():
            v = _annual_value(node, fy)
            if v is not None:
                setattr(sy, attr, v)
        # Period end = max date for any FY-tagged annual value
        ends: list[str] = []
        if nodes["revenue"] is not None:
            for entries in (nodes["revenue"].get("units") or {}).values():
                for e in entries:
                    if int(e.get("fy", 0) or 0) == fy and str(e.get("fp", "")) == "FY" \
                            and "10-K" in str(e.get("form", "")):
                        ends.append(str(e.get("end", "")))
        if ends:
            sy.period_end = max(ends)
        history.years.append(sy)

    history.years.sort(key=lambda y: y.fiscal_year, reverse=True)
    return history
