"""Day 11. SEC filing pipeline orchestrator.

Two entry-points:

  analyse_live(ticker)            EDGAR fetch -> XBRL parse -> 10-K parse
                                  -> AI risk briefing
  analyse_sample(sample_id)       same flow but from cached EDGAR JSON
                                  + risk-text on disk in ``sample_data/``.
                                  Used for the bundled demo and for tests.

The result dict has the same shape either way so the UI does not branch.
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from chart import render_ratios_history, render_revenue_history, render_risk_topics
from edgar import EdgarClient, EdgarError, FilingSummary
from filing_parser import RiskFactorsBody, parse_10k_html, parse_risk_factors_text
from financials import FinancialReadout, build_readout
from risk_extractor import RiskBriefing, fallback_briefing, fetch_briefing
from xbrl_parser import parse_company_facts

log = logging.getLogger(__name__)

HERE = Path(__file__).resolve().parent
SAMPLE_DIR = HERE / "sample_data"
CHART_ROOT = HERE / "outputs" / "charts"


@dataclass
class AnalysisResult:
    run_id: str
    elapsed_ms: int
    source: str               # "live" | "sample"
    ticker: str
    cik: int
    company_name: str
    form: str
    fiscal_year: int | None
    filing: FilingSummary | None
    readout: FinancialReadout
    risk_factors: RiskFactorsBody
    risk_brief: dict          # already-shaped dict (real or fallback)
    charts: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "elapsed_ms": self.elapsed_ms,
            "source": self.source,
            "ticker": self.ticker,
            "cik": self.cik,
            "company_name": self.company_name,
            "form": self.form,
            "fiscal_year": self.fiscal_year,
            "filing": (self.filing.__dict__ if self.filing else None),
            "readout": self.readout.to_dict(),
            "risk_factors": self.risk_factors.to_dict(),
            "risk_brief": dict(self.risk_brief),
            "charts": dict(self.charts),
            "warnings": list(self.warnings),
        }


def _build_run_id() -> str:
    return uuid.uuid4().hex[:12]


def _render_charts(rid: str, readout: FinancialReadout, risk_brief: dict) -> dict[str, str]:
    chart_dir = CHART_ROOT / rid
    chart_dir.mkdir(parents=True, exist_ok=True)
    out: dict[str, str] = {}
    try:
        render_revenue_history(
            years=[y.to_dict() for y in readout.history.years],
            out_path=chart_dir / "revenue_history.png",
        )
        out["revenue_history"] = f"/api/charts/{rid}/revenue_history.png"
    except Exception:
        log.exception("revenue chart failed")
    try:
        render_ratios_history(
            ratios=[r.to_dict() for r in readout.ratios],
            out_path=chart_dir / "ratios_history.png",
        )
        out["ratios_history"] = f"/api/charts/{rid}/ratios_history.png"
    except Exception:
        log.exception("ratios chart failed")
    try:
        render_risk_topics(
            risks=risk_brief.get("risks", []),
            out_path=chart_dir / "risk_topics.png",
        )
        out["risk_topics"] = f"/api/charts/{rid}/risk_topics.png"
    except Exception:
        log.exception("risk topics chart failed")
    return out


def _briefing_or_fallback(
    body: RiskFactorsBody,
    *,
    company_name: str,
    fiscal_year: int | None,
    skip_ai: bool,
) -> dict:
    if skip_ai or not body.paragraphs:
        return _annotate(fallback_briefing(body), source="fallback")
    try:
        b: RiskBriefing = fetch_briefing(
            body, company_name=company_name, fiscal_year=fiscal_year,
        )
        out = b.to_dict()
        out["source"] = "deepseek"
        return out
    except Exception:
        log.exception("AI risk extractor failed; using deterministic fallback")
        return _annotate(fallback_briefing(body), source="fallback")


def _annotate(d: dict, *, source: str) -> dict:
    d["source"] = source
    d.setdefault("cost_usd", 0.0)
    d.setdefault("model", "deterministic")
    d.setdefault("latency_ms", 0)
    return d


# ----------------------------------------------------------------------
# Live path: ticker -> EDGAR -> parse -> AI
# ----------------------------------------------------------------------

def analyse_live(
    ticker_or_cik: str,
    *,
    form: str = "10-K",
    user_agent: str | None = None,
    skip_ai: bool = False,
    render_charts: bool = True,
    run_id: str | None = None,
) -> AnalysisResult:
    started = time.time()
    rid = run_id or _build_run_id()

    client = EdgarClient(user_agent=user_agent or EdgarClient().user_agent)
    dossier = client.lookup(ticker_or_cik)

    # Pick the most recent filing of the requested form
    filings = [f for f in dossier.filings if f.form == form]
    if not filings:
        raise EdgarError(
            f"No {form} filings found for {dossier.meta.name} (CIK {dossier.meta.cik})."
        )
    chosen = filings[0]

    # Pull XBRL + parse financials
    facts = client.company_facts(dossier.meta.cik)
    history = parse_company_facts(facts, ticker=dossier.meta.ticker, n_years=5)
    readout = build_readout(history)

    # Pull HTML and parse risk factors
    html = client.fetch_filing_html(dossier.meta.cik, chosen)
    body = parse_10k_html(html)

    fy = history.years[0].fiscal_year if history.years else None
    risk_brief = _briefing_or_fallback(
        body, company_name=dossier.meta.name, fiscal_year=fy, skip_ai=skip_ai,
    )

    charts = _render_charts(rid, readout, risk_brief) if render_charts else {}

    elapsed_ms = int((time.time() - started) * 1000)
    return AnalysisResult(
        run_id=rid, elapsed_ms=elapsed_ms, source="live",
        ticker=dossier.meta.ticker, cik=dossier.meta.cik,
        company_name=dossier.meta.name, form=form,
        fiscal_year=fy, filing=chosen,
        readout=readout, risk_factors=body, risk_brief=risk_brief,
        charts=charts, warnings=list(body.parser_warnings),
    )


# ----------------------------------------------------------------------
# Sample path: bundled JSON + text on disk
# ----------------------------------------------------------------------

def _sample_paths(sample_id: str) -> tuple[Path, Path, Path]:
    facts = SAMPLE_DIR / f"sample_{sample_id}_facts.json"
    risks = SAMPLE_DIR / f"sample_{sample_id}_risks.txt"
    meta  = SAMPLE_DIR / f"sample_{sample_id}_meta.json"
    return facts, risks, meta


def analyse_sample(
    sample_id: str,
    *,
    skip_ai: bool = False,
    render_charts: bool = True,
    run_id: str | None = None,
) -> AnalysisResult:
    started = time.time()
    rid = run_id or _build_run_id()

    facts_p, risks_p, meta_p = _sample_paths(sample_id.lower())
    if not facts_p.is_file():
        raise FileNotFoundError(f"Sample data missing: {facts_p}")

    meta = {}
    if meta_p.is_file():
        try:
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            meta = {}

    facts = json.loads(facts_p.read_text(encoding="utf-8"))
    history = parse_company_facts(
        facts,
        ticker=str(meta.get("ticker", sample_id.upper())),
        n_years=5,
    )
    readout = build_readout(history)

    text = risks_p.read_text(encoding="utf-8") if risks_p.is_file() else ""
    body = parse_risk_factors_text(text)

    fy = history.years[0].fiscal_year if history.years else meta.get("fiscal_year")
    risk_brief = _briefing_or_fallback(
        body,
        company_name=str(meta.get("company_name") or facts.get("entityName", "Unknown")),
        fiscal_year=fy,
        skip_ai=skip_ai,
    )

    charts = _render_charts(rid, readout, risk_brief) if render_charts else {}

    filing = None
    if meta.get("filing"):
        try:
            filing = FilingSummary(**meta["filing"])
        except TypeError:
            filing = None

    elapsed_ms = int((time.time() - started) * 1000)
    return AnalysisResult(
        run_id=rid, elapsed_ms=elapsed_ms, source="sample",
        ticker=str(meta.get("ticker", sample_id.upper())),
        cik=int(meta.get("cik") or facts.get("cik", 0)),
        company_name=str(meta.get("company_name") or facts.get("entityName", "Unknown")),
        form=str(meta.get("form", "10-K")),
        fiscal_year=fy, filing=filing,
        readout=readout, risk_factors=body, risk_brief=risk_brief,
        charts=charts, warnings=list(body.parser_warnings),
    )
