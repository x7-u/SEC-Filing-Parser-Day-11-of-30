"""Day 11. SEC EDGAR API client.

The SEC publishes a free, no-auth, JSON + HTML API for every filing
ever filed. Rules:
  - Mandatory User-Agent header that includes a real contact email.
  - 10 requests / second hard cap (429 on excess).
  - All endpoints documented at https://www.sec.gov/about/edgar-data-uses.

We hit five endpoints:

  1. company_tickers.json       ticker -> CIK mapping
  2. submissions/CIK*.json      filings list for a CIK
  3. companyfacts/CIK*.json     XBRL company facts (every reported number)
  4. companyconcept/CIK*/...    individual XBRL concept (only used for fallbacks)
  5. Archives/edgar/data/...    raw 10-K / 10-Q HTML

Every fetch is rate limited and locally cached so a re-run hits zero
network. The cache key is a SHA-1 of the URL; cached files live in
``outputs/edgar_cache/<sha>.{json,html}`` and never expire (the SEC
makes filings immutable, so this is safe).
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests

log = logging.getLogger(__name__)

HERE = Path(__file__).resolve().parent
DEFAULT_CACHE_DIR = HERE / "outputs" / "edgar_cache"

# SEC requires a real-looking UA. We pull a contact from env if present;
# falls back to a generic line that still meets the SEC's "identifiable"
# guidance. The user can override via DAY11_EDGAR_UA.
import os

DEFAULT_UA = os.getenv(
    "DAY11_EDGAR_UA",
    "30-day-finance-portfolio (research-prototype@example.com)",
)

BASE_TICKERS  = "https://www.sec.gov/files/company_tickers.json"
BASE_SUBS     = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
BASE_FACTS    = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
BASE_CONCEPT  = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/{taxonomy}/{tag}.json"
BASE_ARCHIVE  = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_clean}/{primary_doc}"


class EdgarError(RuntimeError):
    """Raised on a hard failure that the caller should surface."""


@dataclass
class FilingSummary:
    """One row from the submissions index."""
    accession_number: str           # e.g. "0000320193-24-000123"
    form: str                       # "10-K" / "10-Q"
    filing_date: str                # ISO date
    report_date: str                # ISO date the report covers
    primary_document: str           # filename of the main HTML
    primary_doc_description: str    # human-readable form description
    is_xbrl: bool

    def accession_clean(self) -> str:
        return self.accession_number.replace("-", "")


@dataclass
class CompanyMeta:
    cik: int
    ticker: str
    name: str
    sic: str | None
    sic_description: str | None
    fiscal_year_end: str | None     # MMDD
    state: str | None


@dataclass
class CompanyDossier:
    meta: CompanyMeta
    filings: list[FilingSummary] = field(default_factory=list)


# ----------------------------------------------------------------------
# Rate limiter
# ----------------------------------------------------------------------

class _RateLimiter:
    """Token-bucket-ish: never more than ``rps`` requests per second."""

    def __init__(self, rps: float = 8.0) -> None:
        self.min_gap = 1.0 / rps
        self._lock = threading.Lock()
        self._last = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            wait = self._last + self.min_gap - now
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()


# ----------------------------------------------------------------------
# Client
# ----------------------------------------------------------------------

@dataclass
class EdgarClient:
    user_agent: str = DEFAULT_UA
    cache_dir: Path = field(default_factory=lambda: DEFAULT_CACHE_DIR)
    rps: float = 8.0
    timeout: float = 20.0

    def __post_init__(self) -> None:
        self._sess = requests.Session()
        self._sess.headers.update({
            "User-Agent": self.user_agent,
            "Accept-Encoding": "gzip, deflate",
        })
        self._limiter = _RateLimiter(self.rps)
        self.cache_dir = Path(self.cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._ticker_index: dict | None = None

    # ---- Low-level fetch with cache + retry --------------------------

    def _cache_path(self, url: str, suffix: str) -> Path:
        h = hashlib.sha1(url.encode("utf-8")).hexdigest()[:24]
        return self.cache_dir / f"{h}{suffix}"

    def _fetch(self, url: str, suffix: str, *, max_retries: int = 3) -> bytes:
        """Cached, rate-limited GET. Raises EdgarError on permanent failure."""
        cache = self._cache_path(url, suffix)
        if cache.is_file():
            return cache.read_bytes()
        last_exc: Exception | None = None
        for attempt in range(max_retries + 1):
            self._limiter.wait()
            try:
                resp = self._sess.get(url, timeout=self.timeout)
            except requests.RequestException as e:
                last_exc = e
                if attempt < max_retries:
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                raise EdgarError(f"Network error fetching {url}: {e}") from e

            if resp.status_code == 200:
                cache.write_bytes(resp.content)
                return resp.content
            if resp.status_code == 429:
                # SEC rate limit. Back off harder.
                if attempt < max_retries:
                    time.sleep(2.0 * (2 ** attempt))
                    continue
                raise EdgarError(f"Rate limited by EDGAR after {max_retries + 1} retries: {url}")
            if resp.status_code == 404:
                raise EdgarError(f"Not found at EDGAR: {url}")
            if attempt < max_retries:
                time.sleep(0.5 * (2 ** attempt))
                continue
            raise EdgarError(
                f"EDGAR returned {resp.status_code} for {url}: {resp.text[:200]}"
            )
        raise EdgarError(f"Unreachable retry path for {url}") from last_exc

    def _fetch_json(self, url: str) -> dict:
        raw = self._fetch(url, ".json")
        return json.loads(raw.decode("utf-8"))

    def _fetch_html(self, url: str) -> str:
        raw = self._fetch(url, ".html")
        # Filings can be served as utf-8, latin-1, or sometimes cp1252.
        for enc in ("utf-8", "cp1252", "latin-1"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", errors="replace")

    # ---- High-level methods ------------------------------------------

    def ticker_to_cik(self, ticker: str) -> int:
        """Resolve a ticker (or company name) to its CIK number.

        SEC's company_tickers.json is keyed by an arbitrary index;
        the values carry {cik_str, ticker, title}. We build an in-memory
        ticker -> CIK index on first call.

        Handles share classes by stripping common suffixes
        (GOOGL/GOOG, BRK.A/BRK.B). If the ticker is ambiguous we return
        the first match.
        """
        ticker = (ticker or "").strip().upper()
        if not ticker:
            raise EdgarError("Ticker is empty")

        if self._ticker_index is None:
            data = self._fetch_json(BASE_TICKERS)
            idx: dict[str, int] = {}
            names: dict[str, int] = {}
            for row in data.values():
                t = str(row.get("ticker", "")).upper()
                cik = int(row.get("cik_str", 0))
                title = str(row.get("title", "")).upper()
                if t and cik and t not in idx:
                    idx[t] = cik
                if title and cik and title not in names:
                    names[title] = cik
            self._ticker_index = {"by_ticker": idx, "by_name": names}

        idx = self._ticker_index["by_ticker"]
        if ticker in idx:
            return idx[ticker]
        # Strip share-class suffixes
        bare = re.sub(r"[\.\-/][A-Z]$", "", ticker)
        if bare in idx:
            return idx[bare]
        # Try a fuzzy company-name match
        names = self._ticker_index["by_name"]
        if ticker in names:
            return names[ticker]
        for name, cik in names.items():
            if ticker in name:
                return cik
        raise EdgarError(f"Ticker {ticker!r} not found in EDGAR.")

    def company_meta(self, cik: int) -> CompanyMeta:
        data = self._fetch_json(BASE_SUBS.format(cik=cik))
        return CompanyMeta(
            cik=cik,
            ticker=str(data.get("tickers", [""])[0]) if data.get("tickers") else "",
            name=str(data.get("name", "Unknown")),
            sic=str(data.get("sic", "") or "") or None,
            sic_description=str(data.get("sicDescription", "") or "") or None,
            fiscal_year_end=str(data.get("fiscalYearEnd", "") or "") or None,
            state=str(data.get("stateOfIncorporation", "") or "") or None,
        )

    def list_filings(
        self,
        cik: int,
        *,
        forms: tuple[str, ...] = ("10-K", "10-Q"),
        limit: int = 20,
    ) -> list[FilingSummary]:
        """Most recent filings for the given CIK, filtered to ``forms``."""
        data = self._fetch_json(BASE_SUBS.format(cik=cik))
        recent = data.get("filings", {}).get("recent", {})
        accs = recent.get("accessionNumber", []) or []
        forms_l = recent.get("form", []) or []
        dates = recent.get("filingDate", []) or []
        rdates = recent.get("reportDate", []) or []
        primary = recent.get("primaryDocument", []) or []
        descs = recent.get("primaryDocDescription", []) or []
        is_xbrl_arr = recent.get("isXBRL", []) or []

        out: list[FilingSummary] = []
        for i, acc in enumerate(accs):
            f = forms_l[i] if i < len(forms_l) else ""
            if f not in forms:
                continue
            out.append(FilingSummary(
                accession_number=str(acc),
                form=str(f),
                filing_date=str(dates[i]) if i < len(dates) else "",
                report_date=str(rdates[i]) if i < len(rdates) else "",
                primary_document=str(primary[i]) if i < len(primary) else "",
                primary_doc_description=str(descs[i]) if i < len(descs) else "",
                is_xbrl=bool(is_xbrl_arr[i]) if i < len(is_xbrl_arr) else False,
            ))
            if len(out) >= limit:
                break
        return out

    def company_facts(self, cik: int) -> dict:
        """Full XBRL company facts JSON. Multi-year data, all reported tags."""
        return self._fetch_json(BASE_FACTS.format(cik=cik))

    def fetch_filing_html(self, cik: int, filing: FilingSummary) -> str:
        """Download the primary HTML document of a filing."""
        url = BASE_ARCHIVE.format(
            cik=cik, acc_clean=filing.accession_clean(),
            primary_doc=filing.primary_document,
        )
        return self._fetch_html(url)

    def lookup(self, ticker_or_cik: str) -> CompanyDossier:
        """One-shot lookup: ticker / CIK -> meta + recent filings."""
        s = (ticker_or_cik or "").strip()
        if not s:
            raise EdgarError("Empty ticker or CIK.")
        if s.isdigit():
            cik = int(s)
        else:
            cik = self.ticker_to_cik(s)
        meta = self.company_meta(cik)
        filings = self.list_filings(cik)
        return CompanyDossier(meta=meta, filings=filings)
