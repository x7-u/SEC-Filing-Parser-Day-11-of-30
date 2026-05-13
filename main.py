"""Day 11. CLI entry.

  python main.py AAPL                 # live EDGAR fetch
  python main.py --sample aapl        # bundled sample
  python main.py AAPL --skip-ai       # use deterministic ranker
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from csv_writer import (  # noqa: E402
    write_financials_csv,
    write_ratios_csv,
    write_risks_csv,
)
from excel_writer import write_workbook  # noqa: E402
from pipeline import analyse_live, analyse_sample  # noqa: E402

HERE = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Day 11 SEC EDGAR 10-K parser.")
    p.add_argument("ticker", nargs="?", help="Ticker (e.g. AAPL) or CIK (digits).")
    p.add_argument("--sample", help="Use a bundled sample (e.g. aapl, msft, ko).")
    p.add_argument("--form", default="10-K", help="Filing form (default 10-K).")
    p.add_argument("--skip-ai", action="store_true",
                   help="Skip the DeepSeek call; deterministic ranker only.")
    p.add_argument("--user-agent",
                   help="Override the EDGAR User-Agent header.")
    p.add_argument("--out", type=Path, default=HERE / "outputs",
                   help="Output directory.")
    args = p.parse_args(argv)

    if not args.sample and not args.ticker:
        p.error("Provide a ticker or --sample.")

    if args.sample:
        result = analyse_sample(args.sample, skip_ai=args.skip_ai)
    else:
        result = analyse_live(
            args.ticker, form=args.form, skip_ai=args.skip_ai,
            user_agent=args.user_agent,
        )

    payload = result.to_dict()
    args.out.mkdir(parents=True, exist_ok=True)
    xlsx = write_workbook(payload, args.out)
    fin = write_financials_csv(payload, args.out)
    rat = write_ratios_csv(payload, args.out)
    rks = write_risks_csv(payload, args.out)

    rb = result.risk_brief
    print(f"Run id:           {result.run_id}")
    print(f"Source:           {result.source}")
    print(f"Company:          {result.company_name}  ({result.ticker})")
    print(f"CIK:              {result.cik}")
    print(f"Form:             {result.form}  /  FY{result.fiscal_year}")
    print(f"Years parsed:     {len(result.readout.history.years)}")
    print(f"Risk paragraphs:  {len(result.risk_factors.paragraphs)}")
    print(f"Risks flagged:    {len(rb.get('risks', []))}")
    print(f"AI source:        {rb.get('source')}  /  cost ${rb.get('cost_usd', 0):.6f}")
    print(f"Citations matched:{rb.get('citation_match_count', 0)} / {len(rb.get('risks', []))}")
    if rb.get("summary"):
        print(f"AI summary:       {rb['summary'][:160]}...")
    print(f"XLSX:             {xlsx}")
    print(f"Financials CSV:   {fin}")
    print(f"Ratios CSV:       {rat}")
    print(f"Risks CSV:        {rks}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
