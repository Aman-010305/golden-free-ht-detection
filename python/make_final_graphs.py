"""Evaluation graphs for the demonstration (2026-12-09). Every title names its data source.
REAL FPGA DATA only: 12-07 hardware test sessions, 12-09 live run B (dashboard_live_20261209_1124), 12-09 natural-trigger test."""
import csv
import json
import os

os.environ["CAL_MODE"] = "block"
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import evaluate_calibrated as ec
import evaluate_hardware as eh
import gmm_model as gm
from common import ROOT

OUT = os.path.join(ROOT, "reports", "final_graphs_20261209")
os.makedirs(OUT, exist_ok=True)
STUDY = os.path.join(ROOT, "reports", "identification_study_20261209")
RUN = os.path.join(ROOT, "data", "hardware", "runs", "20261209_112424_live")
LIVE = "REAL FPGA DATA, live UART, 2026-12-09 11:24, Trojans FORCED by firmware"
OLD = "REAL FPGA DATA, 2026-12-07 test sessions s9-s11, Trojans FORCED"
PAL = {"normal": "#8a94a6", "T1": "#d9822b", "T2": "#1f6fb2", "T3": "#b23a48", "T4": "#2d7d46"}
CONDS = ["normal", "T1", "T2", "T3", "T4"]

md = os.path.join(ROOT, "reports", "hardware_model_calibrated_block")
model = gm.load(os.path.join(md, "gmm.joblib"))
thr = model["threshold"]
eh.load_many_orig = eh.load_many
folder = os.path.join(ROOT, "data", "hardware")
va, _ = ec.calibrated_load_many(folder, "validation")
te, _ = ec.calibrated_load_many(folder, "test")

# ---- 1. score distributions normal vs Trojan (12-07) ----
fig, ax = plt.subplots(figsize=(9, 4.5))
bins = np.linspace(-120, 5, 120)
groups = {"normal (validation)": va, **{c: [r for r in te if r["condition"] == c] for c in ("T1", "T2", "T3", "T4")}}
for name, rows in groups.items():
    s = np.clip(gm.score(model, rows), -120, 5)
    ax.hist(s, bins=bins, histtype="step", lw=1.6, density=True, label=f"{name} (n={len(rows)})",
            color=PAL.get(name.split()[0], "k"))
ax.axvline(thr, color="k", ls="--", label=f"threshold {thr:.2f}")
ax.set_yscale("log"); ax.set_xlabel("GMM log-likelihood (clipped at -120)"); ax.set_ylabel("density")
ax.set_title(f"GMM score: normal vs single Trojans\n{OLD}", fontsize=10); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "01_score_distributions.png"), dpi=120); plt.close(fig)

# ---- 2. RO0-RO7 over the live run + 3. anomaly timeline ----
rows = list(csv.DictReader(open(os.path.join(RUN, "scores.csv"))))
cond = [r["condition_scheduled"] for r in rows]
sco = np.array([float(r["gmm_score"]) for r in rows])
raw = np.array([int(r["raw_anomaly"]) for r in rows]); a5 = np.array([int(r["alarm_3of5"]) for r in rows])
t4 = np.array([int(r["t4_data_alarm"]) for r in rows])
x = np.arange(len(rows))
bounds = [(c, min(i for i, k in enumerate(cond) if k == c), max(i for i, k in enumerate(cond) if k == c)) for c in CONDS if c in cond]
fig, axs = plt.subplots(4, 2, figsize=(13, 9), sharex=True)
for i, a in enumerate(axs.flat):
    a.plot(x, [int(r[f"ro{i}"]) for r in rows], lw=0.6, color="#333")
    for c, lo, hi in bounds:
        a.axvspan(lo, hi, color=PAL[c], alpha=0.15)
    a.set_ylabel(f"RO{i} count", fontsize=8); a.tick_params(labelsize=7)
for c, lo, hi in bounds:
    axs[0, 0].text((lo + hi) / 2, axs[0, 0].get_ylim()[1], c, ha="center", va="bottom", fontsize=8, color=PAL[c])
