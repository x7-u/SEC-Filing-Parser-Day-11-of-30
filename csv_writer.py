"""Day 11. Three flat CSVs per run."""
from __future__ import annotations

import csv
import datetime as dt
import re
from pathlib import Path


def _slug(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", (s or "")).strip("_").lower()
    return s or "filing"


def _stamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d-%H%M")


def _open(path: Path):
    return path.open("w", encoding="utf-8-sig", newline="")


def _safe(v):
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


def write_financials_csv(result: dict, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ticker = result.get("ticker") or "filing"
    path = out_dir / f"financials_{_slug(ticker)}_{_stamp()}.csv"
    cols = (
        "fiscal_year", "period_end", "currency",
        "revenue", "cost_of_revenue", "gross_profit",
        "operating_expenses", "operating_income", "net_income",
        "eps_basic", "eps_diluted",
        "total_assets", "current_assets",
        "total_liabilities", "current_liabilities",
        "equity", "cash", "long_term_debt",
        "operating_cash_flow", "investing_cash_flow",
        "financing_cash_flow", "capex",
    )
    with _open(path) as f:
        w = csv.writer(f)
        w.writerow(cols)
        for y in result.get("readout", {}).get("history", {}).get("years", []):
            w.writerow([_safe(y.get(c)) for c in cols])
    return path


def write_ratios_csv(result: dict, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ticker = result.get("ticker") or "filing"
    path = out_dir / f"ratios_{_slug(ticker)}_{_stamp()}.csv"
    cols = (
        "fiscal_year",
        "gross_margin", "operating_margin", "net_margin",
        "return_on_equity", "return_on_assets",
        "current_ratio", "cash_ratio",
        "debt_to_equity", "long_term_debt_to_assets",
        "free_cash_flow", "fcf_margin", "ocf_to_net_income",
    )
    with _open(path) as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in result.get("readout", {}).get("ratios", []):
            w.writerow([_safe(r.get(c)) for c in cols])
    return path


def write_risks_csv(result: dict, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ticker = result.get("ticker") or "filing"
    path = out_dir / f"risks_{_slug(ticker)}_{_stamp()}.csv"
    cols = ("rank", "title", "summary", "topic", "severity",
            "materiality", "specificity", "citation")
    with _open(path) as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in result.get("risk_brief", {}).get("risks", []):
            w.writerow([_safe(r.get(c, "")) for c in cols])
    return path
