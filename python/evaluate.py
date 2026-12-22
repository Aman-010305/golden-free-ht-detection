"""Full pipeline on SYNTHETIC data: preprocessing, plots, training, evaluation.

All numbers produced here describe the assumed data model in
generate_synthetic_data.py, NOT any FPGA.
"""
import argparse
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.discriminant_analysis import QuadraticDiscriminantAnalysis
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score, roc_curve)

import generate_synthetic_data as gen
from common import ROOT, SENSORS, load_csv, matrix
from gmm_model import m_of_n, max_component_score, save, score, train_model
from preprocess import FEATURE_SETS, Scaler, check_no_leakage, raw_features, statistics

REP = os.path.join(ROOT, "reports", "evaluation")
EFFECTS = [0.0, 1.0, 2.0, 4.0, 8.0, 16.0]
MAIN_EFFECT = 8.0
MAIN_FEATURES = "B"           # chosen before looking at any test result
NOTE = "SYNTHETIC DATA - not FPGA measurements"


def write_table(name, header, rows):
    with open(os.path.join(REP, name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def metrics(y, pred, s=None):
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    out = {"n": len(y), "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn),
           "accuracy": accuracy_score(y, pred),
           "precision": precision_score(y, pred, zero_division=0),
           "recall": recall_score(y, pred, zero_division=0),
           "f1": f1_score(y, pred, zero_division=0),
           "fpr": fp / (fp + tn) if fp + tn else float("nan"),
           "fnr": fn / (fn + tp) if fn + tp else float("nan")}
    out["auc"] = roc_auc_score(y, -s) if s is not None and len(set(y)) == 2 else float("nan")
    return out


def load_sets(effect, seed, folder):
    gen.generate(effect, seed, folder)
    sets = {}
    for n in ("train", "validation", "test"):
        sets[n], report = load_csv(os.path.join(folder, f"{n}.csv"))
        sets[n + "_report"] = report
    check_no_leakage(sets["train"], sets["validation"], sets["test"])
    return sets


def by_condition(model, rows):
    """Each condition against the normal samples of the same group of sessions."""
    s = score(model, rows)
    pred = (s < model["threshold"]).astype(int)
    filt = m_of_n(rows, pred)
    out = []
    y = np.array([r["label"] for r in rows])
    cond = np.array([r["condition"] for r in rows])
    inten = np.array([int(r["intensity"]) for r in rows])
    hot = np.array([r["session_id"] == "test_hot" for r in rows])
    for group, mask_g in (("seen_temperature", ~hot), ("hot_unseen", hot)):
        normal = mask_g & (cond == "normal")
        out.append((group, "normal", "all", metrics(y[normal], pred[normal]),
                    metrics(y[normal], filt[normal])))
        for c in sorted(set(cond) - {"normal"}):
            levels = ["all"] + sorted(set(inten[mask_g & (cond == c)]))
            for lv in levels:
                sel = mask_g & (cond == c)
                if lv != "all":
                    sel &= inten == lv
                both = sel | normal
                # T4 alone switches nothing, but the Trojan is active: label 1
                out.append((group, c, str(lv), metrics(y[both], pred[both], s[both]),
                            metrics(y[both], filt[both])))
    return out


def fmt(v):
    return f"{v:.4f}" if isinstance(v, float) else v


def plots(sets, model, results_sweep):
    tr, te = sets["train"], sets["test"]
    x = matrix(tr)
    fig, ax = plt.subplots(2, 4, figsize=(14, 6))
    t1 = matrix([r for r in te if r["condition"] == "T1" and int(r["intensity"]) == 3
                 and r["session_id"] != "test_hot"])
    for i, a in enumerate(ax.ravel()):
        a.hist(x[:, i], bins=50, density=True, alpha=0.6, label="normal (train)")
        a.hist(t1[:, i], bins=30, density=True, alpha=0.6, label="T1 on (test)")
        a.set_title(SENSORS[i])
    ax[0, 0].legend(fontsize=8)
    fig.suptitle(f"Sensor count distributions - {NOTE}, assumed effect {MAIN_EFFECT} sigma")
    fig.tight_layout()
    fig.savefig(os.path.join(REP, "histograms.png"), dpi=110)
    plt.close(fig)

    st = statistics(tr)
    dev = Scaler().fit(raw_features(tr, "B")).transform(raw_features(tr, "B"))
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
    for a, m, t in ((ax[0], st["correlation"], "A: raw counts"),
                    (ax[1], np.corrcoef(dev.T), "B: deviation from sensor mean")):
        im = a.imshow(m, vmin=-1, vmax=1, cmap="coolwarm")
        a.set_title(t)
        fig.colorbar(im, ax=a, shrink=0.8)
    fig.suptitle(f"Correlation between sensors (normal training data) - {NOTE}")
    fig.tight_layout()
    fig.savefig(os.path.join(REP, "correlation.png"), dpi=110)
    plt.close(fig)

    s = score(model, te)
    y = np.array([r["label"] for r in te])
    cond = np.array([r["condition"] for r in te])
    inten = np.array([int(r["intensity"]) for r in te])
    hot = np.array([r["session_id"] == "test_hot" for r in te])
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    for c in ("T1", "T2", "T3", "T4"):
        sel = ~hot & ((cond == "normal") | ((cond == c) & (inten == 3)))
        fpr, tpr, _ = roc_curve(y[sel], -s[sel])
        ax.plot(fpr, tpr, label=f"{c} (AUC {roc_auc_score(y[sel], -s[sel]):.3f})")
    ax.plot([0, 1], [0, 1], "k--", lw=0.8)
    ax.set_xlabel("false-positive rate")
    ax.set_ylabel("true-positive rate")
    ax.set_title(f"ROC, full intensity, assumed effect {MAIN_EFFECT} sigma\n{NOTE}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(REP, "roc.png"), dpi=110)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5))
    for c in ("T1", "T2", "T3", "T4"):
        ax.plot(EFFECTS, [results_sweep[e][c]["auc"] for e in EFFECTS], marker="o", label=c)
    ax.set_xlabel("ASSUMED effect size of a full T1 payload (noise standard deviations)")
    ax.set_ylabel("AUC")
    ax.set_title(f"Detection depends on the assumed effect size\n{NOTE}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(REP, "auc_vs_effect.png"), dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    os.makedirs(REP, exist_ok=True)
    sim_dir = os.path.join(ROOT, "data", "simulated")
    work = os.path.join(sim_dir, "sweep")

    # 1. main data set
    sets = load_sets(MAIN_EFFECT, a.seed, sim_dir)
    tr, va, te = sets["train"], sets["validation"], sets["test"]
    write_table("data_validation.csv", list(sets["train_report"].keys()),
                [list(sets[n + "_report"].values()) for n in ("train", "validation", "test")])
    st = statistics(tr)
    write_table("training_statistics.csv", ["sensor", "mean", "variance", "std", "min", "max"],
                [[SENSORS[i]] + [fmt(float(st[k][i])) for k in ("mean", "variance", "std", "min", "max")]
                 for i in range(8)])

    # 2. models for the three feature sets
    models, rows_sel, rows_feat = {}, [], []
    for fs in FEATURE_SETS:
        m = train_model(tr, va, fs)
        models[fs] = m
        rows_sel += [[fs, r["k"], fmt(r["bic"]), fmt(r["val_loglik"]), int(r["k"] == m["k"])]
                     for r in m["selection"]]
        for grp, c, lv, raw, filt in by_condition(m, te):
            if lv == "all":
                rows_feat.append([fs, grp, c, fmt(raw["recall"]), fmt(raw["fpr"]), fmt(raw["auc"])])
    write_table("model_selection.csv", ["features", "k", "bic", "validation_loglik", "selected"], rows_sel)
    write_table("feature_set_comparison.csv",
                ["features", "group", "condition", "recall", "false_positive_rate", "auc"], rows_feat)

    main_model = models[MAIN_FEATURES]
    save(main_model, os.path.join(ROOT, "reports", "model", "gmm_synthetic.joblib"))

    # 3. detailed metrics
    header = ["group", "condition", "intensity", "n", "tp", "fp", "tn", "fn", "accuracy",
              "precision", "recall", "f1", "fpr", "fnr", "auc",
              "filtered_recall_3of5", "filtered_fpr_3of5"]
    detail = []
    for grp, c, lv, raw, filt in by_condition(main_model, te):
        detail.append([grp, c, lv] + [fmt(raw[k]) for k in header[3:15]]
                      + [fmt(filt["recall"]), fmt(filt["fpr"])])
    write_table("metrics_by_condition.csv", header, detail)

    # overall confusion matrix (all Trojan conditions pooled)
    s = score(main_model, te)
    y = np.array([r["label"] for r in te])
    overall = metrics(y, (s < main_model["threshold"]).astype(int), s)
    write_table("overall_metrics.csv", list(overall.keys()), [[fmt(v) for v in overall.values()]])

    # 4. exact log-likelihood versus max-component approximation
    x = main_model["scaler"].transform(raw_features(te, MAIN_FEATURES))
    exact = (s < main_model["threshold"])
    approx = (max_component_score(main_model["gmm"], x) < main_model["max_threshold"])
    disagreement = float(np.mean(exact != approx))

    # 5. supervised comparison: Trojan TYPE classification (needs Trojan labels)
    single = ["normal", "T1", "T2", "T3", "T4"]
    sup_tr = [r for r in te if r["session_id"] in ("test0", "test1") and r["condition"] in single
              and int(r["intensity"]) == 3]
    sup_te = [r for r in te if r["session_id"] == "test2" and r["condition"] in single
              and int(r["intensity"]) == 3]
    sc = Scaler().fit(raw_features(sup_tr, "B"))
    clf = QuadraticDiscriminantAnalysis(reg_param=1e-3).fit(
        sc.transform(raw_features(sup_tr, "B")), [r["condition"] for r in sup_tr])
    pred = clf.predict(sc.transform(raw_features(sup_te, "B")))
    truth = [r["condition"] for r in sup_te]
    cm = confusion_matrix(truth, pred, labels=single)
    write_table("supervised_confusion_matrix.csv", ["true\\predicted"] + single,
                [[single[i]] + list(map(int, cm[i])) for i in range(5)])
    sup_acc = accuracy_score(truth, pred)

    # 6. effect-size sweep
    sweep, rows_sweep = {}, []
    for e in EFFECTS:
        d = load_sets(e, a.seed + 1, work)
        m = train_model(d["train"], d["validation"], MAIN_FEATURES)
        sweep[e] = {}
        for grp, c, lv, raw, filt in by_condition(m, d["test"]):
            if grp != "seen_temperature":
                continue
            if (c == "normal" and lv == "all") or lv == "3":
                sweep[e][c] = raw
                rows_sweep.append([e, c, fmt(raw["recall"]), fmt(raw["fpr"]), fmt(raw["auc"]),
                                   fmt(filt["recall"]), fmt(filt["fpr"])])
    write_table("effect_size_sweep.csv",
                ["assumed_effect_sigma", "condition_full_intensity", "recall", "fpr", "auc",
                 "filtered_recall", "filtered_fpr"], rows_sweep)

    plots(sets, main_model, sweep)

    with open(os.path.join(REP, "summary.txt"), "w") as f:
        def out(line=""):
            print(line)
            f.write(line + "\n")
        out(NOTE)
        out(f"assumed effect {MAIN_EFFECT} sigma, features {MAIN_FEATURES}, K = {main_model['k']}, "
            f"seed {a.seed}")
        out(f"rows: train {len(tr)}, validation {len(va)}, test {len(te)}")
        out("overall (all Trojan conditions and intensities pooled): "
            + ", ".join(f"{k} {overall[k]:.4f}" for k in
                        ("accuracy", "precision", "recall", "f1", "fpr", "fnr", "auc")))
        out(f"confusion: tp {overall['tp']} fp {overall['fp']} tn {overall['tn']} fn {overall['fn']}")
        out(f"exact vs max-component decisions differ on {100 * disagreement:.3f} % of test samples")
        out(f"supervised type classification accuracy (separate session): {sup_acc:.4f}")
        out()
        out("full intensity, seen temperatures (recall / AUC):")
        for e in EFFECTS:
            out(f"  effect {e:>4} sigma: " + "  ".join(
                f"{c} {sweep[e][c]['recall']:.3f}/{sweep[e][c]['auc']:.3f}" for c in ("T1", "T2", "T3", "T4"))
                + f"   normal FPR {sweep[e]['normal']['fpr']:.3f}")


if __name__ == "__main__":
    main()
