"""Which Trojan is active? A second stage after the anomaly detector (PC side).

Stage 1 (gmm_model.py) answers "normal or anomaly" from the ring-oscillator counts.
Stage 2 (this file) answers "which of T1..T4 are present" with one yes/no output per
Trojan (so combinations such as T1+T3 are handled). Inputs, per sample:
  * the 7 sensor differences (feature set B, scaled on NORMAL data),
  * their mean and standard deviation over the last W samples of the same block
    (a steady Trojan gives a steady shift, T2 gives bursts),
  * the FIFO read-back error rate (data_mismatch / data_checked) and its trailing mean.

T4 does not change power; it is decided ONLY by the read-back rule (error rate > 0).
T1..T3 come from a random forest trained on labelled Trojan samples. Honest limits:
  * the classifier needs labelled Trojan data (the test sessions of the collection plan),
    so it is evaluated by leaving one session out at a time;
  * T1 and T2 may be hard to separate; the real accuracy is unknown until real data exist;
  * synthetic data say nothing about hardware.
Model files are written with joblib: only load files you created yourself.
"""
import re

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import precision_recall_fscore_support

from preprocess import Scaler, raw_features

TROJANS = ("T1", "T2", "T3", "T4")
W = 8
N_FEATURES = 7 * 3 + 2


def truth(row):
    """Which Trojans were armed in this block, from the condition name."""
    present = {int(x) for x in re.findall(r"T(\d)", row["condition"])}
    return np.array([int(i + 1 in present) for i in range(4)])


def _key(row):
    return (row["session_id"], row["workload_id"], row["condition"], row["intensity"])


def error_rate(row):
    checked = int(row.get("data_checked", 0) or 0)
    bad = int(row.get("data_mismatch", 0) or 0)
    return bad / checked if checked > 0 else 0.0


def features(rows, scaler):
    """Feature matrix, one row per sample. Rows must be in time order inside each block."""
    n = len(rows)
    b = scaler.transform(raw_features(rows, "B"))
    rates = np.array([error_rate(r) for r in rows])
    keys = [_key(r) for r in rows]
    out = np.zeros((n, N_FEATURES))
    start = 0
    for i in range(n):
        if keys[i] != keys[start]:
            start = i                              # never average across a block boundary
        lo = max(start, i - W + 1)
        seg = b[lo:i + 1]
        out[i, 0:7] = b[i]
        out[i, 7:14] = seg.mean(axis=0)
        out[i, 14:21] = seg.std(axis=0)
        out[i, 21] = rates[i]
        out[i, 22] = rates[lo:i + 1].mean()
    return out


def usable(rows):
    """Samples with a clear truth: normal blocks, or Trojan blocks where a payload was on."""
    return [r for r in rows if r["condition"] == "normal" or r["label"] == 1]


class IdentModel:
    def __init__(self, seed=0):
        self.scaler = None
        self.forest = RandomForestClassifier(n_estimators=150, min_samples_leaf=3, class_weight="balanced",
                                             random_state=seed, n_jobs=-1)

    def fit(self, train_rows, normal_rows):
        self.scaler = Scaler().fit(raw_features(normal_rows, "B"))
        rows = usable(train_rows)
        y = np.vstack([truth(r) for r in rows])
        self.forest.fit(features(rows, self.scaler), y)
        return self

    def predict_features(self, x):
        """Return (decision 0/1 per Trojan, probability per Trojan)."""
        proba = np.zeros((len(x), 4))
        self.forest.n_jobs = 1 if len(x) < 1000 else -1      # one sample at a time (live use): no thread start-up cost
        for j, p in enumerate(self.forest.predict_proba(x)):
            classes = list(self.forest.classes_[j])
            if 1 in classes:
                proba[:, j] = p[:, classes.index(1)]
        pred = (proba >= 0.5).astype(int)
        pred[:, 3] = (x[:, 22] > 0).astype(int)    # T4 only from the data read-back rule
        proba[:, 3] = np.where(x[:, 22] > 0, 1.0, 0.0)
        return pred, proba

    def predict(self, rows):
        return self.predict_features(features(rows, self.scaler))


def save(model, path):
    import os
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump(model, path)


def load(path):
    return joblib.load(path)


def evaluate_loso(test_rows, normal_rows):
    """Leave-one-session-out evaluation over the Trojan test sessions.
    Returns None if fewer than two sessions are available."""
    rows = usable(test_rows)
    sessions = sorted({r["session_id"] for r in rows if r["condition"] != "normal"})
    if len(sessions) < 2:
        return None
    y_true, y_pred, conds = [], [], []
    for held in sessions:
        train = [r for r in rows if r["session_id"] != held]
        test = [r for r in rows if r["session_id"] == held]
        model = IdentModel().fit(train, normal_rows)
        pred, _ = model.predict(test)
        y_true.append(np.vstack([truth(r) for r in test]))
        y_pred.append(pred)
        conds += [r["condition"] for r in test]
    y_true, y_pred = np.vstack(y_true), np.vstack(y_pred)
    p, r_, f, s = precision_recall_fscore_support(y_true, y_pred, zero_division=0)
    exact = (y_true == y_pred).all(axis=1)
    conds = np.array(conds)
    per_cond = {c: float(exact[conds == c].mean()) for c in sorted(set(conds))}
    active = conds != "normal"
    return {"sessions": sessions, "n": len(conds), "precision": p, "recall": r_, "f1": f, "support": s,
            "exact_all": float(exact.mean()), "exact_trojan": float(exact[active].mean()),
            "per_condition": per_cond}


def report_lines(res):
    if res is None:
        return ["Identity: not evaluated (needs at least two Trojan test sessions)."]
    out = [f"IDENTITY (which Trojan), leave-one-session-out over {len(res['sessions'])} sessions, {res['n']} samples",
           f"{'Trojan':8s}{'precision':>10s}{'recall':>9s}{'F1':>7s}{'support':>9s}"]
    for i, t in enumerate(TROJANS):
        out.append(f"{t:8s}{res['precision'][i]:10.3f}{res['recall'][i]:9.3f}{res['f1'][i]:7.3f}{int(res['support'][i]):9d}")
    out.append(f"exact match of the whole Trojan set: Trojan samples {res['exact_trojan']:.3f}, all samples {res['exact_all']:.3f}")
    out.append("exact match by condition: " + ", ".join(f"{c} {v:.2f}" for c, v in res["per_condition"].items()))
    out.append("T4 is decided only by the FIFO read-back rule; T1..T3 by the random forest.")
    return out
