"""SYNTHETIC ring-oscillator data. NOT MEASUREMENTS.

RTL simulation cannot predict how a Trojan changes a ring oscillator's
frequency (it has no supply voltage or temperature). This script therefore
uses an ASSUMED model so that the processing and GMM code can be developed
and tested. Every detection result obtained from this data follows from the
assumptions below, in particular from EFFECT_SIGMA.

Model for sensor i:
    count_i = nominal_i
              * (1 + common drift + temperature term + supply term + workload_i)
              - effect * sigma_i * sum over active Trojans( strength * weight_i )
              + independent noise (sigma_i)

effect = assumed count drop, in units of the per-sensor noise, that a T1
payload at full intensity causes on the nearest sensor.
"""
import argparse
import os

import numpy as np

from common import ROOT, SENSORS, condition_name, write_csv

# --- ASSUMPTIONS (not derived from any measurement) --------------------------
NOMINAL = np.array([61200, 60150, 59300, 58700, 57600, 56900, 56100, 55400], float)
NOISE_SIGMA = 12.0                       # counts, independent per sensor
COMMON_SIGMA = 4e-4                      # relative drift shared by all sensors
TEMP_COEFF = -1.0e-4                     # relative change per degree C
VCC_COEFF = 0.8                          # relative change per volt around 1.0
# spatial weight: sensors 0-3 are near the payload region, 4-7 farther
SPATIAL = {
    0: np.array([1.00, 0.90, 0.85, 0.80, 0.35, 0.30, 0.30, 0.25]),   # T1
    1: np.array([0.85, 0.95, 0.70, 0.90, 0.30, 0.30, 0.25, 0.25]),   # T2
    2: np.array([0.45, 0.40, 0.55, 0.50, 0.80, 0.45, 0.70, 0.40]),   # T3 (BRAM columns)
    3: np.zeros(8),                                                   # T4: no extra switching
}
# strength relative to full-intensity T1
STRENGTH = {0: 1.00, 1: 0.50, 2: 0.45, 3: 0.0}   # T2: bits are on about half the time
INTENSITY_SCALE = [0.125, 0.25, 0.5, 1.0]         # proportional to active resources
WORKLOAD_OFFSET = {0: np.zeros(8),
                   1: 1e-4 * np.array([-1.0, -0.8, -0.9, -0.7, -0.4, -0.3, -0.4, -0.3])}

CONDITIONS = [0b0000, 0b0001, 0b0010, 0b0100, 0b1000,          # off, T1..T4
              0b0011, 0b0101, 0b0110, 0b1101, 0b1111]          # combinations


def session(rng, effect, session_id, split, conditions, per_block, temp_base, intensity_list):
    rows = []
    sess_offset = rng.normal(0, 2e-4, 8)          # power-up to power-up difference
    common, temp, seq = 0.0, temp_base, 0
    for workload in (0, 1):
        for intensity in intensity_list:
            # normal and Trojan blocks are interleaved in random order
            order = rng.permutation(conditions)
            for mask in order:
                for _ in range(per_block):
                    seq += 1
                    common = 0.995 * common + rng.normal(0, COMMON_SIGMA * 0.1)
                    temp += rng.normal(0, 0.03) + 0.002 * (temp_base - temp)
                    vcc = 1.0 + rng.normal(0, 8e-5)
                    rel = (common + TEMP_COEFF * (temp - 40.0) + VCC_COEFF * (vcc - 1.0)
                           + WORKLOAD_OFFSET[workload] + sess_offset)
                    counts = NOMINAL * (1.0 + rel)
                    on = False
                    for t in range(4):
                        if mask & (1 << t):
                            on = True
                            counts = counts - (effect * NOISE_SIGMA * STRENGTH[t]
                                               * INTENSITY_SCALE[intensity] * SPATIAL[t])
                    counts = np.rint(counts + rng.normal(0, NOISE_SIGMA, 8)).astype(int)
                    # ASSUMED FIFO read-back check: about 500 bytes per sample, 80 % wrong while T4 acts
                    checked = 500 + (seq * 37) % 101
                    mism = int(0.8 * checked) if (int(mask) & 8) else 0
                    row = {
                        "source": "synthetic", "board_id": "none", "session_id": session_id,
                        "split_hint": split, "sample_seq": seq,
                        "time_ms": round(seq * 5.243, 3), "workload_id": workload,
                        "condition": condition_name(int(mask)), "window_log2": 16,
                        "temp_c": round(temp, 2), "vccint_v": round(vcc, 4),
                        "armed_mask": int(mask), "payload_on_any": int(on),
                        "payload_on_all": int(on), "state_changed": 0,
                        "intensity": intensity, "forced": int(on), "events": 0,
                        "fault": 0, "data_mismatch": mism, "data_checked": checked, "label": int(on),
                    }
                    row.update({s: int(c) for s, c in zip(SENSORS, counts)})
                    rows.append(row)
    return rows


def generate(effect, seed, out_dir):
    rng = np.random.default_rng(seed)
    train, val, test = [], [], []
    for k in range(6):
        train += session(rng, effect, f"train{k}", "train", [0], 400, 38 + 1.5 * k, [3])
    for k in range(3):
        val += session(rng, effect, f"val{k}", "validation", [0], 400, 39 + 2.5 * k, [3])
    for k in range(3):
        test += session(rng, effect, f"test{k}", "test", CONDITIONS, 40, 40 + 2.0 * k, [0, 1, 2, 3])
    # operating condition never seen in training: warmer
    test += session(rng, effect, "test_hot", "test_hot", CONDITIONS, 40, 62.0, [3])
    for name, rows in (("train", train), ("validation", val), ("test", test)):
        write_csv(os.path.join(out_dir, f"{name}.csv"), rows)
    return len(train), len(val), len(test)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--effect", type=float, default=4.0, help="assumed T1 effect in noise sigmas")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "simulated"))
    a = ap.parse_args()
    n = generate(a.effect, a.seed, a.out)
    print(f"SYNTHETIC data written to {a.out}: train {n[0]}, validation {n[1]}, test {n[2]} rows "
          f"(assumed effect {a.effect} sigma)")

