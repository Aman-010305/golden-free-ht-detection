"""Preprocessing and features. Everything is fitted on TRAINING data only.

Feature sets
  A  the 8 sensor counts, standardized
  B  counts minus the mean of the 8 sensors, first 7 only, standardized.
     Removes drift common to all sensors. All 8 differences sum to zero, so
     using all 8 would make the covariance matrix singular.
  C  B averaged over a trailing window of AVG samples (same session,
     workload, condition and intensity only). Reduces noise, adds delay.
"""
import numpy as np

from common import matrix

AVG = 8
FEATURE_SETS = ("A", "B", "C")


def raw_features(rows, feature_set):
    x = matrix(rows)
    if feature_set == "A":
        return x
    d = x - x.mean(axis=1, keepdims=True)
    d = d[:, :7]
    if feature_set == "B":
        return d
    out = np.empty_like(d)
    keys = [(r["session_id"], r["workload_id"], r["condition"], r["intensity"]) for r in rows]
    start = 0
    for i in range(len(rows)):
        if keys[i] != keys[start]:
            start = i                      # never average across a block boundary
        lo = max(start, i - AVG + 1)
        out[i] = d[lo:i + 1].mean(axis=0)
    return out


class Scaler:
    def fit(self, x):
        self.mean = x.mean(axis=0)
        self.std = x.std(axis=0, ddof=1)
        if np.any(self.std <= 0):
            raise ValueError("a feature is constant in the training data")
        return self

    def transform(self, x):
        return (x - self.mean) / self.std


def statistics(rows):
    """Descriptive statistics of the raw counts (for reports and plots)."""
    x = matrix(rows)
    return {"mean": x.mean(axis=0), "variance": x.var(axis=0, ddof=1),
            "std": x.std(axis=0, ddof=1), "min": x.min(axis=0), "max": x.max(axis=0),
            "correlation": np.corrcoef(x.T)}


def check_no_leakage(train, val, test):
    """Sessions must not be shared between the three sets."""
    a = {r["session_id"] for r in train}
    b = {r["session_id"] for r in val}
    c = {r["session_id"] for r in test}
    if a & b or a & c or b & c:
        raise ValueError("session appears in more than one data set (leakage)")
    if any(r["label"] != 0 for r in train + val):
        raise ValueError("training/validation data must contain only normal samples")
