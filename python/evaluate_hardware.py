"""Train and evaluate the GMM on REAL measurements from data/hardware/ (PC side only).

    python evaluate_hardware.py                      # uses data/hardware/{train,validation,test}*.csv
    python evaluate_hardware.py --features B --data some_folder

Nothing here is tuned on the test sessions: the feature set is given on the command line
before the run, K and the threshold come from the validation sessions (normal only), and
the test sessions are scored once. If the data are too few or too similar to separate,
the report says so; it does not fall back to synthetic numbers.

Caveats printed with every result: Trojans are FORCED active by the ARM program (the
trigger logic is not exercised), one board, one placement, few sessions.
"""
import argparse
import csv
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import roc_auc_score

from common import ROOT, SENSORS, load_csv, matrix
from gmm_model import m_of_n, save, score, train_model
from identify import IdentModel, evaluate_loso, report_lines
from identify import save as save_ident
from preprocess import check_no_leakage, statistics

CAVEATS = [
    "Trojans were forced active by the ARM program; the trigger logic was not tested.",
    "One board (or the boards listed in board_id), one placement of the sensors.",
    "Normal-only training: results describe detection of these four research Trojans only.",
    "Thresholds come from the validation sessions; the test sessions were scored once.",
]


def load_many(folder, name):
    rows, reports = [], []
    for path in sorted(glob.glob(os.path.join(folder, f"{name}*.csv"))):
        r, rep = load_csv(path)
        rows += r
        reports.append(rep)
    return rows, reports


def rates(y, pred):
    y, pred = np.asarray(y), np.asarray(pred)
    pos, neg = y == 1, y == 0
    recall = float(pred[pos].mean()) if pos.any() else float("nan")
    fpr = float(pred[neg].mean()) if neg.any() else float("nan")
    return recall, fpr


def evaluate(model, test_rows, out_dir):
    s = score(model, test_rows)
    raw = (s < model["threshold"]).astype(int)
    filt = m_of_n(test_rows, raw)
    y = np.array([r["label"] for r in test_rows])
    cond = np.array([r["condition"] for r in test_rows])
    inten = np.array([int(r["intensity"]) for r in test_rows])
    normal = cond == "normal"
    table = []
    n_rec, n_fpr = rates(y[normal], raw[normal])
    nf_rec, nf_fpr = rates(y[normal], filt[normal])
    table.append(("normal", "all", int(normal.sum()), 0, "", n_fpr, "", nf_fpr, ""))
    for c in sorted(set(cond) - {"normal"}):
        for lv in ["all"] + sorted(set(inten[cond == c])):
            sel = (cond == c) if lv == "all" else ((cond == c) & (inten == lv))
            both = sel | normal
            rec, fpr = rates(y[both], raw[both])
            frec, ffpr = rates(y[both], filt[both])
            auc = roc_auc_score(y[both], -s[both]) if len(set(y[both])) == 2 else float("nan")
            table.append((c, lv, int(normal.sum()), int((sel & (y == 1)).sum()),
                          rec, fpr, auc, frec, ffpr))
    path = os.path.join(out_dir, "results_by_condition.csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["condition", "intensity", "n_normal", "n_trojan", "recall", "fpr", "auc",
                    "recall_3of5", "fpr_3of5"])
        for r in table:
            w.writerow([f"{v:.4f}" if isinstance(v, float) else v for v in r])
    return s, raw, filt, y, cond, table


