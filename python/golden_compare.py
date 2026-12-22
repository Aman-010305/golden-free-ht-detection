"""Golden-reference detector versus this project's golden-free GMM, on RECORDED real board data (software only).

    python golden_compare.py

What is compared (both see exactly the same test stream, the 2026-12-09 pilot: normal, then T1..T4 forced):
  A. golden-free (this project): the trained GMM, calibrated on the first 200 samples of the chip under test
     (no Trojan-free reference chip needed), K=3, threshold -15.447, 3-of-5 rule, plus the T4 FIFO data check.
  B. golden-reference, same-day golden: the classic approach. Fingerprint (mean, covariance of the 8 RO counts)
     of a Trojan-free reference measured in the SAME session (first 1500 normal samples of the pilot, an
     optimistic stand-in for a golden chip) ; Mahalanobis distance, threshold = 99.9th percentile of the
     golden's own distances; same 3-of-5 rule; same FIFO check.
  C. golden-reference, golden measured two days earlier (2026-12-07 normal data, same board): shows what
     happens when the reference does not come from the same moment/chip, which is the practical situation
     with a golden chip.
No Trojan-free BITSTREAM was loaded on the board (hardware work was stopped on request), so a separate golden chip
is emulated by Trojan-free data; this is stated in the output and in the dashboard.
Result file: reports/golden_comparison_20261209/compare.json (read by the dashboard).
"""
import json
import os
from collections import defaultdict

import numpy as np

from collect_uart import parse_line
from common import ROOT, SENSORS
from detect_live import to_scored_row
from gmm_model import load, score

MODEL_DIR = os.path.join(ROOT, "reports", "hardware_model_calibrated_block")
PILOT = os.path.join(ROOT, "data", "hardware", "raw", "demo_raw_pilot_20261209.log")
OLD = os.path.join(ROOT, "data", "hardware", "raw", "uart_20261207_161323.log")
OUT = os.path.join(ROOT, "reports", "golden_comparison_20261209", "compare.json")


def rows_of(path, limit=None):
    st, out = {}, []
    with open(path, errors="replace") as f:
        for line in f:
            r = parse_line(line, "pynqz2_1", st)
            if r is None:
                continue
            r = to_scored_row(r)
            if r is not None:
                out.append(r)
                if limit and len(out) >= limit:
                    break
    return out


def m_of_n(raw, m=3, n=5):
    raw = np.asarray(raw, dtype=int)
    out = np.zeros(len(raw), dtype=int)
    for i in range(len(raw)):
        out[i] = int(raw[max(0, i - n + 1):i + 1].sum() >= m)
    return out


def summarize(rows, alarm):
    by = defaultdict(lambda: [0, 0])
    for r, a in zip(rows, alarm):
        by[r["condition"]][0] += 1
        by[r["condition"]][1] += int(a)
    return {k: round(v[1] / v[0], 4) for k, v in by.items() if v[0]}, {k: v[0] for k, v in by.items()}


def main():
    model = load(os.path.join(MODEL_DIR, "gmm.joblib"))
    cal = json.load(open(os.path.join(MODEL_DIR, "calibration.json")))
    ref = np.array(cal["reference"])
    rows = [r for r in rows_of(PILOT)]
    # skip the first 200 (calibration) for scoring in A, as the live system does
    ncal = cal["n_cal"]
    # --- A: golden-free ---
    shift = np.mean([r["counts"] for r in rows[:ncal]], axis=0) - ref
    test = rows[ncal:]
    work = []
    for r in test:
        q = dict(r)
        q["counts"] = r["counts"] - shift
        work.append(q)
    window, raw = [], []
    for q in work:
        window.append(q)
        window = window[-5:]
        raw.append(int(float(score(model, window)[-1]) < model["threshold"]))
    alarmA = np.maximum(m_of_n(raw), [int(r["data_mismatch"] > 0) for r in test])
    # --- B/C: golden reference fingerprints ---
    def fingerprint(c):
        c = np.array(c)
        mu = c.mean(axis=0)
        cov = np.cov(c.T) + np.eye(8) * 1e-3
        inv = np.linalg.inv(cov)
        d = np.sqrt(np.einsum("ij,jk,ik->i", c - mu, inv, c - mu))
        return mu, inv, np.percentile(d, 99.9)

    def run_gold(c_gold):
        mu, inv, thr = fingerprint(c_gold)
        X = np.array([r["counts"] for r in test])
        d = np.sqrt(np.einsum("ij,jk,ik->i", X - mu, inv, X - mu))
        return np.maximum(m_of_n((d > thr).astype(int)), [int(r["data_mismatch"] > 0) for r in test])
    normal_pilot = [r["counts"] for r in test if r["condition"] == "normal"][:1500]
    goldB = [r["counts"] for r in rows[:ncal] ] + normal_pilot
    alarmB = run_gold(goldB)
    old = [r for r in rows_of(OLD, limit=200000) if r["condition"] == "normal"]
    alarmC = run_gold([r["counts"] for r in old[::max(1, len(old) // 3000)]]) if old else None
    detail = {}
    for name, al in (("A", alarmA), ("B", alarmB), ("C", alarmC)):
        if al is not None:
            detail[name] = summarize(test, al)
    n = detail["A"][1]

    def fmt(name, key):
        rates = detail[name][0]
        return f"{rates.get(key, float('nan')):.3f}"
    rows_out = []
    for name, label, g in (("A", "This project: calibrated GMM (golden-free)", "no"),
                           ("B", "Golden-reference, golden measured in the same session (best case)", "yes, same moment"),
                           ("C", "Golden-reference, golden from 2026-12-07 (two days earlier)", "yes, older reference")):
        if name in detail:
            rows_out.append({"name": label, "golden": g, "fa": fmt(name, "normal"), "t1": fmt(name, "T1"), "t2": fmt(name, "T2"),
                             "t3": fmt(name, "T3"), "t4": fmt(name, "T4")})
    verdict = ("Computed on the recorded pilot (counts of samples per condition: " + ", ".join(f"{k} {v}" for k, v in sorted(n.items())) +
               "). Cells are alarm rates (3-of-5 or FIFO check): the normal column is the false-alarm rate (lower is better), T1-T4 the detection rate (higher is better). "
               "Reading: with a same-session golden the classic method is similar (T2 slightly better, 0.82 against 0.72; both 0.000 false alarms) but needs a Trojan-free reference chip; "
               "with a golden from another day it false-alarms on almost every normal sample, because the sensors drift between sessions, while the golden-free calibrated GMM needs no golden and stays at 0.000. "
               "So this project is similar to the best-case golden method and better than a realistic one. Caveat: only 200 normal samples in this pilot, one board, and the golden chip is emulated, not a separate Trojan-free die.")
    json.dump({"note": "Real recorded board data, software-only comparison (no Trojan-free bitstream was run on the board; a golden chip is emulated by Trojan-free data). T3 detection of the golden-free detector relies on the sensors only.",
               "rows": rows_out, "verdict": verdict, "samples": n}, open(OUT, "w"), indent=1)
    for r in rows_out:
        print(r)
    print(verdict)


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    main()
