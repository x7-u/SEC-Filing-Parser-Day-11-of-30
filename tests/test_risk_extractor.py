"""Day 11. Risk extractor (deterministic fallback + citation validation)."""
from __future__ import annotations

from filing_parser import parse_risk_factors_text
from risk_extractor import _validate_citation, fallback_briefing

_TEXT = (
    "Macroeconomic conditions could adversely affect demand. "
    "A weakening of consumer spending in our key markets has historically "
    "reduced volumes and operating cash flow.\n\n"
    "We rely on a small number of contract manufacturers in East Asia. "
    "Geopolitical tension or trade restrictions could disrupt supply.\n\n"
    "Cybersecurity incidents could result in business interruption."
)


def test_fallback_returns_five_or_fewer():
    body = parse_risk_factors_text(_TEXT)
    out = fallback_briefing(body)
    assert isinstance(out["risks"], list)
    assert 1 <= len(out["risks"]) <= 5


def test_fallback_attaches_summary():
    body = parse_risk_factors_text(_TEXT)
    out = fallback_briefing(body)
    assert "deterministic" in out["summary"].lower() or "fallback" in out["summary"].lower()


def test_fallback_each_risk_has_citation():
    body = parse_risk_factors_text(_TEXT)
    out = fallback_briefing(body)
    for r in out["risks"]:
        assert r["citation"]


def test_validate_citation_substring_match():
    body = parse_risk_factors_text(_TEXT)
    assert _validate_citation(
        "macroeconomic conditions could adversely affect demand",
        body,
    )


def test_validate_citation_rejects_invented_text():
    body = parse_risk_factors_text(_TEXT)
    assert not _validate_citation(
        "We have an existential threat from alien invasion.",
        body,
    )


def test_validate_citation_rejects_too_short():
    body = parse_risk_factors_text(_TEXT)
    assert not _validate_citation("the", body)


def test_validate_citation_handles_whitespace_diffs():
    body = parse_risk_factors_text(_TEXT)
    # Mixed-case, extra whitespace
    assert _validate_citation(
        "  geopolitical    tension or  trade  restrictions  ",
        body,
    )
