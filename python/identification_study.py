"""Why is T1 named 'T2, T3' live, and why is T2 weak?  (written 2026-12-09)

Data and roles (nothing is tuned on the data it is finally reported on):
  fit      : 12-07 hardware test sessions s9-s11 (forced Trojan blocks, 3 workloads/levels), block-calibrated
  model selection / validation : leave-one-session-out on the fit data, and live run A
                                 (data/hardware/raw/demo_raw_pilot_20261209.log, raw UART recording, 2026-12-09 morning)
  FINAL independent test (looked at once, after the choice) : live run B
                                 (data/hardware/raw/dashboard_live_20261209_1124.log, 2026-12-09 11:24)
Both live runs are REAL FPGA DATA from the same board on a different day than the fit data; run A and run B are
the same day and the same firmware schedule, so they are not fully independent of each other.

Candidates for the identification stage (anomaly GMM, K=3 and threshold are NOT changed):
  M0  shipped model (random forest on 23 features)
  M1  same forest, trained with amplitude-augmented copies of the Trojan blocks (shift from the normal reference
      scaled by 0.35, 0.6, 1.0): the measured Trojan effect size differs by day (12-07 pilot vs 12-09 live), so the
      classifier should not depend on the exact amplitude.
Also evaluated: a 'slow' 3-of-20 alarm next to the 3-of-5 alarm (T2 only acts in some sample windows).
Output: reports/identification_study_20261209/
"""
import copy
import json
import os
import sys

os.environ["CAL_MODE"] = "block"
import numpy as np
from sklearn.metrics import precision_recall_fscore_support

import evaluate_calibrated as ec
import evaluate_hardware as eh
import gmm_model as gm
import identify as idn
from collect_uart import parse_line
from common import ROOT, load_csv

OUT = os.path.join(ROOT, "reports", "identification_study_20261209")
MODEL_DIR = os.path.join(ROOT, "reports", "hardware_model_calibrated_block")
os.makedirs(OUT, exist_ok=True)
log = open(os.path.join(OUT, "study.txt"), "w", encoding="utf-8")


