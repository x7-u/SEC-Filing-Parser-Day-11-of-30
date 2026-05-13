"""Day 11. Chart rendering for the SEC filing parser.

Three PNGs per run, saved to outputs/charts/<run_id>/:

  1. revenue_history.png   multi-year revenue + net income bars
  2. ratios_history.png    margin trio (gross/op/net) line chart
  3. risk_topics.png       donut showing distribution of AI-flagged risks

Newsprint palette: black ink + FT red, on a salmon-pink ground.
"""
from __future__ import annotations

import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # required before pyplot import in non-main threads

import matplotlib.pyplot as plt  # noqa: E402

log = logging.getLogger(__name__)

# Newsprint palette
PINK = "#FFF1E5"
INK = "#0E0E0E"
INK_FAINT = "#3A3A3A"
INK_RULE = "#1F1F1F"
RED = "#C8102E"
NAVY = "#1A4480"
GREY = "#7A7268"


def _setup_axes(ax) -> None:
    ax.set_facecolor(PINK)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(INK)
        ax.spines[side].set_linewidth(0.7)
    ax.tick_params(colors=INK, labelsize=9)
    ax.grid(axis="y", color=GREY, linestyle=":", linewidth=0.4, alpha=0.6)
    ax.set_axisbelow(True)


def _short(v: float) -> str:
    a = abs(v)
    if a >= 1e9:
        return f"{v/1e9:.1f}B"
    if a >= 1e6:
        return f"{v/1e6:.0f}M"
    if a >= 1e3:
        return f"{v/1e3:.0f}k"
    return f"{v:.0f}"


def render_revenue_history(
    *,
    years: list[dict],
    out_path: Path,
) -> Path:
    """Bar chart of revenue + net income across the available years."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = sorted(years, key=lambda r: r.get("fiscal_year", 0))
    fys = [str(r.get("fiscal_year", "")) for r in rows]
    rev = [float(r.get("revenue") or 0) for r in rows]
    ni = [float(r.get("net_income") or 0) for r in rows]

    if not fys:
        fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150, facecolor=PINK)
        ax.text(0.5, 0.5, "No fiscal-year data", ha="center", va="center", color=INK)
        fig.savefig(out_path, facecolor=PINK)
        plt.close(fig)
        return out_path

    fig, ax = plt.subplots(figsize=(8, 3.8), dpi=150, facecolor=PINK)
    _setup_axes(ax)
    n = len(fys)
    xs = list(range(n))
    bar_w = 0.36
    ax.bar([x - bar_w / 2 for x in xs], rev, width=bar_w, color=INK,
           edgecolor=INK, label="Revenue")
    ax.bar([x + bar_w / 2 for x in xs], ni, width=bar_w, color=RED,
           edgecolor=INK, label="Net income")
    ax.set_xticks(xs)
    ax.set_xticklabels(fys)
    ax.set_ylabel("USD", color=INK, fontsize=9)
    ax.set_title("Revenue and net income, multi-year",
                 color=INK, fontsize=11, pad=10, loc="left",
                 fontweight="bold")
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    # Inline value labels above each bar
    for x, v in zip(xs, rev):
        if v != 0:
            ax.text(x - bar_w / 2, v, _short(v), ha="center", va="bottom",
                    color=INK, fontsize=8)
    for x, v in zip(xs, ni):
        if v != 0:
            ax.text(x + bar_w / 2, v, _short(v), ha="center", va="bottom",
                    color=RED, fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, facecolor=PINK)
    plt.close(fig)
    return out_path


def render_ratios_history(
    *,
    ratios: list[dict],
    out_path: Path,
) -> Path:
    """Three-line chart of gross / operating / net margin over time."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(ratios, key=lambda r: r.get("fiscal_year", 0))
    fys = [str(r.get("fiscal_year", "")) for r in rows]
    gm = [(r.get("gross_margin") or 0) * 100 for r in rows]
    om = [(r.get("operating_margin") or 0) * 100 for r in rows]
    nm = [(r.get("net_margin") or 0) * 100 for r in rows]

    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150, facecolor=PINK)
    _setup_axes(ax)
    if fys:
        ax.plot(fys, gm, marker="o", linewidth=1.5, color=INK,  label="Gross margin")
        ax.plot(fys, om, marker="o", linewidth=1.5, color=NAVY, label="Operating margin")
        ax.plot(fys, nm, marker="o", linewidth=1.5, color=RED,  label="Net margin")
    ax.set_ylabel("Margin (%)", color=INK, fontsize=9)
    ax.set_title("Profitability ratios, multi-year",
                 color=INK, fontsize=11, pad=10, loc="left",
                 fontweight="bold")
    ax.legend(loc="best", frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(out_path, facecolor=PINK)
    plt.close(fig)
    return out_path


def render_risk_topics(
    *,
    risks: list[dict],
    out_path: Path,
) -> Path:
    """Donut showing the topic distribution of the AI-flagged risks."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    counts: dict[str, int] = {}
    for r in risks or []:
        topic = str(r.get("topic", "operational")).replace("_", " ").title()
        counts[topic] = counts.get(topic, 0) + 1

    fig, ax = plt.subplots(figsize=(6.5, 3.6), dpi=150, facecolor=PINK)
    if not counts:
        ax.text(0.5, 0.5, "No risks flagged", ha="center", va="center", color=INK)
        ax.set_facecolor(PINK)
        fig.savefig(out_path, facecolor=PINK)
        plt.close(fig)
        return out_path

    labels = list(counts.keys())
    values = list(counts.values())
    palette = [INK, RED, NAVY, "#5C3A12", "#9A4B12", "#465A2A", "#7B5BA1"]
    colours = [palette[i % len(palette)] for i in range(len(labels))]
    wedges, _texts = ax.pie(
        values, labels=None,
        colors=colours, startangle=90,
        wedgeprops=dict(width=0.42, edgecolor=PINK, linewidth=2),
    )
    ax.legend(wedges, [f"{l} ({v})" for l, v in zip(labels, values)],
              loc="center left", bbox_to_anchor=(1.0, 0.5),
              frameon=False, fontsize=9)
    ax.set_title("Risk topic distribution",
                 color=INK, fontsize=11, pad=14, loc="left",
                 fontweight="bold")
    ax.set_facecolor(PINK)
    fig.tight_layout()
    fig.savefig(out_path, facecolor=PINK, bbox_inches="tight")
    plt.close(fig)
    return out_path
