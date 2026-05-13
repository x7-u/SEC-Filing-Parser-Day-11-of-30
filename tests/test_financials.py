"""Day 11. Ratios + readout tests."""
from __future__ import annotations

import json
from pathlib import Path

from financials import build_readout, compute_ratios, yoy_growth
from xbrl_parser import StatementYear, parse_company_facts


def _hist(name: str):
    p = Path(__file__).resolve().parent.parent / "sample_data" / f"sample_{name}_facts.json"
    facts = json.loads(p.read_text(encoding="utf-8"))
    return parse_company_facts(facts, ticker=name.upper(), n_years=5)


def test_ratios_basic_aapl():
    h = _hist("aapl")
    latest = h.years[0]
    r = compute_ratios(latest)
    # Apple 2024: 391bn rev, 180.7bn gross -> ~46% gross margin
    assert r.gross_margin is not None
    assert 0.40 < r.gross_margin < 0.55
    # Net income 93.7bn -> ~24% net margin
    assert r.net_margin is not None
    assert 0.20 < r.net_margin < 0.30


def test_ratios_handle_missing_inputs():
    sy = StatementYear(fiscal_year=2024)
    r = compute_ratios(sy)
    assert r.gross_margin is None
    assert r.net_margin is None
    assert r.return_on_equity is None
    assert r.free_cash_flow is None


def test_yoy_growth_aapl_revenue_positive():
    h = _hist("aapl")
    yoy = yoy_growth(h)
    # 2024 revenue 391bn, 2023 was 383bn -> ~2% growth
    assert yoy["revenue"] is not None
    assert 0.0 < yoy["revenue"] < 0.05


def test_yoy_growth_returns_empty_for_single_year():
    h = _hist("aapl")
    h.years = h.years[:1]
    assert yoy_growth(h) == {}


def test_build_readout_round_trip():
    h = _hist("msft")
    readout = build_readout(h)
    assert len(readout.ratios) == len(h.years)
    assert readout.history.cik == h.cik
    d = readout.to_dict()
    assert "history" in d and "ratios" in d and "yoy_growth" in d


def test_fcf_is_ocf_minus_capex():
    h = _hist("ko")
    latest = h.years[0]
    r = compute_ratios(latest)
    expected = (latest.operating_cash_flow or 0) - (latest.capex or 0)
    assert r.free_cash_flow is not None
    assert abs(r.free_cash_flow - expected) < 1e-6
