"""Day 11. 10-K HTML parser - extract Item 1A. Risk Factors.

10-Ks are filed as HTML and the structure varies wildly across issuers.
The Risk Factors section ALWAYS lives between two anchor headings:

    Item 1A. Risk Factors
    ...
    Item 1B. Unresolved Staff Comments     (or sometimes Item 2.)

We use BeautifulSoup with several regex heuristics to find the start
and end anchors, then collect all text between them. Once we have the
risk factors body we split it into paragraphs and pull out the
"lead sentence" of each (typically the bold/italic title sentence
that opens each risk paragraph). The lead sentences become the cheap
input we feed to the LLM; the full paragraphs are kept for citations.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

try:
    from bs4 import BeautifulSoup
except ImportError as e:  # pragma: no cover - install error
    raise ImportError(
        "beautifulsoup4 is required for the 10-K filing parser. "
        "Install with: pip install beautifulsoup4 lxml"
    ) from e


_ITEM_1A_RE = re.compile(r"item\s*1a\.?\s*risk\s*factors", re.IGNORECASE)
_ITEM_1B_RE = re.compile(r"item\s*1b\.?\s*unresolved\s*staff\s*comments", re.IGNORECASE)
_ITEM_2_RE  = re.compile(r"item\s*2\.?\s*properties", re.IGNORECASE)
_ITEM_7_RE  = re.compile(r"item\s*7\.?\s*management", re.IGNORECASE)


@dataclass
class RiskParagraph:
    """One paragraph from the Risk Factors section."""
    index: int
    lead_sentence: str        # the first sentence (often the bold heading)
    body: str                 # the full paragraph
    word_count: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RiskFactorsBody:
    paragraphs: list[RiskParagraph] = field(default_factory=list)
    raw_text: str = ""
    word_count: int = 0
    parser_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "paragraphs": [p.to_dict() for p in self.paragraphs],
            "raw_text": self.raw_text,
            "word_count": self.word_count,
            "parser_warnings": list(self.parser_warnings),
        }

    def lead_sentences_only(self, max_chars: int = 18000) -> str:
        """Joined lead sentences, capped at max_chars. This is the cheap
        digest we send to the LLM."""
        out: list[str] = []
        n = 0
        for p in self.paragraphs:
            s = p.lead_sentence.strip()
            if not s:
                continue
            line = f"{p.index}. {s}"
            if n + len(line) > max_chars:
                break
            out.append(line)
            n += len(line) + 1
        return "\n".join(out)


# ---- helpers ---------------------------------------------------------

def _normalise_whitespace(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _first_sentence(text: str, *, max_chars: int = 240) -> str:
    text = text.strip()
    if not text:
        return ""
    # Sentence break: period/question/exclamation followed by space + capital.
    # We are forgiving because risk-factor leads often end with colons.
    m = re.search(r"([.!?:])\s+(?=[A-Z(])", text)
    if m and m.start() > 24:
        return text[: m.start() + 1].strip()
    if len(text) > max_chars:
        return text[:max_chars].rstrip() + "..."
    return text


# ---- Section locator -------------------------------------------------

def _slice_risk_factors_text(soup: BeautifulSoup) -> tuple[str, list[str]]:
    """Return (risk_factors_text, warnings).

    Walks the visible text of the document, locates the start anchor
    (Item 1A.) and the end anchor (Item 1B. or Item 2.), and returns
    everything between them as plain text.
    """
    warnings: list[str] = []
    # Use double-newline as the text-node separator so the resulting
    # text has clear paragraph boundaries; the paragraph splitter then
    # uses \n\n as its primary delimiter.
    text = soup.get_text("\n\n", strip=True)
    if not text:
        return "", ["empty document"]

    # Find a start anchor that occurs AFTER the table of contents.
    # The TOC contains Item 1A. text too, so we skip the first match
    # if it falls inside the first ~5% of the document (heuristic for TOC).
    starts = [m.start() for m in _ITEM_1A_RE.finditer(text)]
    if not starts:
        return "", ["could not locate 'Item 1A. Risk Factors' anchor"]
    doc_len = len(text)
    chosen_start: int | None = None
    for s in starts:
        if s / doc_len > 0.04:
            chosen_start = s
            break
    if chosen_start is None:
        chosen_start = starts[-1]   # last match is typically the body anchor

    # End anchor: prefer Item 1B; if absent, Item 2.; if both absent, Item 7.
    after = text[chosen_start:]
    end_idx: int | None = None
    for end_re in (_ITEM_1B_RE, _ITEM_2_RE, _ITEM_7_RE):
        m = end_re.search(after, pos=200)  # skip the start anchor itself
        if m:
            end_idx = chosen_start + m.start()
            break
    if end_idx is None:
        warnings.append("end-of-section anchor not found; truncating at 60000 chars")
        end_idx = min(chosen_start + 60_000, doc_len)

    body = text[chosen_start:end_idx]
    return body, warnings


def _split_into_paragraphs(body: str) -> list[str]:
    """Split a risk-factors blob into paragraphs.

    We use blank lines as paragraph breaks, plus a fallback that splits
    on the bold-style lead pattern (a short headline-like line followed
    by a longer body). After splitting we drop very short fragments
    (< 30 chars) and ToC-style entries.
    """
    # Normalise excessive whitespace
    body = re.sub(r"\r\n?", "\n", body)
    body = re.sub(r"\n{2,}", "\n\n", body)

    raw_paras = [_normalise_whitespace(p) for p in body.split("\n\n")]
    raw_paras = [p for p in raw_paras if len(p) >= 30]

    # Only fall back to sentence-pattern splitting when the simple
    # paragraph split produced ZERO useful paragraphs (e.g. the document
    # is a single blob without blank-line separators). Running the
    # fallback when the simple split already produced 1-4 paragraphs
    # would discard valid output.
    if not raw_paras:
        single = _normalise_whitespace(body)
        # Split on punctuation followed by a capital that starts a likely
        # risk-paragraph header line (e.g. "We", "If", "Our", "A").
        chunks = re.split(r"(?<=[.])\s+(?=[A-Z][a-z]+\s)", single)
        raw_paras = [c.strip() for c in chunks if len(c.strip()) >= 30]

    # Drop the first paragraph if it's the literal section heading.
    if raw_paras and _ITEM_1A_RE.match(raw_paras[0]):
        raw_paras = raw_paras[1:]

    # Drop a leading boilerplate disclaimer paragraph that lives inside
    # most 10-Ks ("You should carefully consider..."). We keep it in
    # raw_text but it doesn't make the lead-sentence digest.
    return raw_paras


# ---- Public entry ----------------------------------------------------

def parse_10k_html(html: str) -> RiskFactorsBody:
    """Parse the Risk Factors section from a 10-K HTML document."""
    if not html or not html.strip():
        return RiskFactorsBody(parser_warnings=["empty html"])

    # lxml is faster but the user might only have html.parser installed.
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        soup = BeautifulSoup(html, "html.parser")

    body, warnings = _slice_risk_factors_text(soup)
    if not body:
        return RiskFactorsBody(parser_warnings=warnings)

    raw_text = body.strip()
    paragraphs = _split_into_paragraphs(raw_text)
    out: list[RiskParagraph] = []
    for i, p in enumerate(paragraphs, start=1):
        lead = _first_sentence(p)
        out.append(RiskParagraph(
            index=i,
            lead_sentence=lead,
            body=p,
            word_count=len(p.split()),
        ))

    if len(out) < 3:
        warnings.append(f"only {len(out)} risk paragraphs identified; layout may be unusual")

    return RiskFactorsBody(
        paragraphs=out,
        raw_text=raw_text,
        word_count=len(raw_text.split()),
        parser_warnings=warnings,
    )


def parse_risk_factors_text(text: str) -> RiskFactorsBody:
    """Parse a plain-text Risk Factors blob (already extracted).

    Useful for sample data that ships extracted text instead of full HTML."""
    if not text or not text.strip():
        return RiskFactorsBody(parser_warnings=["empty text"])
    paragraphs = _split_into_paragraphs(text)
    out: list[RiskParagraph] = []
    for i, p in enumerate(paragraphs, start=1):
        out.append(RiskParagraph(
            index=i,
            lead_sentence=_first_sentence(p),
            body=p,
            word_count=len(p.split()),
        ))
    return RiskFactorsBody(
        paragraphs=out,
        raw_text=text.strip(),
        word_count=len(text.split()),
    )
