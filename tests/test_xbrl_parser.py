"""Day 11. XBRL parser tests."""
from __future__ import annotations

import json
from pathlib import Path

from xbrl_parser import (
    NET_INCOME_TAGS,
    REVENUE_TAGS,
    _annual_value,
    _facts_for_concept,
    parse_company_facts,
)


def _facts(name: str) -> dict:
    p = Path(__file__).resolve().parent.parent / "sample_data" / f"sample_{name}_facts.json"
    return json.loads(p.read_text(encoding="utf-8"))


def test_parse_aapl_returns_5_years():
    h = parse_company_facts(_facts("aapl"), ticker="AAPL", n_years=5)
    assert len(h.years) == 5
    assert h.ticker == "AAPL"
    assert h.cik == 320193


def test_parse_aapl_revenue_descending():
    h = parse_company_facts(_facts("aapl"), ticker="AAPL", n_years=5)
    fys = [y.fiscal_year for y in h.years]
    assert fys == sorted(fys, reverse=True)


def test_parse_aapl_revenue_2024_value():
    h = parse_company_facts(_facts("aapl"), ticker="AAPL")
    latest = h.years[0]
    assert latest.fiscal_year == 2024
    assert latest.revenue == 391_035_000_000


def test_parse_msft_eps_present():
    h = parse_company_facts(_facts("msft"), ticker="MSFT")
    latest = h.years[0]
    assert latest.eps_basic is not None and latest.eps_basic > 0
    assert latest.eps_diluted is not None


def test_parse_ko_balance_sheet_present():
    h = parse_company_facts(_facts("ko"), ticker="KO")
    latest = h.years[0]
    assert latest.total_assets is not None
    assert latest.equity is not None
    assert latest.cash is not None


def test_parse_n_years_clamp():
    h = parse_company_facts(_facts("aapl"), ticker="AAPL", n_years=3)
    assert len(h.years) == 3


def test_facts_for_concept_returns_first_match():
    f = _facts("msft")
    node = _facts_for_concept(f, REVENUE_TAGS)
    assert node is not None
    # AAPL uses CostOfGoodsAndServicesSold; MSFT uses CostOfRevenue.
    # Both should still be findable via their respective synonyms.


def test_annual_value_picks_fy_form_10k():
    f = _facts("aapl")
    node = _facts_for_concept(f, NET_INCOME_TAGS)
    val = _annual_value(node, 2024)
    assert val == 93_736_000_000


def test_annual_value_returns_none_for_unknown_year():
    f = _facts("aapl")
    node = _facts_for_concept(f, NET_INCOME_TAGS)
    assert _annual_value(node, 1990) is None


def test_parse_handles_empty_facts():
    h = parse_company_facts({}, ticker="ZZZ")
    assert h.years == []
