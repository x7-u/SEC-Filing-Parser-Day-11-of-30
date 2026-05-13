"""Day 11. 10-K HTML / risk-text parser tests."""
from __future__ import annotations

from filing_parser import (
    _first_sentence,
    _split_into_paragraphs,
    parse_10k_html,
    parse_risk_factors_text,
)

_SAMPLE_HTML = """
<html><body>
<h1>Cover</h1>
<p>Item 1A. Risk Factors</p>
<p>Table of contents row.</p>
<h2>Item 1A. Risk Factors</h2>
<p>You should carefully consider the risks below.</p>
<p>Macroeconomic conditions could adversely affect demand. A weakening
of consumer spending in our key markets has historically reduced unit
volumes and operating cash flow.</p>

<p>We rely on a small number of contract manufacturers in East Asia.
Geopolitical tension or trade restrictions could disrupt our supply chain.</p>

<p>Item 1B. Unresolved Staff Comments</p>
<p>None.</p>
</body></html>
"""


def test_parse_10k_html_finds_section():
    body = parse_10k_html(_SAMPLE_HTML)
    assert len(body.paragraphs) >= 2
    assert body.word_count > 0


def test_parse_10k_html_skips_table_of_contents_anchor():
    body = parse_10k_html(_SAMPLE_HTML)
    # Risk paragraphs should be the macroeconomic + supply-chain ones,
    # NOT the TOC entry "Item 1A. Risk Factors".
    leads = [p.lead_sentence.lower() for p in body.paragraphs]
    assert any("macroeconomic" in s for s in leads)
    assert any("contract manufacturers" in s or "supply chain" in s.lower() or "geopolitical" in s for s in leads)


def test_parse_10k_html_returns_warning_when_no_anchor():
    body = parse_10k_html("<html><body><p>nothing here</p></body></html>")
    assert any("anchor" in w.lower() for w in body.parser_warnings)


def test_parse_risk_factors_text_splits_paragraphs():
    body = parse_risk_factors_text(
        "Macroeconomic conditions could affect demand for our products.\n\n"
        "Cybersecurity incidents could result in business interruption "
        "and intellectual property loss.\n\n"
        "Supply chain disruption in East Asia could materially affect "
        "our ability to ship product on schedule."
    )
    assert len(body.paragraphs) >= 3


def test_first_sentence_truncates_long_run_on():
    s = "This is a really long lead sentence that just keeps going and going far past any reasonable header length without ever finding a terminal punctuation mark and so we expect the helper to truncate it"
    out = _first_sentence(s, max_chars=80)
    assert out.endswith("...")
    assert len(out) <= 83


def test_first_sentence_keeps_short_intact():
    out = _first_sentence("We rely on a small number of suppliers. Other detail follows.")
    assert out.endswith(".")
    assert "Other detail" not in out


def test_lead_sentences_only_caps_size():
    body = parse_risk_factors_text(
        "\n\n".join(f"Risk paragraph {i}. " + ("More text. " * 30) for i in range(50))
    )
    digest = body.lead_sentences_only(max_chars=2000)
    assert len(digest) <= 2000


def test_split_drops_short_fragments():
    paras = _split_into_paragraphs("OK\n\nThis is a longer paragraph well above thirty chars.\n\nshort\n\nAnother long paragraph that should also be kept here.")
    assert len(paras) == 2


def test_parse_handles_empty_text():
    body = parse_risk_factors_text("")
    assert body.paragraphs == []
    assert body.word_count == 0
