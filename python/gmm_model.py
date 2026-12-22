"""One-class GMM: training on normal data, threshold, save/load, prediction."""
import argparse
import json
import os

import joblib
import numpy as np
from sklearn.mixture import GaussianMixture

from common import ROOT, load_csv
from preprocess import Scaler, raw_features

REG_COVAR = 1e-4
TARGET_FPR = 0.01
M_OF_N = (3, 5)


def train_model(train_rows, val_rows, feature_set, max_k=4, seed=0):
    scaler = Scaler().fit(raw_features(train_rows, feature_set))
    xt = scaler.transform(raw_features(train_rows, feature_set))
    xv = scaler.transform(raw_features(val_rows, feature_set))
    table = []
    models = {}
    for k in range(1, max_k + 1):
        g = GaussianMixture(n_components=k, covariance_type="full", reg_covar=REG_COVAR,
                            n_init=3, random_state=seed).fit(xt)
        models[k] = g
        table.append({"k": k, "bic": float(g.bic(xt)),
                      "val_loglik": float(g.score_samples(xv).mean())})
    # Selected on held-out NORMAL sessions, not on BIC: neighbouring samples are
    # correlated, so BIC favours components that fit single sessions.
    best_k = max(table, key=lambda r: r["val_loglik"])["k"]
    gmm = models[best_k]
    # threshold from NORMAL validation data only
    threshold = float(np.quantile(gmm.score_samples(xv), TARGET_FPR))
    max_threshold = float(np.quantile(max_component_score(gmm, xv), TARGET_FPR))
    return {"feature_set": feature_set, "scaler": scaler, "gmm": gmm, "k": best_k,
            "threshold": threshold, "max_threshold": max_threshold, "selection": table}


def max_component_score(gmm, x):
    """Hardware-friendly approximation: largest weighted component density."""
    d = x.shape[1]
    per = []
    for w, mu, u in zip(gmm.weights_, gmm.means_, gmm.precisions_cholesky_):
        y = (x - mu) @ u
        c = np.log(w) + np.log(np.diag(u)).sum() - 0.5 * d * np.log(2 * np.pi)
        per.append(c - 0.5 * (y * y).sum(axis=1))
    return np.max(np.vstack(per), axis=0)


def score(model, rows):
    x = model["scaler"].transform(raw_features(rows, model["feature_set"]))
    return model["gmm"].score_samples(x)          # log-likelihood


def predict(model, rows):
    """1 = anomaly."""
    return (score(model, rows) < model["threshold"]).astype(int)


def m_of_n(rows, raw, m=M_OF_N[0], n=M_OF_N[1]):
    """Filtered decision within one block of consecutive samples."""
    out = np.zeros_like(raw)
    keys = [(r["session_id"], r["workload_id"], r["condition"], r["intensity"]) for r in rows]
    start = 0
    for i in range(len(rows)):
        if keys[i] != keys[start]:
            start = i
        lo = max(start, i - n + 1)
        out[i] = int(raw[lo:i + 1].sum() >= m)
    return out


def save(model, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump(model, path)
    g = model["gmm"]
    export = {
        "feature_set": model["feature_set"], "k": model["k"],
        "scaler_mean": model["scaler"].mean.tolist(), "scaler_std": model["scaler"].std.tolist(),
        "weights": g.weights_.tolist(), "means": g.means_.tolist(),
        "precisions_cholesky": g.precisions_cholesky_.tolist(),
        "threshold_exact": model["threshold"], "threshold_max_component": model["max_threshold"],
    }
    with open(os.path.splitext(path)[0] + ".json", "w") as f:
        json.dump(export, f, indent=1)


def load(path):
    return joblib.load(path)


def main():
    ap = argparse.ArgumentParser(description="Train a model, or score unseen data with it.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--train", required=True)
    t.add_argument("--val", required=True)
    t.add_argument("--features", default="B", choices=["A", "B", "C"])
    t.add_argument("--model", default=os.path.join(ROOT, "reports", "model", "gmm.joblib"))
    p = sub.add_parser("predict")
    p.add_argument("--model", required=True)
    p.add_argument("--data", required=True)
    a = ap.parse_args()
    if a.cmd == "train":
        tr, _ = load_csv(a.train)
        va, _ = load_csv(a.val)
        if any(r["label"] for r in tr + va):
            raise SystemExit("training and validation files must contain normal data only")
        m = train_model(tr, va, a.features)
        save(m, a.model)
        print(f"saved {a.model}: features {a.features}, K={m['k']}, threshold {m['threshold']:.3f}")
    else:
        m = load(a.model)               # only load model files you created yourself
        rows, rep = load_csv(a.data)
        pred = predict(m, rows)
        print(f"{rep['kept']} samples, {pred.sum()} anomalous ({100 * pred.mean():.2f} %)")


if __name__ == "__main__":
    main()
