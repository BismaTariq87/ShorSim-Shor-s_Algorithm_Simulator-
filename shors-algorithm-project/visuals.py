"""Matplotlib figures used by the UI and CLI (report: histograms, charts)."""
from __future__ import annotations

from typing import Dict, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_histogram(counts: Dict[int, int], n_control: int, period: Optional[int] = None, top: int = 40):
    """Measurement histogram; with a validated period r the ideal peaks s*2^t/r are marked."""
    fig, ax = plt.subplots(figsize=(9, 3.6))
    if not counts:
        ax.text(0.5, 0.5, "no measurements", ha="center", va="center")
        return fig
    items = sorted(counts.items(), key=lambda kv: -kv[1])[:top]
    items.sort()
    xs = [y for y, _ in items]
    ax.bar(range(len(xs)), [c for _, c in items], color="#4c9be8")
    step = max(1, len(xs) // 20)
    ax.set_xticks(range(0, len(xs), step))
    ax.set_xticklabels([str(xs[i]) for i in range(0, len(xs), step)], rotation=60, fontsize=7)
    ax.set_xlabel(f"measured outcome y (control register, {n_control} bits)")
    ax.set_ylabel("shots")
    title = "Measurement histogram"
    if period:
        T = 2 ** n_control
        ideal = sorted({round(s * T / period) for s in range(period)})
        hit = [i for i, y in enumerate(xs) if y in ideal or any(abs(y - v) <= 1 for v in ideal)]
        for i in hit:
            ax.bar(i, items[i][1], color="#d9534f")
        title += f" - red = within 1 of s*2^{n_control}/r  (r={period})"
    ax.set_title(title, fontsize=9)
    fig.tight_layout()
    return fig


def plot_scaling(rows):
    fig, ax = plt.subplots(figsize=(6, 3.6))
    bits = [r["RSA modulus (bits)"] for r in rows]
    ax.plot(bits, [r["classical GNFS ~ 2^"] for r in rows], "o-", label="classical GNFS (log2 work)")
    ax.plot(bits, [r["Shor gates ~ 2^"] for r in rows], "s-", label="Shor, ~(log2 n)^3 gates (log2)")
    ax.set_xlabel("RSA modulus size (bits)")
    ax.set_ylabel("log2 of operations (asymptotic, constants ignored)")
    ax.set_title("Scaling illustration - NOT a running-time prediction", fontsize=9)
    ax.legend(fontsize=8)
    fig.tight_layout()
    return fig
