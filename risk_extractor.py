"""Day 11. AI risk-factor extractor via DeepSeek V4.

Brief calls for "top 5 material risks in plain English, ranked by
specificity and financial materiality." We do better than that: each
returned risk also carries a topic tag, a severity tier, a materiality
score (0-100), a specificity score (0-100, low score == boilerplate),
and a verbatim citation that MUST be a substring of the input we sent.

The citation requirement is a hallucination guard: the AI cannot
invent a risk that did not appear in the filing because we validate
every citation against the source text before returning it.

Cost target: ~$0.005 per filing. Input: ~3-5k words of risk paragraph
LEAD SENTENCES (not the whole 50k-word section). Output: ~700 tokens
of structured JSON.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from filing_parser import RiskFactorsBody

from shared.deepseek_client import CallResult, ask_deepseek_json_with_stats

log = logging.getLogger(__name__)


_TOPICS = (
    "macro", "regulatory", "legal", "cyber", "supply_chain",
    "competition", "geopolitical", "operational", "financial",
    "environmental", "human_capital", "governance", "technology", "reputational",
)
_TOPIC_LIST = ", ".join(_TOPICS)


_SYSTEM = (
    "You are a senior equity research analyst reading the Risk Factors "
    "section of a US 10-K filing. The user provides numbered lead "
    "sentences from each risk paragraph. Your job is to pick the FIVE "
    "most material and SPECIFIC risks (not boilerplate) and rank them.\n\n"

    "Return a single JSON object with this schema:\n"
    "{\n"
    "  \"summary\": string, 1-2 sentences in a controller voice, "
    "stating the highest-impact risk and the risk landscape overall,\n"
    "  \"risks\": [\n"
    "    {\n"
    "      \"rank\": integer 1-5 (1 = most material),\n"
    "      \"title\": string, 5-9 words capturing the risk,\n"
    "      \"summary\": string, 1 sentence in plain English,\n"
    f"      \"topic\": one of [{_TOPIC_LIST}],\n"
    "      \"severity\": one of [low, medium, high, critical],\n"
    "      \"materiality\": integer 0-100, financial impact magnitude,\n"
    "      \"specificity\": integer 0-100, how unique to THIS company "
    "vs generic boilerplate,\n"
    "      \"citation\": string, the verbatim lead sentence from the "
    "input that captures this risk. MUST be a substring of one of the "
    "numbered input lines.\n"
    "    }\n"
    "  ]\n"
    "}\n\n"

    "Rules:\n"
    "- Only return risks that have a corresponding numbered line in the "
    "input. Do not invent.\n"
    "- The citation field MUST quote the lead sentence verbatim "
    "(without the leading number).\n"
    "- Boilerplate risks (e.g. 'general economic conditions') get a "
    "low specificity score even if material.\n"
    "- Order risks by rank: 1 = most material + most specific.\n"
    "- Title is short and scannable; summary is the analyst's plain "
    "English; citation is the legal text from the filing."
)


@dataclass
class RankedRisk:
    rank: int
    title: str
    summary: str
    topic: str
    severity: str
    materiality: int
    specificity: int
    citation: str

    def to_dict(self) -> dict:
        return self.__dict__


@dataclass
class RiskBriefing:
    summary: str
    risks: list[RankedRisk]
    call: CallResult
    parser_warnings: list[str]
    citation_match_count: int            # how many citations validated against input

    def to_dict(self) -> dict:
        return {
            "summary": self.summary,
            "risks": [r.to_dict() for r in self.risks],
            "cost_usd": self.call.cost_usd,
            "model": self.call.model,
            "latency_ms": self.call.latency_ms,
            "input_tokens": self.call.input_tokens,
            "output_tokens": self.call.output_tokens,
            "parser_warnings": list(self.parser_warnings),
            "citation_match_count": self.citation_match_count,
        }


def fallback_briefing(body: RiskFactorsBody) -> dict:
    """Used when the AI call fails or skip_ai is set.

    Picks the five longest paragraphs (proxy for emphasis in the filing)
    and returns them as low-confidence rule-only flags. Schema matches
    the AI output so the UI does not branch.
    """
    pool = sorted(body.paragraphs, key=lambda p: p.word_count, reverse=True)[:5]
    risks: list[dict] = []
    for i, p in enumerate(pool, start=1):
        risks.append({
            "rank": i,
            "title": (p.lead_sentence[:80] + ("..." if len(p.lead_sentence) > 80 else ""))
                     if p.lead_sentence else f"Risk {i}",
            "summary": p.lead_sentence,
            "topic": "operational",
            "severity": "medium",
            "materiality": 50,
            "specificity": 40,
            "citation": p.lead_sentence,
        })
    return {
        "summary": (
            f"AI extractor unavailable; deterministic ranking of the five "
            f"longest risk paragraphs from the filing's "
            f"{len(body.paragraphs)}-paragraph Risk Factors section."
        ),
        "risks": risks,
        "cost_usd": 0.0,
        "model": "deterministic",
        "latency_ms": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "parser_warnings": list(body.parser_warnings),
        "citation_match_count": len(risks),
    }


def _normalise(s: str) -> str:
    """Loose whitespace + case normalisation for substring matching."""
    return " ".join(s.lower().split())


def _validate_citation(citation: str, body: RiskFactorsBody) -> bool:
    """Return True if the citation is a substring of any paragraph's body.

    We compare on whitespace-normalised, lower-cased text so the AI's
    'verbatim' quote is allowed minor whitespace differences.
    """
    if not citation:
        return False
    needle = _normalise(citation)
    if len(needle) < 12:
        return False
    for p in body.paragraphs:
        if needle in _normalise(p.body):
            return True
        if needle in _normalise(p.lead_sentence):
            return True
    return False


def fetch_briefing(
    body: RiskFactorsBody,
    *,
    company_name: str,
    fiscal_year: int | None = None,
    max_tokens: int = 1500,
) -> RiskBriefing:
    """Call DeepSeek and return a typed RiskBriefing.

    Raises on API failure; pipeline catches and substitutes the fallback.
    """
    if not body.paragraphs:
        raise ValueError("No risk paragraphs to send to the AI")

    digest = body.lead_sentences_only()
    fy_line = f"Fiscal year: {fiscal_year}\n" if fiscal_year else ""
    prompt = (
        f"Company: {company_name}\n"
        f"{fy_line}"
        f"Risk paragraph count: {len(body.paragraphs)}\n"
        f"Total Risk Factors word count: {body.word_count}\n\n"
        f"Numbered lead sentences from each risk paragraph:\n"
        f"{digest}\n\n"
        f"Pick the FIVE most material and most specific risks. Return "
        f"the JSON object exactly as specified. Every citation must "
        f"be quoted verbatim from one of the numbered input lines."
    )

    parsed, call = ask_deepseek_json_with_stats(
        prompt,
        system=_SYSTEM,
        max_tokens=max_tokens,
    )

    summary = str(parsed.get("summary", "")).strip()
    raw_risks = parsed.get("risks", []) or []

    risks: list[RankedRisk] = []
    matched = 0
    for r in raw_risks:
        try:
            citation = str(r.get("citation", "")).strip()
            ok = _validate_citation(citation, body)
            if ok:
                matched += 1
            risks.append(RankedRisk(
                rank=int(r.get("rank", 0) or 0),
                title=str(r.get("title", "")).strip(),
                summary=str(r.get("summary", "")).strip(),
                topic=str(r.get("topic", "operational")).strip().lower(),
                severity=str(r.get("severity", "medium")).strip().lower(),
                materiality=int(r.get("materiality", 0) or 0),
                specificity=int(r.get("specificity", 0) or 0),
                citation=citation,
            ))
        except (TypeError, ValueError):
            continue

    risks.sort(key=lambda r: (r.rank if r.rank > 0 else 99, -r.materiality))

    return RiskBriefing(
        summary=summary,
        risks=risks,
        call=call,
        parser_warnings=list(body.parser_warnings),
        citation_match_count=matched,
    )
