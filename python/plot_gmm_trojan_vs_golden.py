"""GMM model output: Trojan chip (variant A) vs golden chip, same command sequence.

Reads the two live board runs that were replayed in Vivado and plots the GMM
score per sample with the alarm threshold and the commanded Trojan windows.
Output: reports/figures/gmm_trojan_vs_golden.png
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = [("Trojan chip (bitstream A)", "20261210_121354_board"),
        ("Golden chip (no Trojan logic)", "20261210_120623_board")]
THR = -15.45
COL = {"T1": "#d62728", "T2": "#ff7f0e", "T3": "#9467bd", "T4": "#2ca02c"}


def load(run):
    rows = list(csv.DictReader(open(os.path.join(ROOT, "data", "hardware", "runs", run, "scores.csv"))))
    return rows


fig, axes = plt.subplots(2, 1, figsize=(13, 6.2), sharey=True)
for ax, (title, run) in zip(axes, RUNS):
    rows = load(run)
    y = [max(-60.0, float(r["gmm_score"])) for r in rows]
    x = list(range(len(y)))
    # shade commanded windows
    start, cur = 0, rows[0]["condition_commanded"]
    for i, r in enumerate(rows + [{"condition_commanded": "_end"}]):
        c = r["condition_commanded"]
        if c != cur:
            if cur in COL:
                ax.axvspan(start, i, color=COL[cur], alpha=0.15, lw=0)
                ax.text((start + i) / 2, 3, cur + " ON", ha="center", va="bottom", fontsize=10,
                        color=COL[cur], fontweight="bold")
                seg = sorted(float(rr["gmm_score"]) for rr in rows[start:i])
                med = seg[len(seg) // 2]
                if med < -60:
                    ax.text((start + i) / 2, -45, f"score\nbelow -60\n(median {med:.0f})", ha="center", va="center",
                            fontsize=9, color=COL[cur], fontweight="bold")
            start, cur = i, c
    ax.plot(x, y, lw=0.5, color="#1f3b73")
    ax.axhline(THR, color="#d62728", ls="--", lw=1.2)
    ax.text(len(y) * 0.005, THR - 2, f"alarm threshold {THR}", ha="left", va="top", fontsize=9, color="#d62728")
    fast = sum(r["alarm_3of5"] == "1" for r in rows if r["condition_commanded"] == "normal") / \
        max(1, sum(r["condition_commanded"] == "normal" for r in rows))
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    ax.set_ylim(-62, 9)
    ax.set_xlim(0, len(y))
    ax.set_ylabel("GMM score\n(log-likelihood)")
    ax.grid(axis="y", alpha=0.3)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
axes[1].set_xlabel("board sample (one sample = 8 ring-oscillator counts)")
fig.tight_layout()
out = os.path.join(ROOT, "reports", "figures", "gmm_trojan_vs_golden.png")
fig.savefig(out, dpi=160)
print(out)

