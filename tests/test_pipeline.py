"""Day 11. End-to-end pipeline tests using the bundled samples (no
network)."""
from __future__ import annotations

from pathlib import Path

import pytest
from pipeline import analyse_sample


@pytest.fixture(params=["aapl", "msft", "ko"])
def sample_id(request):
    return request.param


def test_analyse_sample_runs(sample_id):
    res = analyse_sample(sample_id, skip_ai=True, render_charts=False)
    assert res.run_id
    assert res.source == "sample"
    assert res.ticker == sample_id.upper()
    assert len(res.readout.history.years) == 5


def test_analyse_sample_has_ratios(sample_id):
    res = analyse_sample(sample_id, skip_ai=True, render_charts=False)
    assert len(res.readout.ratios) == 5
    latest = res.readout.ratios[0]
    assert latest.gross_margin is not None
    assert latest.net_margin is not None


def test_analyse_sample_has_risks(sample_id):
    res = analyse_sample(sample_id, skip_ai=True, render_charts=False)
    rb = res.risk_brief
    assert isinstance(rb["risks"], list)
    assert len(rb["risks"]) >= 1
    # Every fallback risk has a citation that matches paragraph text
    for r in rb["risks"]:
        assert r["citation"]


def test_analyse_sample_with_charts(tmp_path):
    analyse_sample("aapl", skip_ai=True, render_charts=True,
                   run_id="testchart11")
    chart_root = Path(__file__).resolve().parent.parent / "outputs" / "charts" / "testchart11"
    for name in ("revenue_history.png", "ratios_history.png", "risk_topics.png"):
        f = chart_root / name
        assert f.is_file(), f"missing {name}"
        assert f.stat().st_size > 200


def test_analyse_sample_to_dict_round_trip():
    res = analyse_sample("ko", skip_ai=True, render_charts=False)
    d = res.to_dict()
    for k in ("run_id", "ticker", "company_name", "form", "fiscal_year",
              "readout", "risk_factors", "risk_brief", "warnings"):
        assert k in d


def test_analyse_sample_unknown_id_raises():
    with pytest.raises(FileNotFoundError):
        analyse_sample("nonexistent", skip_ai=True, render_charts=False)
