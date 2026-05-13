"""Day 11. Seven-sheet Excel workbook.

Sheets in order:
  1. Summary           title, masthead, headline figures, AI summary,
                       embedded chart PNGs
  2. Income Statement  multi-year, USD format, gross/op/net margins
  3. Balance Sheet     multi-year, USD format
  4. Cash Flow         multi-year + computed FCF row
  5. Ratios            10 ratios x N years, with the YoY growth strip
  6. Risk Factors      AI top-5 ranking with severity-tinted rows + citation
  7. Risk Verbatim     full risk paragraph text, indexed
"""
from __future__ import annotations

import datetime as dt
import logging
import re
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

log = logging.getLogger(__name__)

INK         = "FF0E0E0E"
RED         = "FFC8102E"
NAVY        = "FF1A4480"
GREY        = "FF7A7268"
PINK        = "FFFFF1E5"
HEADER_FILL = "FF0E0E0E"   # newspaper-style black header band

SEV_TINT = {
    "low":      "FFE9F2DE",
    "medium":   "FFFCE9C0",
    "high":     "FFF7D1C8",
    "critical": "FFE5BDB7",
}

USD_FMT = '"$"#,##0;[Red]-"$"#,##0;-'
USD_DEC_FMT = '"$"#,##0.00;[Red]-"$"#,##0.00;-'
PCT_FMT = "0.00%"
NUM_FMT = "#,##0.00"
INT_FMT = "#,##0"


def _slug(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", (s or "")).strip("_").lower()
    return s or "filing"


def _h1(ws, text: str, *, span: int = 8) -> None:
    ws.cell(row=1, column=1, value=text).font = Font(name="Cambria", size=18, bold=True, color=INK)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=span)


def _band(ws, row: int, headers: tuple[str, ...]) -> None:
    for j, h in enumerate(headers, start=1):
        c = ws.cell(row=row, column=j, value=h)
        c.font = Font(bold=True, color="FFFFFFFF", size=10)
        c.fill = PatternFill("solid", fgColor=HEADER_FILL)
        c.alignment = Alignment(horizontal="center")


