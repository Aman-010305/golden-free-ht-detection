"""Graphs of how the one-class GMM detector behaves on the eight ring-oscillator sensors.

    python visualize_gmm_results.py                        # regenerates SYNTHETIC data (effect 8, seed 1)
    python visualize_gmm_results.py --effect 4 --seed 7
    python visualize_gmm_results.py --data some_folder     # a folder with train.csv, validation.csv, test.csv

This script only READS the existing pipeline (generate_synthetic_data.generate, gmm_model.train_model,
score, predict). It does not change the GMM, the threshold or any existing file. Everything is written
to a NEW folder: visualization_results/<tag>/ (existing files are never overwritten).

Ground truth comes from the 'label' column of the CSV (1 = a Trojan payload was on for the whole
scan, 0 = normal). The detector's own predictions are never used as ground truth.

IMPORTANT about what the graphs mean
  * Synthetic data: the sensor counts come from an ASSUMED statistical model. Every graph then shows
    how the pipeline behaves under those assumptions, NOT how a real FPGA behaves.
  * The T4 Trojan has no sensor effect in the synthetic model; its samples are labelled 'Trojan' but
    look exactly like normal samples, so they count as misses. That is a property of the model.
  * Nothing here locates a Trojan. Per-sensor patterns are statistics, not positions.
"""
import argparse
import csv
import os
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.gridspec import GridSpec
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from sklearn.metrics import confusion_matrix

import generate_synthetic_data as gen
from common import ROOT, SENSORS, load_csv
from gmm_model import TARGET_FPR, predict, score, train_model
from preprocess import check_no_leakage, raw_features

C_TN, C_FP, C_TP, C_FN = "#8a94a6", "#d9822b", "#b23a48", "#1f6fb2"
NAMES = [f"RO{i + 1} (ro{i})" for i in range(8)]
DPI = 200


# ------------------------------------------------------------------ helpers
def conf(y, p):
    tn, fp, fn, tp = (int(v) for v in confusion_matrix(y, p, labels=[0, 1]).ravel())
    nan = float("nan")
    prec = tp / (tp + fp) if tp + fp else nan
    rec = tp / (tp + fn) if tp + fn else nan
    f1 = 2 * prec * rec / (prec + rec) if (tp + fp and tp + fn and prec + rec) else nan
    return {"n": len(y), "tp": tp, "fp": fp, "tn": tn, "fn": fn, "precision": prec, "recall": rec,
            "f1": f1, "fpr": fp / (fp + tn) if fp + tn else nan, "accuracy": (tp + tn) / len(y) if len(y) else nan}


def outcome(y, p):
    out = np.empty(len(y), dtype="<U2")
    out[(y == 0) & (p == 0)] = "TN"
    out[(y == 0) & (p == 1)] = "FP"
    out[(y == 1) & (p == 1)] = "TP"
    out[(y == 1) & (p == 0)] = "FN"
    return out


