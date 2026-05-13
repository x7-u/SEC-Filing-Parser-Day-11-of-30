"""Day 11. Excel + CSV writer tests."""
from __future__ import annotations

import csv
from pathlib import Path

import pytest
from csv_writer import write_financials_csv, write_ratios_csv, write_risks_csv
from excel_writer import write_workbook
from openpyxl import load_workbook
from pipeline import analyse_sample


@pytest.fixture
def result_payload() -> dict:
    res = analyse_sample("aapl", skip_ai=True, render_charts=False)
    return res.to_dict()


def test_workbook_seven_sheets(tmp_path: Path, result_payload):
    out = write_workbook(result_payload, tmp_path)
    wb = load_workbook(out)
    assert wb.sheetnames == [
        "Summary", "Income Statement", "Balance Sheet",
        "Cash Flow", "Ratios", "Risk Factors", "Risk Verbatim",
    ]


def test_workbook_income_statement_year_count(tmp_path: Path, result_payload):
    out = write_workbook(result_payload, tmp_path)
    wb = load_workbook(out)
    iws = wb["Income Statement"]
    # Header row 3 has Line + 5 fiscal year columns
    assert iws.cell(row=3, column=2).value is not None
    assert iws.cell(row=3, column=6).value is not None


def test_workbook_currency_format_usd(tmp_path: Path, result_payload):
    out = write_workbook(result_payload, tmp_path)
    wb = load_workbook(out)
    iws = wb["Income Statement"]
    # First data row, first numeric cell (revenue, latest year column 2)
    cell = iws.cell(row=4, column=2)
    assert cell.number_format.startswith('"$"')


def test_financials_csv_has_22_cols(tmp_path: Path, result_payload):
    p = write_financials_csv(result_payload, tmp_path)
    rows = list(csv.reader(p.read_text(encoding="utf-8-sig").splitlines()))
    assert len(rows[0]) == 22


def test_ratios_csv_has_13_cols(tmp_path: Path, result_payload):
    p = write_ratios_csv(result_payload, tmp_path)
    rows = list(csv.reader(p.read_text(encoding="utf-8-sig").splitlines()))
    assert len(rows[0]) == 13


def test_risks_csv_has_correct_columns(tmp_path: Path, result_payload):
    p = write_risks_csv(result_payload, tmp_path)
    rows = list(csv.reader(p.read_text(encoding="utf-8-sig").splitlines()))
    assert rows[0] == [
        "rank", "title", "summary", "topic", "severity",
        "materiality", "specificity", "citation",
    ]