def write_workbook(result: dict, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ticker = result.get("ticker") or "filing"
    fy = result.get("fiscal_year") or ""
    fname = f"sec_{_slug(ticker)}_{fy}_{dt.datetime.now().strftime('%Y%m%d-%H%M')}.xlsx"
    path = out_dir / fname

    wb = Workbook()

    history = result.get("readout", {}).get("history", {})
    years = list(history.get("years", []))
    fy_labels = [str(y.get("fiscal_year", "")) for y in years]
    ratios = list(result.get("readout", {}).get("ratios", []))
    risk_brief = result.get("risk_brief", {}) or {}
    risks = risk_brief.get("risks", []) or []
    body = result.get("risk_factors", {}) or {}

    # ---------- Summary -------------------------------------------------
    ws = wb.active
    ws.title = "Summary"
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 24
    _h1(ws, f"{result.get('company_name', '')}  /  {result.get('form', '10-K')}  /  FY{fy}")
    sub = ws.cell(row=2, column=1, value=(
        f"Ticker {ticker}  /  CIK {result.get('cik', '')}  /  "
        f"Source {result.get('source', '')}  /  "
        f"Run {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}"
    ))
    sub.font = Font(italic=True, size=10, color=INK)
    ws.merge_cells("A2:H2")

    if years:
        latest = years[0]
        rev = latest.get("revenue") or 0
        ni = latest.get("net_income") or 0
        ocf = latest.get("operating_cash_flow") or 0
        capex = latest.get("capex") or 0
        fcf = (ocf - capex) if ocf and capex is not None else None
        headline = [
            ("Revenue (latest FY)",        rev,      USD_FMT),
            ("Net income (latest FY)",     ni,       USD_FMT),
            ("Operating cash flow",        ocf,      USD_FMT),
            ("Free cash flow (OCF-CapEx)", fcf,      USD_FMT),
            ("Total assets",               latest.get("total_assets"), USD_FMT),
            ("Equity",                     latest.get("equity"), USD_FMT),
            ("Risks flagged",              len(risks), INT_FMT),
        ]
        for i, (k, v, fmt) in enumerate(headline, start=4):
            ws.cell(row=i, column=1, value=k).font = Font(bold=True)
            c = ws.cell(row=i, column=2, value=v)
            if v is not None:
                c.number_format = fmt

    if risk_brief.get("summary"):
        ws.cell(row=12, column=1, value="AI risk summary").font = Font(bold=True)
        ws.cell(row=13, column=1, value=risk_brief["summary"]).alignment = Alignment(
            wrap_text=True, vertical="top"
        )
        ws.merge_cells(start_row=13, start_column=1, end_row=13, end_column=8)

    # Embedded charts
    anchor = "D4"
    for name in ("revenue_history", "ratios_history", "risk_topics"):
        chart_path = _chart_path(result, name)
        if chart_path and chart_path.is_file():
            try:
                buf = BytesIO(chart_path.read_bytes())
                img = XLImage(buf)
                img.width, img.height = 460, 220
                ws.add_image(img, anchor)
                col_letter = anchor[0]
                row_n = int(anchor[1:])
                anchor = f"{col_letter}{row_n + 13}"
            except Exception:
                log.exception("embed %s failed", name)

    # ---------- Income Statement ---------------------------------------
    iws = wb.create_sheet("Income Statement")
    inc_rows = [
        ("Revenue",            "revenue",            USD_FMT),
        ("Cost of revenue",    "cost_of_revenue",    USD_FMT),
        ("Gross profit",       "gross_profit",       USD_FMT),
        ("Operating expenses", "operating_expenses", USD_FMT),
        ("Operating income",   "operating_income",   USD_FMT),
        ("Net income",         "net_income",         USD_FMT),
        ("EPS basic",          "eps_basic",          USD_DEC_FMT),
        ("EPS diluted",        "eps_diluted",        USD_DEC_FMT),
    ]
    _income_balance_cash(iws, "Income statement", years, inc_rows, fy_labels)

    # ---------- Balance Sheet ------------------------------------------
    bws = wb.create_sheet("Balance Sheet")
    bal_rows = [
        ("Total assets",        "total_assets",        USD_FMT),
        ("Current assets",      "current_assets",      USD_FMT),
        ("Cash",                "cash",                USD_FMT),
        ("Total liabilities",   "total_liabilities",   USD_FMT),
        ("Current liabilities", "current_liabilities", USD_FMT),
        ("Long-term debt",      "long_term_debt",      USD_FMT),
        ("Equity",              "equity",              USD_FMT),
    ]
    _income_balance_cash(bws, "Balance sheet", years, bal_rows, fy_labels)

    # ---------- Cash Flow ----------------------------------------------
    cws = wb.create_sheet("Cash Flow")
    cf_rows = [
        ("Operating cash flow", "operating_cash_flow", USD_FMT),
        ("Investing cash flow", "investing_cash_flow", USD_FMT),
        ("Financing cash flow", "financing_cash_flow", USD_FMT),
        ("Capital expenditure", "capex",               USD_FMT),
    ]
    _income_balance_cash(cws, "Cash flow", years, cf_rows, fy_labels)

    # FCF row computed
    last_row = 3 + len(cf_rows)
    cws.cell(row=last_row + 1, column=1, value="Free cash flow (OCF - CapEx)").font = Font(bold=True)
    for j, y in enumerate(years, start=2):
        ocf, capex = y.get("operating_cash_flow"), y.get("capex")
        v = (ocf - capex) if ocf is not None and capex is not None else None
        c = cws.cell(row=last_row + 1, column=j, value=v)
        if v is not None:
            c.number_format = USD_FMT

    # ---------- Ratios -------------------------------------------------
    rws = wb.create_sheet("Ratios")
    ratio_defs = (
        ("Gross margin",         "gross_margin",       PCT_FMT),
        ("Operating margin",     "operating_margin",   PCT_FMT),
        ("Net margin",           "net_margin",         PCT_FMT),
        ("Return on equity",     "return_on_equity",   PCT_FMT),
        ("Return on assets",     "return_on_assets",   PCT_FMT),
        ("Current ratio",        "current_ratio",      NUM_FMT),
        ("Cash ratio",           "cash_ratio",         NUM_FMT),
        ("Debt to equity",       "debt_to_equity",     NUM_FMT),
        ("LT debt / total assets","long_term_debt_to_assets", PCT_FMT),
        ("Free cash flow",       "free_cash_flow",     USD_FMT),
        ("FCF margin",           "fcf_margin",         PCT_FMT),
        ("OCF / net income",     "ocf_to_net_income",  NUM_FMT),
    )
    rws.cell(row=1, column=1, value="Ratios").font = Font(name="Cambria", size=18, bold=True)
    rws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=1 + len(years))
    headers = ("Ratio",) + tuple(fy_labels)
    _band(rws, 3, headers)
    for i, (label, key, fmt) in enumerate(ratio_defs, start=4):
        rws.cell(row=i, column=1, value=label).font = Font(bold=True)
        for j, r in enumerate(ratios, start=2):
            v = r.get(key)
            cell = rws.cell(row=i, column=j, value=v)
            if v is not None:
                cell.number_format = fmt

    rws.column_dimensions["A"].width = 26
    for j in range(2, 2 + len(years)):
        rws.column_dimensions[get_column_letter(j)].width = 14

    # ---------- Risk Factors (AI ranked) -------------------------------
    rkws = wb.create_sheet("Risk Factors")
    rkws.cell(row=1, column=1, value="AI risk briefing").font = Font(name="Cambria", size=18, bold=True)
    rkws.merge_cells("A1:F1")
    if risk_brief.get("summary"):
        rkws.cell(row=2, column=1, value=risk_brief["summary"]).alignment = Alignment(
            wrap_text=True, vertical="top"
        )
        rkws.merge_cells("A2:F2")
    rk_cols = ("Rank", "Title", "Topic", "Severity", "Materiality",
               "Specificity", "Summary", "Citation")
    _band(rkws, 4, rk_cols)
    for i, r in enumerate(risks, start=5):
        sev = str(r.get("severity", "low")).lower()
        tint = SEV_TINT.get(sev, "")
        cells = (
            r.get("rank"),
            r.get("title"),
            r.get("topic"),
            sev,
            r.get("materiality"),
            r.get("specificity"),
            r.get("summary"),
            r.get("citation"),
        )
        for j, v in enumerate(cells, start=1):
            cell = rkws.cell(row=i, column=j, value=v)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if tint:
                cell.fill = PatternFill("solid", fgColor=tint)
    for j, w in enumerate((6, 32, 14, 12, 12, 12, 50, 60), start=1):
        rkws.column_dimensions[get_column_letter(j)].width = w
    rkws.row_dimensions[2].height = 36

    # ---------- Risk Factors (verbatim) -------------------------------
    vws = wb.create_sheet("Risk Verbatim")
    vws.cell(row=1, column=1, value="Risk Factors, verbatim").font = Font(name="Cambria", size=16, bold=True)
    vws.merge_cells("A1:C1")
    _band(vws, 3, ("#", "Lead sentence", "Full paragraph"))
    for i, p in enumerate(body.get("paragraphs", []), start=4):
        vws.cell(row=i, column=1, value=p.get("index"))
        vws.cell(row=i, column=2, value=p.get("lead_sentence")).alignment = Alignment(
            wrap_text=True, vertical="top"
        )
        vws.cell(row=i, column=3, value=p.get("body")).alignment = Alignment(
            wrap_text=True, vertical="top"
        )
    vws.column_dimensions["A"].width = 4
    vws.column_dimensions["B"].width = 60
    vws.column_dimensions["C"].width = 110

    wb.save(path)
    return path


def _income_balance_cash(ws, title: str, years: list, rows: list, fy_labels: list) -> None:
    ws.cell(row=1, column=1, value=title).font = Font(name="Cambria", size=18, bold=True)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=1 + len(years))
    headers = ("Line",) + tuple(fy_labels)
    _band(ws, 3, headers)
    for i, (label, key, fmt) in enumerate(rows, start=4):
        ws.cell(row=i, column=1, value=label).font = Font(bold=True)
        for j, y in enumerate(years, start=2):
            v = y.get(key)
            cell = ws.cell(row=i, column=j, value=v)
            if v is not None:
                cell.number_format = fmt
    ws.column_dimensions["A"].width = 28
    for j in range(2, 2 + len(years)):
        ws.column_dimensions[get_column_letter(j)].width = 16


def _chart_path(result: dict, name: str) -> Path | None:
    url = result.get("charts", {}).get(name)
    if not url:
        return None
    parts = url.strip("/").split("/")
    if len(parts) < 4:
        return None
    rid, fname = parts[-2], parts[-1]
    return Path(__file__).resolve().parent / "outputs" / "charts" / rid / fname
