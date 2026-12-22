"""Hardware evaluation with a calibration against known-normal samples (written 2026-12-08).

Why: the real board's sensor baseline moves between sessions and days (raw counts differed by
about 10 % between 2026-12-07 and 12-08), which makes a GMM trained on other sessions flag normal
data. Every group of samples is aligned to a common reference using ONLY the first N known-normal
samples of that group (taken before any Trojan is armed in the group):

    counts' = counts - mean(first N normal counts of the group) + reference
    reference = mean of those baselines over the TRAINING groups

CAL_MODE=session (default): group = session, N = 400 (block after the 60 s warm-up).
CAL_MODE=block:             group = (session, workload, intensity level), N = 200 (the normal block
                            that opens every level in the collection plan).

Everything else is evaluate_hardware.py unchanged (same GMM, features, threshold rule, identity
stage). The calibration samples of validation and test groups are removed from scoring. Output goes
to separate folders; nothing is overwritten.

Limit: it removes a constant offset per group. It cannot remove a change inside a group, and it
needs a known-normal stretch at the start of each group.
"""
import os
import sys

import numpy as np

import evaluate_hardware as eh
from common import ROOT

MODE = os.environ.get("CAL_MODE", "session")
N_CAL = 400 if MODE == "session" else 200
SUFFIX = "" if MODE == "session" else "_block"
_cache = {}
MODEL_DIR = os.path.join(ROOT, "reports", "hardware_model_calibrated" + SUFFIX)


def key_of(r):
    if MODE == "session":
        return r["session_id"]
    return (r["session_id"], r["workload_id"], r["intensity"])


def _baselines(rows):
    by = {}
    for r in rows:
        by.setdefault(key_of(r), []).append(r)
    base = {}
    for k, rs in by.items():
        normal = sorted((r for r in rs if r["condition"] == "normal" and r["label"] == 0),
                        key=lambda r: (float(r["time_ms"]), r["sample_seq"]))
        cal = normal[:N_CAL]
        if len(cal) < N_CAL // 2:
            raise SystemExit(f"group {k}: only {len(cal)} normal samples for calibration")
        base[k] = (np.mean([r["counts"] for r in cal], axis=0), {id(r) for r in cal})
    return base


def calibrated_load_many(folder, name):
    if not _cache:
        raw = {n: eh.load_many_orig(folder, n) for n in ("train", "validation", "test")}
        base = {}
        for n in raw:
            base.update(_baselines(raw[n][0]))
        ref = np.mean([base[k][0] for k in {key_of(r) for r in raw["train"][0]}], axis=0)
        import json
        os.makedirs(MODEL_DIR, exist_ok=True)
        with open(os.path.join(MODEL_DIR, "calibration.json"), "w") as f:
            json.dump({"mode": MODE, "n_cal": N_CAL, "reference": [float(x) for x in ref]}, f, indent=1)
        print("calibration mode", MODE, "reference counts", np.round(ref).astype(int).tolist())
        for n, (rows, reports) in raw.items():
            out = []
            for r in rows:
                b, cal_ids = base[key_of(r)]
                if n != "train" and id(r) in cal_ids:
                    continue                                  # calibration samples are not scored
                r["counts"] = r["counts"] - b + ref
                out.append(r)
            shifts = [int(np.abs(base[k][0] - ref).max()) for k in {key_of(r) for r in out}]
            print(f"  {n}: groups {len(shifts)}, max offset removed per group (counts): "
                  f"median {int(np.median(shifts))}, max {max(shifts)}")
            _cache[n] = (out, reports)
    return _cache[name]


def main():
    eh.load_many_orig = eh.load_many
    eh.load_many = calibrated_load_many
    model_dir = os.path.join(ROOT, "reports", "hardware_model_calibrated" + SUFFIX)
    defaults = {
        "--out": os.path.join(ROOT, "reports", "hardware_evaluation_calibrated" + SUFFIX),
        "--model": os.path.join(model_dir, "gmm.joblib"),
        "--ident-model": os.path.join(model_dir, "identify.joblib"),
    }
    for k, v in defaults.items():
        if k not in sys.argv:
            sys.argv += [k, v]
    os.makedirs(model_dir, exist_ok=True)
    eh.main()


if __name__ == "__main__":
    main()