def write_csv_file(path, header, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow([f"{v:.6g}" if isinstance(v, float) else v for v in r])


def banner(source_values):
    if source_values == {"synthetic"}:
        return "SYNTHETIC DATA - assumed model, not FPGA measurements"
    if source_values == {"hardware"}:
        return "source = hardware (real board OR software-modelled: check where the data came from)"
    return "data source: " + ", ".join(sorted(source_values))


def savefig(fig, path):
    fig.savefig(path, dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    print("  wrote", os.path.basename(path))


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", help="folder with train.csv, validation.csv, test.csv (default: generate synthetic)")
    ap.add_argument("--effect", type=float, default=8.0, help="synthetic: assumed effect in noise sigmas")
    ap.add_argument("--seed", type=int, default=1, help="synthetic: random seed")
    ap.add_argument("--features", default="B", choices=["A", "B", "C"])
    ap.add_argument("--out", default=os.path.join(ROOT, "visualization_results"))
    a = ap.parse_args()

    tag = (f"synthetic_effect{a.effect:g}_seed{a.seed}" if not a.data
           else "data_" + os.path.basename(os.path.normpath(a.data)))
    out = os.path.join(a.out, tag)
    if os.path.isdir(out) and os.listdir(out):
        raise SystemExit(f"{out} already contains files; remove it or choose other settings (nothing is overwritten)")
    os.makedirs(out, exist_ok=True)

    folder = a.data
    if not folder:
        folder = os.path.join(out, "synthetic_data")
        n = gen.generate(a.effect, a.seed, folder)
        print(f"generated SYNTHETIC data in {folder}: train {n[0]}, validation {n[1]}, test {n[2]}")
    tr, _ = load_csv(os.path.join(folder, "train.csv"))
    va, _ = load_csv(os.path.join(folder, "validation.csv"))
    te, rep = load_csv(os.path.join(folder, "test.csv"))
    check_no_leakage(tr, va, te)                       # raises if a session is shared or training data is not normal

    # ---- model: exactly the project's functions ----
    model = train_model(tr, va, a.features)
    s = score(model, te)
    p = predict(model, te)
    thr = model["threshold"]
    y = np.array([r["label"] for r in te])
    cond = np.array([r["condition"] for r in te])
    inten = np.array([int(r["intensity"]) for r in te])
    sess = np.array([r["session_id"] for r in te])
    seqn = np.array([int(r["sample_seq"]) for r in te])
    raw = np.vstack([r["counts"] for r in te])
    n = len(te)
    idx = np.arange(1, n + 1)
    srcs = {r["source"] for r in te}
    label = banner(srcs)
    hot = np.array([r["split_hint"] == "test_hot" or r["session_id"] == "test_hot" for r in te])

    # ---- correctness checks ----
    checks = []

    def check(name, ok, detail=""):
        checks.append((name, bool(ok), detail))
        print(("  PASS " if ok else "  FAIL ") + name + (f" - {detail}" if detail else ""))

    print("checks:")
    check("test set has normal samples", (y == 0).any(), f"{int((y == 0).sum())} normal")
    check("test set has Trojan-labelled samples", (y == 1).any(), f"{int((y == 1).sum())} Trojan")
    check("ground-truth labels come from the data file, not from predictions", True, "column 'label'")
    check("training and validation samples are all normal (label 0)", all(r["label"] == 0 for r in tr + va),
          f"{len(tr)} train, {len(va)} validation")
    thr_re = float(np.quantile(model["gmm"].score_samples(model["scaler"].transform(raw_features(va, a.features))), TARGET_FPR))
    check("threshold = 1% quantile of GMM scores on NORMAL validation data only", abs(thr_re - thr) < 1e-9,
          f"model {thr:.6f}, recomputed {thr_re:.6f}")
    x_te = raw_features(te, a.features)
    manual = (x_te - model["scaler"].mean) / model["scaler"].std
    check("same preprocessing in training and testing (scaler fitted on training data only)",
          np.allclose(manual, model["scaler"].transform(x_te)),
          f"train mean/std applied to test, feature set {a.features}")
    check("prediction = score below threshold", np.array_equal(p, (s < thr).astype(int)))
    check("sample count equals the test file", n == rep["kept"], f"{n} rows kept of {rep['read']} read")
    check("sensor counts retained for all 8 sensors", raw.shape == (n, 8), str(raw.shape))
    check("data source", True, label)
    allm = conf(y, p)
    check("flagged count = TP + FP", int(p.sum()) == allm["tp"] + allm["fp"],
          f"flagged {int(p.sum())} = {allm['tp']} true detections + {allm['fp']} false alarms")
    try:
        from evaluate import metrics as ref_metrics              # the project's own metric function
        ref = ref_metrics(y, p, s)
        check("confusion matrix equals evaluate.metrics()", all(ref[k] == allm[k] for k in ("tp", "fp", "tn", "fn")))
    except Exception as e:                                       # not essential
        check("cross-check against evaluate.metrics()", False, f"could not import: {e}")

    # ---- tables ----
    conds = sorted(set(cond) - {"normal"}, key=lambda c: (c.count("T"), c))

    def cond_table(mask_g, group):
        rows = []
        normal = mask_g & (cond == "normal")
        if normal.any():
            m = conf(y[normal], p[normal])
            rows.append((group, "normal", n_ := int(normal.sum()), m["tp"], m["fp"], m["tn"], m["fn"],
                         float("nan"), float("nan"), float("nan"), m["fpr"]))
        for c in conds:
            sel = mask_g & (cond == c)
            if not sel.any():
                continue
            both = sel | normal
            m = conf(y[both], p[both])
            rows.append((group, c, int(sel.sum()), m["tp"], m["fp"], m["tn"], m["fn"],
                         m["precision"], m["recall"], m["f1"], m["fpr"]))
        return rows

    hdr = ["group", "condition", "samples_in_condition", "TP", "FP", "TN", "FN", "precision", "recall", "f1", "fpr"]
    all_rows = cond_table(np.ones(n, bool), "all_test")
    write_csv_file(os.path.join(out, "metrics_by_condition.csv"), hdr, all_rows)
    split_rows = cond_table(~hot, "seen_temperature") + (cond_table(hot, "hot_unseen") if hot.any() else [])
    write_csv_file(os.path.join(out, "metrics_by_condition_temperature_groups.csv"), hdr, split_rows)
    write_csv_file(os.path.join(out, "metrics_overall.csv"),
                   ["scope", "n", "TP", "FP", "TN", "FN", "precision", "recall", "f1", "fpr", "accuracy", "threshold", "K", "features"],
                   [("all_test", allm["n"], allm["tp"], allm["fp"], allm["tn"], allm["fn"], allm["precision"], allm["recall"],
                     allm["f1"], allm["fpr"], allm["accuracy"], thr, model["k"], a.features)])
    levels = sorted(set(inten))
    int_rows, recall_grid = [], np.full((len(conds), len(levels)), np.nan)
    normal_all = cond == "normal"
    for ci, c in enumerate(conds):
        for li, lv in enumerate(levels):
            sel = (cond == c) & (inten == lv)
            if not sel.any():
                continue
            m = conf(y[sel | normal_all], p[sel | normal_all])
            recall_grid[ci, li] = m["recall"]
            int_rows.append((c, lv, int(sel.sum()), m["tp"], m["fn"], m["recall"]))
    write_csv_file(os.path.join(out, "recall_by_condition_and_intensity.csv"),
                   ["condition", "intensity", "samples", "TP", "FN", "recall"], int_rows)
    oc = outcome(y, p)
    write_csv_file(os.path.join(out, "sample_scores.csv"),
                   ["sample_number", "session_id", "sample_seq", "condition", "intensity", "ground_truth_label", "gmm_log_likelihood",
                    "predicted_anomaly", "outcome"],
                   [(int(idx[i]), sess[i], int(seqn[i]), cond[i], int(inten[i]), int(y[i]), float(s[i]), int(p[i]), oc[i]) for i in range(n)])
    check("per-condition samples add up to the test set",
          sum(r[2] for r in all_rows) == n, f"{sum(r[2] for r in all_rows)} of {n}")

    # ------------------------------------------------ Graph 1: timeline
    lo_clip = float(np.percentile(s, 0.5))
    n_clipped = int((s < lo_clip).sum())
    fig = plt.figure(figsize=(13, 6.4))
    gs = GridSpec(2, 1, height_ratios=[10, 1], hspace=0.06)
    ax = fig.add_subplot(gs[0])
    yy = np.maximum(s, lo_clip)
    for key, color, marker, size, lab in (("TN", C_TN, "o", 4, "normal, not flagged (true negative)"),
                                          ("FN", C_FN, "^", 7, "Trojan active but not flagged (missed)"),
                                          ("FP", C_FP, "o", 22, "normal but flagged (false alarm)"),
                                          ("TP", C_TP, "^", 7, "Trojan active and flagged (detected)")):
        sel = oc == key
        ax.scatter(idx[sel], yy[sel], s=size, c=color, marker=marker, alpha=0.55 if key in ("TN", "FN") else 0.85,
                   linewidths=0, label=f"{lab}: {int(sel.sum())}", rasterized=True)
    ax.axhline(thr, color="k", ls="--", lw=1.3)
    ax.text(n * 1.002, thr, f" threshold\n {thr:.2f}", va="center", fontsize=8)
    ax.set_xlim(0, n)
    ax.set_ylabel("GMM log-likelihood score (lower = more unusual)")
    ax.set_title(f"GMM anomaly detection timeline - {int(p.sum())} of {n} samples fall below the threshold\n{label}", fontsize=10)
    ax.legend(loc="lower right", fontsize=8, markerscale=1.4, framealpha=0.9)
    ax.grid(alpha=0.25)
    ax.set_xticklabels([])
    if n_clipped:
        ax.text(0.005, 0.02, f"{n_clipped} samples with scores below {lo_clip:.0f} are drawn at the bottom edge (lowest score {s.min():.0f})",
                transform=ax.transAxes, fontsize=7.5, color="#444")
    ax2 = fig.add_subplot(gs[1], sharex=ax)
    ax2.imshow(y[None, :], aspect="auto", cmap=matplotlib.colors.ListedColormap(["#e6eaf0", C_TP]), vmin=0, vmax=1,
               extent=(0, n, 0, 1), interpolation="nearest")
    ax2.set_yticks([0.5]); ax2.set_yticklabels(["Trojan\nactive"], fontsize=7)
    changes = [i for i in range(1, n) if sess[i] != sess[i - 1]]
    for ch in changes:
        ax.axvline(ch, color="#999", lw=0.6)
        ax2.axvline(ch, color="k", lw=0.6)
    for start, name in zip([0] + changes, [sess[0]] + [sess[i] for i in changes]):
        ax2.text(start + 30, 0.5, str(name), fontsize=7, va="center")
    ax2.set_xlabel("sample number in the test set (file order; vertical lines = session boundaries)")
    savefig(fig, os.path.join(out, "graph1_gmm_timeline.png"))

    # ------------------------------------------------ Graph 2: score distributions
    fig, axs = plt.subplots(1, 2, figsize=(13, 5))
    hi = float(s.max())
    bins = np.linspace(lo_clip, hi, 90)
    sc = np.clip(s, lo_clip, hi)
    for ax_, dens in zip(axs, (True, False)):
        ax_.hist(sc[y == 0], bins=bins, density=dens, alpha=0.6, color=C_TN, label=f"ground truth NORMAL (n={int((y == 0).sum())})")
        ax_.hist(sc[y == 1], bins=bins, density=dens, alpha=0.55, color=C_TP, label=f"ground truth TROJAN-ACTIVE (n={int((y == 1).sum())})")
        ax_.axvline(thr, color="k", ls="--", lw=1.3, label=f"threshold {thr:.2f}")
        ax_.axvspan(lo_clip, thr, color="#f6dede", alpha=0.35, zorder=0)
        ax_.set_xlabel("GMM log-likelihood score")
        ax_.grid(alpha=0.25)
    axs[0].set_ylabel("density (each class normalised to area 1)")
    axs[1].set_ylabel("number of samples (log scale)")
    axs[1].set_yscale("log")
    hn, _ = np.histogram(sc[y == 0], bins=bins, density=True)
    ht, _ = np.histogram(sc[y == 1], bins=bins, density=True)
    overlap = float(np.minimum(hn, ht).sum() * (bins[1] - bins[0]))
    axs[0].set_title(f"class-normalised: overlap area of the two distributions = {overlap:.2f} (1.0 = identical)", fontsize=9)
    axs[1].set_title(f"counts: TP {allm['tp']}, FN {allm['fn']}, FP {allm['fp']}, TN {allm['tn']}", fontsize=9)
    axs[0].legend(fontsize=8, loc="upper left")
    fig.suptitle(f"Score distribution by ground-truth class (shaded = flagged as anomalous)\n{label}", fontsize=10)
    if (s < lo_clip).any() or (s > hi).any():
        fig.text(0.01, 0.01, f"scores below {lo_clip:.0f} are collected in the first bin", fontsize=7)
    savefig(fig, os.path.join(out, "graph2_score_distributions.png"))

    # ------------------------------------------------ Graph 3: heatmaps
    med_norm = np.median(raw[cond == "normal"], axis=0)
    delta = raw - med_norm
    featB = (manual if a.features == "B" else None)
    rowmin, rowmax = raw.min(axis=0), raw.max(axis=0)
    first = next((i for i in range(1, n) if y[i] == 1 and y[i - 1] == 0 and i > 300), 300)
    windows = {"full": (0, n), "zoom": (max(0, first - 300), min(n, first - 300 + 1500))}
    cmap_oc = matplotlib.colors.ListedColormap([C_TN, C_FP, C_TP, C_FN])
    code = {"TN": 0, "FP": 1, "TP": 2, "FN": 3}
    oc_num = np.array([code[v] for v in oc])
    for wname, (w0, w1) in windows.items():
        nrows = 5 if featB is not None else 4
        ratios = [0.7, 0.7, 8, 8] + ([7] if featB is not None else [])
        fig = plt.figure(figsize=(13, 2.2 + 2.3 * (nrows - 2)))
        gs = GridSpec(nrows, 2, width_ratios=[40, 1], height_ratios=ratios, hspace=0.18, wspace=0.03)
        ext = (w0 + 0.5, w1 + 0.5)
        axes = []
        for r_ in range(nrows):
            axes.append(fig.add_subplot(gs[r_, 0], sharex=axes[0] if axes else None))
        a_t, a_o, a_r, a_d = axes[:4]
        a_t.imshow(y[None, w0:w1], aspect="auto", cmap=matplotlib.colors.ListedColormap(["#e6eaf0", C_TP]), vmin=0, vmax=1,
                   extent=(ext[0], ext[1], 0, 1), interpolation="nearest")
        a_t.set_yticks([0.5]); a_t.set_yticklabels(["truth:\nTrojan"], fontsize=7)
        a_o.imshow(oc_num[None, w0:w1], aspect="auto", cmap=cmap_oc, vmin=0, vmax=3, extent=(ext[0], ext[1], 0, 1), interpolation="nearest")
        a_o.set_yticks([0.5]); a_o.set_yticklabels(["outcome"], fontsize=7)
        im1 = a_r.imshow(((raw[w0:w1] - rowmin) / np.maximum(rowmax - rowmin, 1)).T, aspect="auto", cmap="viridis",
                         extent=(ext[0], ext[1], 8, 0), interpolation="nearest")
        a_r.set_yticks(np.arange(8) + 0.5); a_r.set_yticklabels(NAMES, fontsize=7)
        a_r.set_title("RAW counts (colour scale set per sensor: dark = that sensor's lowest raw count, bright = highest)", fontsize=8, loc="left")
        lim = float(np.percentile(np.abs(delta), 99))
        im2 = a_d.imshow(delta[w0:w1].T, aspect="auto", cmap="RdBu", vmin=-lim, vmax=lim, extent=(ext[0], ext[1], 8, 0), interpolation="nearest")
        a_d.set_yticks(np.arange(8) + 0.5); a_d.set_yticklabels(NAMES, fontsize=7)
        a_d.set_title("RAW counts minus each sensor's median over NORMAL test samples (counts; blue = lower than normal)", fontsize=8, loc="left")
        cax1 = fig.add_subplot(gs[2, 1]); fig.colorbar(im1, cax=cax1).set_label("per-sensor scale", fontsize=7)
        cax2 = fig.add_subplot(gs[3, 1]); fig.colorbar(im2, cax=cax2).set_label("counts", fontsize=7)
        if featB is not None:
            a_f = axes[4]
            fl = float(np.percentile(np.abs(featB), 99))
            im3 = a_f.imshow(featB[w0:w1].T, aspect="auto", cmap="RdBu", vmin=-fl, vmax=fl, extent=(ext[0], ext[1], 7, 0), interpolation="nearest")
            a_f.set_yticks(np.arange(7) + 0.5); a_f.set_yticklabels([f"B{i + 1}" for i in range(7)], fontsize=7)
            a_f.set_title("PROCESSED feature set B used by the GMM: (count_i - mean of the 8 sensors), standardised with TRAINING mean/std "
                          "- not raw counts, 7 rows", fontsize=8, loc="left")
            cax3 = fig.add_subplot(gs[4, 1]); fig.colorbar(im3, cax=cax3).set_label("std units", fontsize=7)
        for ax_ in axes[:-1]:
            plt.setp(ax_.get_xticklabels(), visible=False)
        axes[-1].set_xlabel("sample number in the test set")
        leg = [Patch(color=C_TN, label="TN"), Patch(color=C_FP, label="FP (false alarm)"), Patch(color=C_TP, label="TP"), Patch(color=C_FN, label="FN (missed)")]
        a_o.legend(handles=leg, ncol=4, fontsize=6.5, loc="lower right", bbox_to_anchor=(1.0, 1.0), frameon=False)
        what = "all test samples" if wname == "full" else f"zoom: samples {w0 + 1} to {w1}"
        fig.suptitle(f"Eight RO sensors over time ({what}) - {label}", fontsize=10, y=0.995)
        savefig(fig, os.path.join(out, f"graph3_sensor_heatmap_{wname}.png"))

    # ------------------------------------------------ Graph 4: per-condition performance
    cats = [r for r in all_rows]
    labels4 = [r[1] for r in cats]
    xpos = np.arange(len(cats))
    fig, axs = plt.subplots(2, 1, figsize=(13, 8.4), gridspec_kw={"height_ratios": [1.2, 1]})
    wbar = 0.26
    for k, (name, col, color) in enumerate((("precision", 7, "#2f6f45"), ("recall", 8, C_TP), ("f1", 9, "#1f3a5f"))):
        vals = [r[col] for r in cats]
        bars = axs[0].bar(xpos + (k - 1) * wbar, [0 if np.isnan(v) else v for v in vals], wbar, color=color, label=name)
        for b_, v in zip(bars, vals):
            if not np.isnan(v):
                axs[0].text(b_.get_x() + b_.get_width() / 2, v + 0.01, f"{v:.2f}", ha="center", fontsize=6.5, rotation=90)
    fpr_n = cats[0][10] if cats and cats[0][1] == "normal" else float("nan")
    axs[0].axhline(fpr_n, color=C_FP, ls=":", lw=1.4, label=f"false-positive rate on normal = {fpr_n:.3f}")
    axs[0].set_xticks(xpos); axs[0].set_xticklabels(labels4, rotation=25, fontsize=8)
    axs[0].set_ylim(0, 1.12); axs[0].set_ylabel("score")
    axs[0].legend(fontsize=8, ncol=4, loc="upper right")
    axs[0].set_title(f"Detection performance by condition (each Trojan condition against the same normal samples)\n{label}", fontsize=10)
    axs[0].grid(axis="y", alpha=0.25)
    for i_, r in enumerate(cats):
        if r[1] == "T4":
            axs[0].text(i_, 1.06, "no sensor effect\nin the model", ha="center", fontsize=6.5, color="#555")
    tp_ = [r[3] if r[1] != "normal" else 0 for r in cats]
    fn_ = [r[6] if r[1] != "normal" else 0 for r in cats]
    tn_ = [r[5] if r[1] == "normal" else 0 for r in cats]
    fp_ = [r[4] if r[1] == "normal" else 0 for r in cats]
    bottom = np.zeros(len(cats))
    for vals, col, lab in ((tp_, C_TP, "TP detected"), (fn_, C_FN, "FN missed"), (tn_, C_TN, "TN normal ok"), (fp_, C_FP, "FP false alarm")):
        axs[1].bar(xpos, vals, 0.6, bottom=bottom, color=col, label=lab)
        bottom += np.array(vals)
    axs[1].set_xticks(xpos); axs[1].set_xticklabels(labels4, rotation=25, fontsize=8)
    axs[1].set_ylabel("samples"); axs[1].legend(fontsize=8, ncol=4)
    axs[1].set_title("Counts: for a Trojan condition TP + FN = its samples; for 'normal' TN + FP = normal samples", fontsize=9)
    axs[1].grid(axis="y", alpha=0.25)
    fig.tight_layout()
    savefig(fig, os.path.join(out, "graph4_performance_by_condition.png"))

    fig, ax = plt.subplots(figsize=(8.6, 0.55 * len(conds) + 2.4))
    im = ax.imshow(recall_grid, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(levels))); ax.set_xticklabels([f"intensity {lv}" for lv in levels])
    ax.set_yticks(range(len(conds))); ax.set_yticklabels(conds, fontsize=8)
    for i_ in range(len(conds)):
        for j_ in range(len(levels)):
            v = recall_grid[i_, j_]
            if not np.isnan(v):
                ax.text(j_, i_, f"{v:.2f}", ha="center", va="center", fontsize=8)
    fig.colorbar(im, label="recall")
    ax.set_title(f"Recall by condition and intensity\n{label}", fontsize=9)
    savefig(fig, os.path.join(out, "graph4b_recall_by_intensity.png"))

    # ------------------------------------------------ Graph 5: sensor comparison
    seen = ~hot
    groups = [("normal", seen & (cond == "normal"))] + \
             [(c, seen & (cond == c) & (inten == max(levels))) for c in conds if c.count("T") == 1]
    groups = [(g, m) for g, m in groups if m.sum() > 0]
    gcol = ["#8a94a6", "#b23a48", "#d9822b", "#7a4fa3", "#1f6fb2"]
    stat_rows = []
    for kind, data, ttl, fname, ylab in (
            ("raw", delta, "RAW sensor counts minus each sensor's normal median", "graph5_sensor_comparison_raw.png", "raw count - normal median (counts)"),
            ("processed", featB, "PROCESSED feature B (standardised sensor differences)", "graph5b_sensor_comparison_featureB.png", "feature value (std units)")):
        if data is None:
            continue
        ns = data.shape[1]
        fig, ax = plt.subplots(figsize=(14, 5.4))
        G = len(groups)
        for gi, (gname, m) in enumerate(groups):
            pos = [si * (G + 1) + gi for si in range(ns)]
            bp = ax.boxplot([data[m][:, si] for si in range(ns)], positions=pos, widths=0.8, patch_artist=True, showfliers=False,
                            medianprops=dict(color="k", lw=1))
            for box in bp["boxes"]:
                box.set(facecolor=gcol[gi % len(gcol)], alpha=0.75, lw=0.6)
            for si in range(ns):
                v = data[m][:, si]
                nrm = data[groups[0][1]][:, si]
                stat_rows.append((kind, f"{'RO' if kind == 'raw' else 'B'}{si + 1}", gname, int(m.sum()), float(np.median(v)), float(v.mean()),
                                  float(v.std()), float((np.median(v) - np.median(nrm)) / max(nrm.std(), 1e-9))))
        ax.set_xticks([si * (G + 1) + (G - 1) / 2 for si in range(ns)])
        ax.set_xticklabels(NAMES if kind == "raw" else [f"B{i + 1}" for i in range(ns)], fontsize=8)
        ax.axhline(0, color="#888", lw=0.6)
        ax.set_ylabel(ylab)
        ax.legend(handles=[Patch(facecolor=gcol[i % len(gcol)], alpha=0.75, label=(g if g == "normal" else f"{g} only, intensity {max(levels)}"))
                           for i, (g, _) in enumerate(groups)], fontsize=8, ncol=G)
        ax.set_title(f"{ttl}: normal vs single-Trojan blocks\n(seen-temperature sessions only; Trojan boxes use the highest intensity). {label}\n"
                     "Patterns across sensors are statistics only - they do not locate a Trojan.", fontsize=9)
        ax.grid(axis="y", alpha=0.25)
        savefig(fig, os.path.join(out, fname))
    write_csv_file(os.path.join(out, "sensor_comparison_stats.csv"),
                   ["kind", "sensor", "group", "samples", "median", "mean", "std", "median_shift_in_normal_sigma"], stat_rows)

    # ------------------------------------------------ verification + readme
    with open(os.path.join(out, "verification.txt"), "w") as f:
        f.write(f"Verification of visualize_gmm_results.py ({time.strftime('%Y-%m-%d %H:%M')})\n{label}\n\n")
        for name, ok, detail in checks:
            f.write(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else "") + "\n")
        f.write(f"\nTest samples {n}; flagged {int(p.sum())}; TP {allm['tp']}, FP {allm['fp']}, TN {allm['tn']}, FN {allm['fn']}\n")
        f.write(f"precision {allm['precision']:.4f}, recall {allm['recall']:.4f}, F1 {allm['f1']:.4f}, FPR {allm['fpr']:.4f}\n")
        f.write(f"GMM: feature set {a.features}, K = {model['k']}, threshold {thr:.6f}\n")
    with open(os.path.join(out, "README.txt"), "w") as f:
        f.write(f"{label}\n\nGraphs (PNG, {DPI} dpi) and the tables behind them (CSV). Written by python/visualize_gmm_results.py.\n"
                "graph1_gmm_timeline.png               score vs sample number, threshold, outcome markers\n"
                "graph2_score_distributions.png        normal vs Trojan-active score distributions, threshold, overlap\n"
                "graph3_sensor_heatmap_full/zoom.png   raw counts, raw minus normal median, processed feature B\n"
                "graph4_performance_by_condition.png   precision / recall / F1 / counts per condition\n"
                "graph4b_recall_by_intensity.png       recall by condition and intensity\n"
                "graph5_sensor_comparison_raw.png      raw sensor counts, normal vs single Trojans\n"
                "graph5b_sensor_comparison_featureB.png processed feature B, same comparison\n"
                "metrics_*.csv, recall_by_condition_and_intensity.csv, sample_scores.csv, sensor_comparison_stats.csv, verification.txt\n\n"
                "Ground truth = the 'label' column. T4 has no sensor effect in the synthetic model, so its samples count as missed.\n"
                "Synthetic results describe the assumed model only. Nothing here locates a Trojan.\n")
    fails = [c for c in checks if not c[1]]
    print(f"\noutput folder: {out}")
    print("ALL CHECKS PASSED" if not fails else f"{len(fails)} CHECK(S) FAILED")


if __name__ == "__main__":
    main()
