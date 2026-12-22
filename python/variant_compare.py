"""Compare Trojan position variants (A, B, C) and the golden design measured live on the PYNQ-Z2.

    python variant_compare.py A=<run> B=<run> C=<run> golden=<run>

Each <run> is a folder name under data/hardware/runs (from scripts/variant_session.ps1 or the dashboard).
For every variant it reports, from the run's scores.csv:
  * false alarms: share of 'normal' samples with alarm_3of5 (after the first 300 samples)
  * detection per Trojan: share of that Trojan's samples with an alarm (3-of-5, slow 3-of-20, or T4 FIFO check)
  * naming: share of alarmed samples whose likely_trojan names the commanded Trojan
  * sensor signature: mean RO count change (Trojan on minus the normal samples just before it), per RO
Writes reports/position_variants_20261210/variant_compare.json and variant_signatures.png.
"""
import csv, json, os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "position_variants_20261210")
NAMES = ["T1", "T2", "T3", "T4"]


def load(run):
    path = os.path.join(ROOT, "data", "hardware", "runs", run, "scores.csv")
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def cond_of(r):
    return r.get("condition_commanded") or r.get("condition_scheduled") or "normal"


def summarise(rows):
    rows = rows[300:]
    out = {"samples": len(rows)}
    normal = [r for r in rows if cond_of(r) == "normal"]
    out["normal_samples"] = len(normal)
    out["false_alarm_rate"] = round(sum(r["alarm_3of5"] == "1" for r in normal) / max(1, len(normal)), 4)
    ro = lambda r: np.array([float(r[f"ro{i}"]) for i in range(8)])
    det, naming, sig = {}, {}, {}
    for k, t in enumerate(NAMES):
        idx = [i for i, r in enumerate(rows) if t in cond_of(r).split("+") or cond_of(r).startswith(t)]
        if not idx:
            continue
        on = [rows[i] for i in idx]
        alarm = [r for r in on if "1" in (r["alarm_3of5"], r["alarm_3of20"], r["t4_data_alarm"])]
        det[t] = round(len(alarm) / len(on), 3)
        naming[t] = round(sum(t in r["likely_trojan"] for r in alarm) / max(1, len(alarm)), 3)
        # baseline: up to 300 normal samples immediately before the first sample of this Trojan
        first = idx[0]
        base = [rows[i] for i in range(max(0, first - 400), first) if cond_of(rows[i]) == "normal"][-300:]
        if base:
            sig[t] = [round(float(x), 1) for x in np.mean([ro(r) for r in on[50:] or on], 0) - np.mean([ro(r) for r in base], 0)]
        out.setdefault("samples_per_trojan", {})[t] = len(on)
    out["detection"], out["naming"], out["signature_counts"] = det, naming, sig
    return out


def main():
    runs = dict(a.split("=", 1) for a in sys.argv[1:])
    os.makedirs(OUT, exist_ok=True)
    res = {v: dict(run=r, **summarise(load(r))) for v, r in runs.items()}
    with open(os.path.join(OUT, "variant_compare.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({v: {k: res[v][k] for k in ("false_alarm_rate", "detection", "naming")} for v in res}, indent=1))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        vs = [v for v in res if res[v]["signature_counts"]]
        fig, axs = plt.subplots(1, 4, figsize=(15, 3.6), sharey=True)
        for ax, t in zip(axs, NAMES):
            w = 0.8 / max(1, len(vs))
            for j, v in enumerate(vs):
                s = res[v]["signature_counts"].get(t)
                if s:
                    ax.bar(np.arange(8) + j * w - 0.4 + w / 2, s, w, label=f"position {v}")
            ax.axhline(0, color="#888", lw=0.6)
            ax.set_title(f"{t} on: RO count change")
            ax.set_xticks(range(8)); ax.set_xticklabels([f"RO{i}" for i in range(8)], fontsize=7)
        axs[0].set_ylabel("counts vs. clean baseline")
        axs[-1].legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, "variant_signatures.png"), dpi=130)
    except Exception as e:  # plot is optional
        print("plot skipped:", e)


if __name__ == "__main__":
    main()
