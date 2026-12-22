"""Does a slow 3-of-20 alarm stay quiet on a long normal run when rolling re-calibration is used?
Real data: 12-08 normal-only run (data/hardware/normal_long). Same GMM, same threshold, same gating as detect_live.py
(--recal-tau 10000). Written 2026-12-09. Output: reports/identification_study_20261209/slow_alarm_normal_long.txt"""
import os
from collections import deque

import numpy as np

import gmm_model as gm
from common import ROOT, load_csv

MD = os.path.join(ROOT, "reports", "hardware_model_calibrated_block")
import json
ref = np.array(json.load(open(os.path.join(MD, "calibration.json")))["reference"])
model = gm.load(os.path.join(MD, "gmm.joblib"))
rows, _ = load_csv(os.path.join(ROOT, "data", "hardware", "normal_long", "normal_long_20261208.csv"))
raw_counts = np.vstack([r["counts"] for r in rows])
shift = raw_counts[:200].mean(axis=0) - ref
rows = rows[200:]
raw_counts = raw_counts[200:]
a = 1.0 / 10000
sc, g, thr = model["scaler"], model["gmm"], model["threshold"]
# score in blocks; shift is piecewise constant over 50 samples (feature B removes any common offset anyway)
BLK = 50
raw_flags = np.zeros(len(rows), dtype=int)
f5, f20 = deque(maxlen=5), deque(maxlen=20)
a5 = a20 = 0
last_raw = 0
for s in range(0, len(rows), BLK):
    c = raw_counts[s:s + BLK] - shift
    d = (c - c.mean(axis=1, keepdims=True))[:, :7]
    sco = g.score_samples(sc.transform(d))
    for j, v in enumerate(sco):
        r = int(v < thr)
        raw_flags[s + j] = r
        f5.append(r); f20.append(r)
        k5 = sum(f5) >= 3; k20 = sum(f20) >= 3
        a5 += k5; a20 += k20
        if not r and not k5:
            shift = (1 - a) * shift + a * (raw_counts[s + j] - ref)
n = len(rows)
txt = (f"12-08 normal-only run, REAL FPGA DATA, {n} samples, rolling re-calibration tau 10000\n"
       f"raw anomaly rate {raw_flags.mean():.4f}\n3-of-5 alarm rate {a5 / n:.4f}\n3-of-20 alarm rate {a20 / n:.4f}\n")
print(txt)
open(os.path.join(ROOT, "reports", "identification_study_20261209", "slow_alarm_normal_long.txt"), "w").write(txt)