fig.suptitle(f"RO0-RO7 raw counts (not calibrated; baseline moves between days), scheduled condition shaded\n{LIVE}", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "02_ro0_ro7_live.png"), dpi=110); plt.close(fig)

fig, (a, b) = plt.subplots(2, 1, figsize=(12, 6), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
a.plot(x, sco, ".", ms=2, color="#555"); a.axhline(thr, color="k", ls="--"); a.set_yscale("symlog", linthresh=50)
a.set_ylabel("GMM score")
b.step(x, a5 + 0.0, where="post", label="3-of-5 alarm", color="#1f6fb2")
b.step(x, t4 * 0.5, where="post", label="T4 FIFO data alarm (0.5)", color="#2d7d46")
b.set_yticks([0, 0.5, 1]); b.set_xlabel("scored sample"); b.legend(fontsize=8, loc="center right")
for c, lo, hi in bounds:
    for z in (a, b):
        z.axvspan(lo, hi, color=PAL[c], alpha=0.12)
    a.text((lo + hi) / 2, a.get_ylim()[1], c, ha="center", va="bottom", fontsize=9, color=PAL[c])
a.set_title(f"Anomaly timeline\n{LIVE}", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "03_anomaly_timeline.png"), dpi=110); plt.close(fig)

# ---- 4. detection rate per Trojan: 12-07 test vs live; T4 sensor vs FIFO ----
res = json.load(open(os.path.join(STUDY, "results.json")))["alarms"]
def rate(key, col): return res[key][col]
fig, axs = plt.subplots(1, 2, figsize=(13, 4.8))
labs = ["T1", "T2", "T3"]
old5 = [rate(f"12-07 test {c} only|{c}", 2) for c in labs]
old20 = [rate(f"12-07 test {c} only|{c}", 3) for c in labs]
liv5 = [rate(f"live B|{c}", 2) for c in labs]
liv20 = [rate(f"live B|{c}", 3) for c in labs]
xx = np.arange(3); w = 0.2
for k, (v, nm, col) in enumerate([(old5, "12-07 3-of-5", "#7aa6d6"), (old20, "12-07 3-of-20", "#1f6fb2"), (liv5, "live 3-of-5", "#e8b27a"), (liv20, "live 3-of-20", "#d9822b")]):
    axs[0].bar(xx + (k - 1.5) * w, v, w, label=nm, color=col)
axs[0].set_xticks(xx); axs[0].set_xticklabels(labs); axs[0].set_ylim(0, 1.08); axs[0].legend(fontsize=7)
axs[0].set_title("Detection rate per Trojan (sensor alarms)\nREAL FPGA DATA: 12-07 test sessions and 12-09 live, FORCED", fontsize=9)
t4s = [rate("live B|T4", 2), rate("live B|T4", 3)]
fifo = float(t4[[c == "T4" for c in cond]].mean())
axs[1].bar([0, 1, 2], t4s + [fifo], color=["#7aa6d6", "#1f6fb2", "#2d7d46"])
axs[1].set_xticks([0, 1, 2]); axs[1].set_xticklabels(["sensor 3-of-5", "sensor 3-of-20", "FIFO read-back"], fontsize=8)
axs[1].set_ylim(0, 1.08); axs[1].set_title(f"T4: sensors vs FIFO data alarm\n{LIVE}", fontsize=9)
for i, v in enumerate(t4s + [fifo]):
    axs[1].text(i, v + 0.02, f"{v:.2f}", ha="center", fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "04_detection_rates_t4.png"), dpi=110); plt.close(fig)