def P(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    log.write(s + "\n")


cal = json.load(open(os.path.join(MODEL_DIR, "calibration.json")))
REF = np.array(cal["reference"])
gmm = gm.load(os.path.join(MODEL_DIR, "gmm.joblib"))
shipped = idn.load(os.path.join(MODEL_DIR, "identify.joblib"))

eh.load_many_orig = eh.load_many
folder = os.path.join(ROOT, "data", "hardware")
tr, _ = ec.calibrated_load_many(folder, "train")
va, _ = ec.calibrated_load_many(folder, "validation")
te, _ = ec.calibrated_load_many(folder, "test")


def load_live(path, tag):
    rows = []
    for ln in open(path, errors="replace"):
        r = parse_line(ln, "pynqz2_1")
        if r is None:
            continue
        r["counts"] = np.array([r[f"ro{i}"] for i in range(8)], dtype=float)
        r["session_id"] = tag
        if r["fault"] or r["label"] not in (0, 1):
            continue
        rows.append(r)
    base = np.mean([r["counts"] for r in rows if r["condition"] == "normal"][:200], axis=0)
    out = []
    n_norm = 0
    for r in rows:
        if r["condition"] == "normal":
            n_norm += 1
            if n_norm <= 200:
                continue                                   # calibration samples are not scored
        r["counts"] = r["counts"] - base + REF
        out.append(r)
    return out


runA = load_live(os.path.join(ROOT, "data", "hardware", "raw", "demo_raw_pilot_20261209.log"), "liveA")
runB = load_live(os.path.join(ROOT, "data", "hardware", "raw", "dashboard_live_20261209_1124.log"), "liveB")
P("fit/test rows 12-07:", len(te), "| live A:", len(runA), "| live B:", len(runB))
for tag, rr in (("A", runA), ("B", runB)):
    P(f"live {tag} per condition:", {c: sum(1 for r in rr if r["condition"] == c) for c in sorted({r['condition'] for r in rr})})


class Aug(idn.IdentModel):
    FACTORS = (0.35, 0.6, 1.0)

    def fit(self, train_rows, normal_rows):
        self.scaler = idn.Scaler().fit(idn.raw_features(normal_rows, "B"))
        rows = idn.usable(train_rows)
        aug = []
        for f in self.FACTORS:
            for r in rows:
                q = dict(r)
                q["counts"] = REF + f * (r["counts"] - REF) if r["label"] == 1 else r["counts"].copy()
                q["session_id"] = f"{r['session_id']}_a{f}"
                aug.append(q)
        y = np.vstack([idn.truth(r) for r in aug])
        self.forest.fit(idn.features(aug, self.scaler), y)
        return self


def decide(model, rows):
    pred, proba = model.predict(rows)
    return pred


def metrics(rows, pred, title):
    y = np.vstack([idn.truth(r) for r in rows])
    p, r_, f, s = precision_recall_fscore_support(y, pred, zero_division=0)
    P(f"  {title}: " + "  ".join(f"T{i+1} P{p[i]:.2f} R{r_[i]:.2f} F1 {f[i]:.2f}" for i in range(4)))
    conds = np.array([r["condition"] for r in rows])
    ex = (y == pred).all(axis=1)
    P("     exact set match by condition: " + ", ".join(f"{c} {ex[conds == c].mean():.2f}" for c in sorted(set(conds))))
    return {"precision": p.tolist(), "recall": r_.tolist(), "f1": f.tolist(),
            "exact": {c: float(ex[conds == c].mean()) for c in sorted(set(conds))}}


def label_set(v):
    s = "+".join(f"T{i+1}" for i in range(4) if v[i])
    return s or "normal"


def confusion(rows, pred, conds):
    names = ["normal", "T1", "T2", "T3", "T4", "other"]
    m = np.zeros((len(conds), len(names)), dtype=int)
    for r, p in zip(rows, pred):
        if r["condition"] not in conds:
            continue
        s = label_set(p)
        m[conds.index(r["condition"]), names.index(s) if s in names else 5] += 1
    return names, m


results = {}
# -------- LOSO on 12-07 (validation of the model choice) --------
P("\n=== 1. leave-one-session-out on the 12-07 hardware test sessions (validation, REAL FPGA DATA) ===")
rowsU = idn.usable(te)
sessions = sorted({r["session_id"] for r in rowsU if r["condition"] != "normal"})
for name, cls in (("M0", idn.IdentModel), ("M1", Aug)):
    yt, yp = [], []
    allrows = []
    for held in sessions:
        m = cls().fit([r for r in rowsU if r["session_id"] != held], tr)
        t = [r for r in rowsU if r["session_id"] == held]
        yp.append(decide(m, t))
        allrows += t
    yp = np.vstack(yp)
    results[f"loso_{name}"] = metrics(allrows, yp, f"{name} LOSO")

# -------- shipped/aug models trained on all 12-07 sessions, evaluated on live runs --------
mods = {"M0": shipped, "M1": Aug().fit(rowsU, tr)}
conf = {}
for tag, rr in (("A", runA), ("B", runB)):
    P(f"\n=== 2{'ab'[tag == 'B']}. live run {tag} (REAL FPGA DATA, {'validation / selection' if tag == 'A' else 'FINAL independent test'}) ===")
    for name, m in mods.items():
        pr = decide(m, rr)
        results[f"live{tag}_{name}"] = metrics(rr, pr, f"{name} on live {tag}")
        conf[f"live{tag}_{name}"] = confusion(rr, pr, ["normal", "T1", "T2", "T3", "T4"])
        names, cm = conf[f"live{tag}_{name}"]
        P("     confusion (rows scheduled, cols predicted set):", names)
        for c, row in zip(["normal", "T1", "T2", "T3", "T4"], cm):
            P(f"       {c:6s} {row.tolist()}")

# -------- why: effect size by day --------
P("\n=== 3. Trojan effect on feature B (mean shift, sigma units of normal data), calibrated ===")
sc = shipped.scaler
def mb(rows, c):
    rs = [r for r in rows if r["condition"] == c and r["label"] == 1]
    return np.round(sc.transform(idn.raw_features(rs, "B")).mean(0), 1).tolist() if rs else None
for c in ("T1", "T2", "T3"):
    P(f"  {c}  12-07 sessions s9-11 level 3: {mb([r for r in te if r['intensity'] == '3' or r['intensity'] == 3], c)}")
    P(f"  {c}  12-09 live A: {mb(runA, c)}")
    P(f"  {c}  12-09 live B: {mb(runB, c)}")

# -------- anomaly alarms: 3-of-5 and slow 3-of-20 --------
P("\n=== 4. anomaly alarms (GMM K=3 threshold %.3f unchanged) ===" % gmm["threshold"])
def alarms(rows):
    raw = gm.predict(gmm, rows)
    return raw, gm.m_of_n(rows, raw, 3, 5), gm.m_of_n(rows, raw, 3, 20)
nl, _ = load_csv(os.path.join(ROOT, "data", "hardware", "normal_long", "normal_long_20261208.csv"))
base = np.mean([r["counts"] for r in nl[:200]], axis=0)
nl = [dict(r, counts=r["counts"] - base + REF) for r in nl[200:]]
for r in nl:
    r["session_id"] = "nl"
res = {}
for tag, rows in (("validation normal (12-07)", va), ("12-08 long normal run, calibrated once (no re-cal)", nl),
                  ("live A", runA), ("live B", runB), ("12-07 test T2 only", [r for r in te if r["condition"] == "T2"]),
                  ("12-07 test T1 only", [r for r in te if r["condition"] == "T1"]),
                  ("12-07 test T3 only", [r for r in te if r["condition"] == "T3"])):
    raw, a5, a20 = alarms(rows)
    conds = np.array([r["condition"] for r in rows])
    for c in sorted(set(conds)):
        m = conds == c
        P(f"  {tag:50s} {c:6s} n={m.sum():6d} raw {raw[m].mean():.3f}  3of5 {a5[m].mean():.3f}  3of20 {a20[m].mean():.3f}")
        res[f"{tag}|{c}"] = [int(m.sum()), float(raw[m].mean()), float(a5[m].mean()), float(a20[m].mean())]
results["alarms"] = res
json.dump(results, open(os.path.join(OUT, "results.json"), "w"), indent=1)
json.dump({k: {"names": v[0], "matrix": v[1].tolist()} for k, v in conf.items()}, open(os.path.join(OUT, "confusion.json"), "w"), indent=1)
P("\nsaved", OUT)

