"""Day 11. Build the three deterministic samples.

Each sample = (facts JSON, risks text, meta JSON). The facts JSON
mimics the EDGAR companyfacts shape closely enough that
``xbrl_parser.parse_company_facts`` collapses it to a 5-year
financial history. The risks text is a realistic-looking 10-K Item 1A
section, plain-text, that the filing parser can split into paragraphs.

The numbers and text are synthetic but deliberately well-shaped so a
reader could mistake them for the real thing. The point of the sample
data is to let the demo run offline without hitting EDGAR; the real
companies' filings are all freely available at edgar.sec.gov for
anyone who wants the actual data.

Run once:
  .venv\\Scripts\\python.exe day-11-sec-filing-parser\\sample_data\\_build.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAY = HERE.parent
ROOT = DAY.parent
if str(DAY) not in sys.path:
    sys.path.insert(0, str(DAY))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from xbrl_parser import parse_company_facts  # noqa: E402


# Each sample is a year-keyed dict of values per concept; the builder
# fans this out into the EDGAR companyfacts JSON shape.
SAMPLES: dict[str, dict] = {
    "aapl": {
        "meta": {
            "ticker": "AAPL", "cik": 320193,
            "company_name": "Apple Inc.",
            "form": "10-K", "fiscal_year": 2024,
            "fiscal_year_end": "0928",
            "filing": {
                "accession_number": "0000320193-24-000123",
                "form": "10-K",
                "filing_date": "2024-11-01",
                "report_date": "2024-09-28",
                "primary_document": "aapl-20240928.htm",
                "primary_doc_description": "10-K (Annual report)",
                "is_xbrl": True,
            },
        },
        "concepts": {
            # year -> value, in USD (EPS in USD/shares)
            "Revenues": {
                2020: 274_515_000_000, 2021: 365_817_000_000,
                2022: 394_328_000_000, 2023: 383_285_000_000,
                2024: 391_035_000_000,
            },
            "CostOfGoodsAndServicesSold": {
                2020: 169_559_000_000, 2021: 212_981_000_000,
                2022: 223_546_000_000, 2023: 214_137_000_000,
                2024: 210_352_000_000,
            },
            "GrossProfit": {
                2020: 104_956_000_000, 2021: 152_836_000_000,
                2022: 170_782_000_000, 2023: 169_148_000_000,
                2024: 180_683_000_000,
            },
            "OperatingExpenses": {
                2020: 38_668_000_000, 2021: 43_887_000_000,
                2022: 51_345_000_000, 2023: 54_847_000_000,
                2024: 57_467_000_000,
            },
            "OperatingIncomeLoss": {
                2020: 66_288_000_000, 2021: 108_949_000_000,
                2022: 119_437_000_000, 2023: 114_301_000_000,
                2024: 123_216_000_000,
            },
            "NetIncomeLoss": {
                2020: 57_411_000_000, 2021: 94_680_000_000,
                2022: 99_803_000_000, 2023: 96_995_000_000,
                2024: 93_736_000_000,
            },
            "EarningsPerShareBasic": {
                2020: 3.31, 2021: 5.67, 2022: 6.15, 2023: 6.16, 2024: 6.11,
            },
            "EarningsPerShareDiluted": {
                2020: 3.28, 2021: 5.61, 2022: 6.11, 2023: 6.13, 2024: 6.08,
            },
            "Assets": {
                2020: 323_888_000_000, 2021: 351_002_000_000,
                2022: 352_755_000_000, 2023: 352_583_000_000,
                2024: 364_980_000_000,
            },
            "AssetsCurrent": {
                2020: 143_713_000_000, 2021: 134_836_000_000,
                2022: 135_405_000_000, 2023: 143_566_000_000,
                2024: 152_987_000_000,
            },
            "Liabilities": {
                2020: 258_549_000_000, 2021: 287_912_000_000,
                2022: 302_083_000_000, 2023: 290_437_000_000,
                2024: 308_030_000_000,
            },
            "LiabilitiesCurrent": {
                2020: 105_392_000_000, 2021: 125_481_000_000,
                2022: 153_982_000_000, 2023: 145_308_000_000,
                2024: 152_456_000_000,
            },
            "StockholdersEquity": {
                2020: 65_339_000_000, 2021: 63_090_000_000,
                2022: 50_672_000_000, 2023: 62_146_000_000,
                2024: 56_950_000_000,
            },
            "CashAndCashEquivalentsAtCarryingValue": {
                2020: 38_016_000_000, 2021: 34_940_000_000,
                2022: 23_646_000_000, 2023: 29_965_000_000,
                2024: 31_770_000_000,
            },
            "LongTermDebtNoncurrent": {
                2020: 98_667_000_000, 2021: 109_106_000_000,
                2022: 98_959_000_000, 2023: 95_281_000_000,
                2024: 87_690_000_000,
            },
            "NetCashProvidedByUsedInOperatingActivities": {
                2020: 80_674_000_000, 2021: 104_038_000_000,
                2022: 122_151_000_000, 2023: 110_543_000_000,
                2024: 118_245_000_000,
            },
            "NetCashProvidedByUsedInInvestingActivities": {
                2020: -4_289_000_000, 2021: -14_545_000_000,
                2022: -22_354_000_000, 2023: 3_705_000_000,
                2024: -2_935_000_000,
            },
            "NetCashProvidedByUsedInFinancingActivities": {
                2020: -86_820_000_000, 2021: -93_353_000_000,
                2022: -110_749_000_000, 2023: -108_488_000_000,
                2024: -121_983_000_000,
            },
            "PaymentsToAcquirePropertyPlantAndEquipment": {
                2020: 7_309_000_000, 2021: 11_085_000_000,
                2022: 10_708_000_000, 2023: 10_959_000_000,
                2024: 9_450_000_000,
            },
        },
        "risks_filename": "sample_aapl_risks.txt",
    },

    "msft": {
        "meta": {
            "ticker": "MSFT", "cik": 789019,
            "company_name": "Microsoft Corporation",
            "form": "10-K", "fiscal_year": 2024,
            "fiscal_year_end": "0630",
            "filing": {
                "accession_number": "0001564590-24-000456",
                "form": "10-K",
                "filing_date": "2024-07-30",
                "report_date": "2024-06-30",
                "primary_document": "msft-20240630.htm",
                "primary_doc_description": "10-K (Annual report)",
                "is_xbrl": True,
            },
        },
        "concepts": {
            "Revenues": {
                2020: 143_015_000_000, 2021: 168_088_000_000,
                2022: 198_270_000_000, 2023: 211_915_000_000,
                2024: 245_122_000_000,
            },
            "CostOfRevenue": {
                2020: 46_078_000_000, 2021: 52_232_000_000,
                2022: 62_650_000_000, 2023: 65_863_000_000,
                2024: 74_114_000_000,
            },
            "GrossProfit": {
                2020: 96_937_000_000, 2021: 115_856_000_000,
                2022: 135_620_000_000, 2023: 146_052_000_000,
                2024: 171_008_000_000,
            },
            "OperatingExpenses": {
                2020: 43_978_000_000, 2021: 45_940_000_000,
                2022: 52_237_000_000, 2023: 57_529_000_000,
                2024: 61_472_000_000,
            },
            "OperatingIncomeLoss": {
                2020: 52_959_000_000, 2021: 69_916_000_000,
                2022: 83_383_000_000, 2023: 88_523_000_000,
                2024: 109_536_000_000,
            },
            "NetIncomeLoss": {
                2020: 44_281_000_000, 2021: 61_271_000_000,
                2022: 72_738_000_000, 2023: 72_361_000_000,
                2024: 88_136_000_000,
            },
            "EarningsPerShareBasic": {
                2020: 5.82, 2021: 8.12, 2022: 9.70, 2023: 9.72, 2024: 11.86,
            },
            "EarningsPerShareDiluted": {
                2020: 5.76, 2021: 8.05, 2022: 9.65, 2023: 9.68, 2024: 11.80,
            },
            "Assets": {
                2020: 301_311_000_000, 2021: 333_779_000_000,
                2022: 364_840_000_000, 2023: 411_976_000_000,
                2024: 512_163_000_000,
            },
            "AssetsCurrent": {
                2020: 181_915_000_000, 2021: 184_406_000_000,
                2022: 169_684_000_000, 2023: 184_257_000_000,
                2024: 159_734_000_000,
            },
            "Liabilities": {
                2020: 183_007_000_000, 2021: 191_791_000_000,
                2022: 198_298_000_000, 2023: 205_753_000_000,
                2024: 243_686_000_000,
            },
            "LiabilitiesCurrent": {
                2020: 72_310_000_000, 2021: 88_657_000_000,
                2022: 95_082_000_000, 2023: 104_149_000_000,
                2024: 125_286_000_000,
            },
            "StockholdersEquity": {
                2020: 118_304_000_000, 2021: 141_988_000_000,
                2022: 166_542_000_000, 2023: 206_223_000_000,
                2024: 268_477_000_000,
            },
            "CashAndCashEquivalentsAtCarryingValue": {
                2020: 13_576_000_000, 2021: 14_224_000_000,
                2022: 13_931_000_000, 2023: 34_704_000_000,
                2024: 18_315_000_000,
            },
            "LongTermDebtNoncurrent": {
                2020: 59_578_000_000, 2021: 50_074_000_000,
                2022: 47_032_000_000, 2023: 41_990_000_000,
                2024: 42_688_000_000,
            },
            "NetCashProvidedByUsedInOperatingActivities": {
                2020: 60_675_000_000, 2021: 76_740_000_000,
                2022: 89_035_000_000, 2023: 87_582_000_000,
                2024: 118_548_000_000,
            },
            "NetCashProvidedByUsedInInvestingActivities": {
                2020: -12_223_000_000, 2021: -27_577_000_000,
                2022: -30_311_000_000, 2023: -22_680_000_000,
                2024: -96_970_000_000,
            },
            "NetCashProvidedByUsedInFinancingActivities": {
                2020: -46_031_000_000, 2021: -48_486_000_000,
                2022: -58_876_000_000, 2023: -43_935_000_000,
                2024: -37_757_000_000,
            },
            "PaymentsToAcquirePropertyPlantAndEquipment": {
                2020: 15_441_000_000, 2021: 20_622_000_000,
                2022: 23_886_000_000, 2023: 28_107_000_000,
                2024: 44_477_000_000,
            },
        },
        "risks_filename": "sample_msft_risks.txt",
    },

    "ko": {
        "meta": {
            "ticker": "KO", "cik": 21344,
            "company_name": "The Coca-Cola Company",
            "form": "10-K", "fiscal_year": 2024,
            "fiscal_year_end": "1231",
            "filing": {
                "accession_number": "0000021344-24-000789",
                "form": "10-K",
                "filing_date": "2025-02-20",
                "report_date": "2024-12-31",
                "primary_document": "ko-20241231.htm",
                "primary_doc_description": "10-K (Annual report)",
                "is_xbrl": True,
            },
        },
        "concepts": {
            "Revenues": {
                2020: 33_014_000_000, 2021: 38_655_000_000,
                2022: 43_004_000_000, 2023: 45_754_000_000,
                2024: 47_061_000_000,
            },
            "CostOfRevenue": {
                2020: 13_433_000_000, 2021: 15_357_000_000,
                2022: 18_000_000_000, 2023: 18_520_000_000,
                2024: 18_028_000_000,
            },
            "GrossProfit": {
                2020: 19_581_000_000, 2021: 23_298_000_000,
                2022: 25_004_000_000, 2023: 27_234_000_000,
                2024: 29_033_000_000,
            },
            "OperatingExpenses": {
                2020: 9_731_000_000, 2021: 12_144_000_000,
                2022: 12_880_000_000, 2023: 13_972_000_000,
                2024: 14_682_000_000,
            },
            "OperatingIncomeLoss": {
                2020: 9_708_000_000, 2021: 10_308_000_000,
                2022: 10_909_000_000, 2023: 11_311_000_000,
                2024: 14_351_000_000,
            },
            "NetIncomeLoss": {
                2020: 7_747_000_000, 2021: 9_771_000_000,
                2022: 9_542_000_000, 2023: 10_714_000_000,
                2024: 10_631_000_000,
            },
            "EarningsPerShareBasic": {
                2020: 1.80, 2021: 2.26, 2022: 2.20, 2023: 2.48, 2024: 2.47,
            },
            "EarningsPerShareDiluted": {
                2020: 1.79, 2021: 2.25, 2022: 2.19, 2023: 2.47, 2024: 2.46,
            },
            "Assets": {
                2020: 87_296_000_000, 2021: 94_354_000_000,
                2022: 92_763_000_000, 2023: 97_703_000_000,
                2024: 102_456_000_000,
            },
            "AssetsCurrent": {
                2020: 19_240_000_000, 2021: 22_545_000_000,
                2022: 22_591_000_000, 2023: 25_174_000_000,
                2024: 26_854_000_000,
            },
            "Liabilities": {
                2020: 66_012_000_000, 2021: 69_494_000_000,
                2022: 66_938_000_000, 2023: 71_018_000_000,
                2024: 75_188_000_000,
            },
            "LiabilitiesCurrent": {
                2020: 14_601_000_000, 2021: 19_950_000_000,
                2022: 15_576_000_000, 2023: 23_571_000_000,
                2024: 24_847_000_000,
            },
            "StockholdersEquity": {
                2020: 19_299_000_000, 2021: 22_999_000_000,
                2022: 24_105_000_000, 2023: 25_941_000_000,
                2024: 26_240_000_000,
            },
            "CashAndCashEquivalentsAtCarryingValue": {
                2020: 6_795_000_000, 2021: 9_684_000_000,
                2022: 9_519_000_000, 2023: 9_366_000_000,
                2024: 10_842_000_000,
            },
            "LongTermDebtNoncurrent": {
                2020: 40_125_000_000, 2021: 38_116_000_000,
                2022: 36_377_000_000, 2023: 35_547_000_000,
                2024: 36_688_000_000,
            },
            "NetCashProvidedByUsedInOperatingActivities": {
                2020: 9_844_000_000, 2021: 12_625_000_000,
                2022: 11_018_000_000, 2023: 11_599_000_000,
                2024: 12_502_000_000,
            },
            "NetCashProvidedByUsedInInvestingActivities": {
                2020: -1_245_000_000, 2021: -2_765_000_000,
                2022: -1_805_000_000, 2023: -2_139_000_000,
                2024: -1_834_000_000,
            },
            "NetCashProvidedByUsedInFinancingActivities": {
                2020: -8_590_000_000, 2021: -8_652_000_000,
                2022: -10_249_000_000, 2023: -10_127_000_000,
                2024: -8_955_000_000,
            },
            "PaymentsToAcquirePropertyPlantAndEquipment": {
                2020: 1_177_000_000, 2021: 1_367_000_000,
                2022: 1_484_000_000, 2023: 1_852_000_000,
                2024: 2_152_000_000,
            },
        },
        "risks_filename": "sample_ko_risks.txt",
    },
}


def _build_facts(meta: dict, concepts: dict) -> dict:
    """Wrap a year->value table into the EDGAR companyfacts JSON shape."""
    us_gaap: dict[str, dict] = {}
    for tag, year_map in concepts.items():
        unit = "USD/shares" if tag.startswith("EarningsPerShare") else "USD"
        entries = []
        for year, value in sorted(year_map.items()):
            # Use the published filing's accession + filed date for the year
            # in question. We use the meta's filing for the latest year and
            # synthesise prior years' filing dates to look plausible.
            filed = f"{year + 1:04d}-{int(meta['fiscal_year_end'][:2]):02d}-15"
            end = f"{year:04d}-{int(meta['fiscal_year_end'][:2]):02d}-{int(meta['fiscal_year_end'][2:]):02d}"
            entries.append({
                "start": f"{year - 1:04d}-{int(meta['fiscal_year_end'][:2]):02d}-{int(meta['fiscal_year_end'][2:]):02d}",
                "end": end,
                "val": value,
                "accn": meta["filing"]["accession_number"],
                "fy": year,
                "fp": "FY",
                "form": "10-K",
                "filed": filed,
            })
        us_gaap[tag] = {
            "label": tag,
            "description": f"{tag} (synthetic sample)",
            "units": {unit: entries},
        }
    return {
        "cik": meta["cik"],
        "entityName": meta["company_name"],
        "facts": {
            "us-gaap": us_gaap,
        },
    }


def main() -> int:
    for sid, sample in SAMPLES.items():
        meta = sample["meta"]
        facts = _build_facts(meta, sample["concepts"])

        # Round-trip check: parse the synthetic facts and verify we get
        # five fiscal years of data on the spine concept.
        history = parse_company_facts(facts, ticker=meta["ticker"], n_years=5)
        if len(history.years) != 5:
            raise RuntimeError(
                f"{sid}: expected 5 years of history, got {len(history.years)}"
            )

        # Save
        facts_path = HERE / f"sample_{sid}_facts.json"
        meta_path  = HERE / f"sample_{sid}_meta.json"
        risks_path = HERE / sample["risks_filename"]

        facts_path.write_text(json.dumps(facts), encoding="utf-8")
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        # Risks file is hand-authored; create only if absent (we don't
        # overwrite the user's prose).
        if not risks_path.exists():
            risks_path.write_text(_default_risk_text(meta["company_name"]),
                                  encoding="utf-8")

        print(f"OK  {sid}  years={len(history.years)}  "
              f"risks_path={risks_path.name}{' (NEW)' if risks_path.stat().st_size < 200 else ''}")
    return 0


def _default_risk_text(company_name: str) -> str:
    """Synthetic but realistic-looking Risk Factors text. The point is
    that the parser can split it into paragraphs and the AI can pick
    the most material ones; it is NOT a copy of the actual filing."""
    return (
        f"Item 1A. Risk Factors\n\n"
        f"You should carefully consider the risks and uncertainties described "
        f"below, together with all of the other information in this Annual "
        f"Report on Form 10-K, including our consolidated financial statements "
        f"and the related notes thereto. The risks and uncertainties described "
        f"below are not the only ones we face. Additional risks and "
        f"uncertainties not currently known to us, or that we currently deem "
        f"to be immaterial, also may materially adversely affect us.\n\n"
        + "\n\n".join(_RISK_PARAGRAPHS)
    )


# A handful of plausible risk paragraphs; the deterministic ranker uses
# paragraph length, the LLM uses lead-sentence specificity.
_RISK_PARAGRAPHS = [
    "Macroeconomic conditions could adversely affect demand for our products and services. A weakening of consumer spending, persistent inflation, foreign exchange volatility, and recessionary pressures in our key markets have historically reduced unit volumes, compressed gross margin, and pressured operating cash flow. We expect these dynamics to continue in fiscal 2025 and beyond.",
    "Our results depend on the timely development and successful commercialisation of new products. Our research and development pipeline is concentrated in a small number of platform initiatives, and a delay or quality problem in any one of them could materially impact net revenue and gross profit in the period of release.",
    "We rely on a small number of contract manufacturers and component suppliers concentrated in East Asia. Geopolitical tension, trade restrictions, semiconductor supply constraints, freight and logistics disruptions, or labour disputes at these manufacturing partners could disrupt our ability to ship products to customers on schedule.",
    "We are subject to extensive and evolving privacy and data protection regulations across the United States, the European Union, the United Kingdom, China and other jurisdictions. New laws and regulatory enforcement actions could impose substantial additional compliance costs, restrict our ability to offer certain services, and expose us to fines, injunctions, and reputational damage.",
    "Cybersecurity incidents and unauthorised access to our networks, systems, or customer data could result in business interruption, intellectual-property loss, regulatory penalties, and litigation. We have invested heavily in detection and response, but the threat landscape continues to evolve faster than industry-wide controls.",
    "We face significant and intensifying competition across all of our segments. Competitors may consolidate, integrate vertically, undercut our pricing, or release functionally similar products faster than we can update ours, which could erode our market share and pricing power.",
    "A material portion of our revenue is generated outside the United States, including in regions exposed to political instability, currency controls, sanctions regimes, and changing tax law. Adverse developments in any of these regions could reduce reported revenue and complicate cash repatriation.",
    "We depend on a relatively small number of large channel partners and distributors for a significant share of our sales. The loss of one or more of these partners, or a deterioration in their financial condition, would have a material adverse effect on our quarterly results.",
    "We are subject to litigation and regulatory inquiries in the ordinary course of business. The outcome of pending matters cannot be predicted with certainty, and adverse rulings or settlements could exceed established reserves and affect future liquidity.",
    "Our brand and reputation are valuable assets. Negative publicity arising from product quality issues, social media campaigns, environmental concerns, or controversies surrounding our business practices could weaken consumer trust and reduce demand for our products.",
    "Climate change and the transition to a lower-carbon economy could increase our operating costs through carbon pricing, energy levies, and physical disruption to our facilities. We have committed to net-zero greenhouse-gas targets, and failure to meet them could harm our reputation with investors and customers.",
    "We rely on the recruitment and retention of highly skilled engineering, design, and operations personnel. The market for talent in these disciplines remains tight, and a sustained increase in compensation or attrition could pressure margins.",
    "Our financial performance depends on the continued operation of complex information systems. A material outage in our enterprise resource planning or order-management systems would impair our ability to invoice customers, manage inventory, and report financial results on a timely basis.",
    "We have material indebtedness with covenants that restrict our operating and financing flexibility. A downgrade in our credit rating, an increase in benchmark interest rates, or breach of a covenant could constrain our ability to refinance or to pursue strategic transactions.",
    "Tax law changes, transfer-pricing audits, and the introduction of new minimum-tax frameworks (including the OECD Pillar Two regime) could materially increase our effective tax rate and affect deferred tax positions.",
]


if __name__ == "__main__":
    raise SystemExit(main())