# ---- 5. confusion matrices (identification) and 6. P/R/F1 ----
conf = json.load(open(os.path.join(STUDY, "confusion.json")))
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
for a, key, ttl in ((axs[0], "liveB_M0", "shipped identification model, live run B"),):
    names, m = conf[key]["names"], np.array(conf[key]["matrix"])
    a.imshow(m, cmap="Blues")
    a.set_xticks(range(len(names))); a.set_xticklabels(names, fontsize=8); a.set_yticks(range(5)); a.set_yticklabels(CONDS)
    for i in range(5):
        for j in range(len(names)):
            a.text(j, i, m[i, j], ha="center", va="center", fontsize=9, color="w" if m[i, j] > m.max() / 2 else "k")
    a.set_xlabel("predicted Trojan set"); a.set_ylabel("scheduled condition")
    a.set_title(f"Confusion matrix: {ttl}\n{LIVE}", fontsize=9)
r = json.load(open(os.path.join(STUDY, "results.json")))
for lab, key, col in (("12-07 leave-one-session-out", "loso_M0", "#7aa6d6"), ("12-09 live run B", "liveB_M0", "#d9822b")):
    pass
w = 0.2; xx = np.arange(4)
for k, (lab, key, col) in enumerate([("12-07 LOSO", "loso_M0", "#7aa6d6"), ("12-09 live B", "liveB_M0", "#d9822b")]):
    for m_i, (mn, off) in enumerate((("precision", -0.3), ("recall", -0.1), ("f1", 0.1))):
        pass
vals = {"precision": 0, "recall": 1, "f1": 2}
base = 0
for k, (lab, key) in enumerate([("12-07 LOSO", "loso_M0"), ("12-09 live B", "liveB_M0")]):
    for mi, mn in enumerate(("precision", "recall", "f1")):
        axs[1].bar(xx + (k * 3 + mi - 2.5) * 0.15, r[key][mn], 0.15, color=plt.cm.tab20(k * 6 + mi * 2 + 0), label=f"{lab} {mn}")
axs[1].set_xticks(xx); axs[1].set_xticklabels(["T1", "T2", "T3", "T4"]); axs[1].set_ylim(0, 1.05); axs[1].legend(fontsize=6, ncol=2)
axs[1].set_title("Identification precision / recall / F1 per Trojan\nREAL FPGA DATA: 12-07 sessions (LOSO) and 12-09 live B", fontsize=9)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "05_confusion_prf1.png"), dpi=115); plt.close(fig)

# ---- 7. T1 / T2 effect-size study ----
eff = {"T1": {"12-07": [-7.5, -14.4, -4.5, -13.8, 5.1, 17.1, 6.6], "12-09 B": [-9.7, -16.1, -6.2, -2.4, 4.0, 15.0, 5.5]},
       "T2": {"12-07": [-12.6, -21.3, -5.1, -10.0, 7.7, 19.8, 8.4], "12-09 B": [-13.1, -18.8, -12.1, -7.6, 8.9, 19.6, 8.9]},
       "T3": {"12-07": [-6.7, -12.0, -4.8, -12.9, 2.3, 20.4, 6.1], "12-09 B": [-7.8, -9.3, -5.9, -10.9, 1.7, 19.6, 6.0]}}
fig, axs = plt.subplots(1, 3, figsize=(14, 4), sharey=True)
for a, c in zip(axs, ("T1", "T2", "T3")):
    xx = np.arange(7)
    a.bar(xx - 0.2, eff[c]["12-07"], 0.4, label="12-07 sessions", color="#7aa6d6")
    a.bar(xx + 0.2, eff[c]["12-09 B"], 0.4, label="12-09 live B", color="#d9822b")
    a.set_xticks(xx); a.set_xticklabels([f"RO{i}" for i in range(7)], fontsize=8); a.set_title(c)
axs[0].set_ylabel("mean shift of feature B (sigma of normal data)"); axs[0].legend(fontsize=8)
fig.suptitle("Why T1 is mis-named live: T1's effect on RO3 fell from about -14 sigma (12-07) to -2 sigma (12-09), so it looks like T2\n"
             "REAL FPGA DATA, calibrated counts, level-3 Trojans FORCED", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "06_t1_t2_effect_size.png"), dpi=110); plt.close(fig)
print("graphs written to", OUT, sorted(os.listdir(OUT)))