def plots(model, rows, s, y, cond, out_dir):
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    lo, hi = np.percentile(s, [0.5, 99.5])
    bins = np.linspace(lo, hi, 60)
    ax[0].hist(s[y == 0], bins=bins, alpha=0.6, label="normal")
    ax[0].hist(s[y == 1], bins=bins, alpha=0.6, label="Trojan active")
    ax[0].axvline(model["threshold"], color="k", ls="--", label="threshold")
    ax[0].set_xlabel("GMM log-likelihood")
    ax[0].set_ylabel("samples")
    ax[0].legend()
    t = np.array([r["temp_c"] for r in rows])
    ax[1].scatter(t[y == 0], s[y == 0], s=4, alpha=0.4, label="normal")
    ax[1].scatter(t[y == 1], s[y == 1], s=4, alpha=0.4, label="Trojan active")
    ax[1].axhline(model["threshold"], color="k", ls="--")
    ax[1].set_xlabel("die temperature (C)")
    ax[1].set_ylabel("log-likelihood")
    ax[1].legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "scores.png"), dpi=130)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.join(ROOT, "data", "hardware"))
    ap.add_argument("--features", default="B", choices=["A", "B", "C"])
    ap.add_argument("--out", default=os.path.join(ROOT, "reports", "hardware_evaluation"))
    ap.add_argument("--model", default=os.path.join(ROOT, "reports", "hardware_model", "gmm.joblib"))
    ap.add_argument("--ident-model", default=os.path.join(ROOT, "reports", "hardware_model", "identify.joblib"))
    a = ap.parse_args()
    if os.path.abspath(a.data).startswith(os.path.join(ROOT, "data", "simulated")):
        raise SystemExit("refusing to evaluate synthetic data here: use evaluate.py for that")

    sets, reports = {}, {}
    for name in ("train", "validation", "test"):
        sets[name], reports[name] = load_many(a.data, name)
    missing = [n for n in sets if not sets[n]]
    if missing:
        raise SystemExit(f"no usable samples for: {', '.join(missing)} in {a.data}. "
                         "Collect real data first (docs/Data_Collection_Guide.md).")
    check_no_leakage(sets["train"], sets["validation"], sets["test"])
    os.makedirs(a.out, exist_ok=True)

    print("loaded samples (kept / read):")
    for name in sets:
        kept = sum(r["kept"] for r in reports[name])
        read = sum(r["read"] for r in reports[name])
        drops = {k: sum(r[k] for r in reports[name]) for k in
                 ("missing_value", "bad_count", "fault", "mixed", "duplicate")}
        print(f"  {name:10s} {kept} / {read}  sessions {len({r['session_id'] for r in sets[name]})}"
              f"  dropped {drops}")

    model = train_model(sets["train"], sets["validation"], a.features)
    save(model, a.model)
    print(f"features {a.features}, K = {model['k']}, threshold {model['threshold']:.3f}")
    for row in model["selection"]:
        print(f"  K={row['k']}: validation log-likelihood {row['val_loglik']:.3f}, BIC {row['bic']:.1f}")

    s, raw, filt, y, cond, table = evaluate(model, sets["test"], a.out)
    plots(model, sets["test"], s, y, cond, a.out)

    st = statistics(sets["train"])
    lines = ["HARDWARE EVALUATION (real PYNQ-Z2 measurements)", ""]
    lines += [f"features {a.features}, K {model['k']}, threshold {model['threshold']:.3f}",
              "training sensor mean   : " + " ".join(f"{m:.0f}" for m in st["mean"]),
              "training sensor std    : " + " ".join(f"{m:.1f}" for m in st["std"]), ""]
    lines.append(f"{'condition':12s}{'level':>6s}{'n_trojan':>9s}{'recall':>8s}{'fpr':>7s}"
                 f"{'auc':>7s}{'rec 3/5':>9s}{'fpr 3/5':>9s}")
    for c, lv, nn, nt, rec, fpr, auc, frec, ffpr in table:
        f = lambda v: f"{v:.3f}" if isinstance(v, float) else (v if v != "" else "-")
        lines.append(f"{c:12s}{str(lv):>6s}{nt:>9d}{f(rec):>8s}{f(fpr):>7s}{f(auc):>7s}"
                     f"{f(frec):>9s}{f(ffpr):>9s}")
    # ---- stage 2: which Trojan, and the data read-back check ----
    normal_rows = sets["train"] + sets["validation"]
    lines.append("")
    try:
        lines += report_lines(evaluate_loso(sets["test"], normal_rows))
        save_ident(IdentModel().fit(sets["test"], normal_rows), a.ident_model)
        lines.append(f"identity model saved to {a.ident_model}")
    except ValueError as e:
        lines.append(f"Identity: not evaluated ({e})")
    normal_test = [r for r in sets["test"] if r["condition"] == "normal"]
    all_normal = normal_rows + normal_test
    bad_normal = sum(1 for r in all_normal if r["data_mismatch"] > 0)
    t4_rows = [r for r in sets["test"] if "T4" in r["condition"]]
    bad_t4 = sum(1 for r in t4_rows if r["data_mismatch"] > 0)
    lines.append(f"FIFO read-back check: {bad_normal} of {len(all_normal)} normal samples had a mismatch "
                 f"(should be 0); {bad_t4} of {len(t4_rows)} samples with T4 armed had one")
    lines += ["", "Read with care:"] + [f"- {c}" for c in CAVEATS]
    text = "\n".join(lines)
    with open(os.path.join(a.out, "summary.txt"), "w") as f:
        f.write(text + "\n")
    print()
    print(text)


if __name__ == "__main__":
    main()
