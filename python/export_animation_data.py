"""Export the measured board data used by the 3D animation (animation/data/).

Everything the animation shows as a number comes from here:
  - the two live board runs that were also replayed in Vivado
    (Trojan chip = bitstream A, golden chip = Trojan-free bitstream),
  - the position A/B/C comparison (reports/position_variants_20261210),
  - the RO sensor sites and payload regions from the constraints.
Run:  python python/export_animation_data.py
"""
import csv
import json
import os
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "animation", "data")
RUNS = {"trojan": "20261210_121354_board", "golden": "20261210_120623_board"}
THRESHOLD = -15.45


def export_run(key, run):
    rows = list(csv.DictReader(open(os.path.join(ROOT, "data", "hardware", "runs", run, "scores.csv"))))
    # calibrated clean mean: first 200 normal samples after 50 settling (same rule as the detector)
    normal = [r for r in rows if r["condition_commanded"] == "normal"][50:250]
    mean = [statistics.fmean(float(r[f"ro{i}"]) for r in normal) for i in range(8)]
    out = {
        "run": run, "chip": key, "threshold": THRESHOLD, "n": len(rows),
        "ro_mean": [round(m, 1) for m in mean],
        "cond": [], "armed": [], "payload": [], "ro": [], "score": [],
        "fast": [], "slow": [], "fifo": [], "found": [], "temp": [], "vcc": [],
    }
    for r in rows:
        out["cond"].append(r["condition_commanded"])
        out["armed"].append(int(r["armed_mask"]))
        out["payload"].append(int(r["payload_on"]))
        out["ro"].append([int(float(r[f"ro{i}"])) for i in range(8)])
        out["score"].append(round(float(r["gmm_score"]), 2))
        out["fast"].append(int(r["alarm_3of5"]))
        out["slow"].append(int(r["alarm_3of20"]))
        out["fifo"].append(int(r["t4_data_alarm"]))
        fm = r.get("found_mask") or "0"
        out["found"].append(int(fm))
        out["temp"].append(round(float(r["temp_c"]), 2) if r.get("temp_c") else None)
        out["vcc"].append(round(float(r["vccint_v"]), 4) if r.get("vccint_v") else None)
    # per-window summary (what the slides report)
    summ = {}
    for c in ("normal", "T1", "T2", "T3", "T4"):
        idx = [i for i, x in enumerate(out["cond"]) if x == c]
        if not idx:
            continue
        sc = sorted(out["score"][i] for i in idx)
        alarm = out["fifo"] if c == "T4" and key == "trojan" else out["fast"]
        summ[c] = {"samples": len(idx), "median_score": sc[len(sc) // 2],
                   "alarm_rate": round(sum(alarm[i] for i in idx) / len(idx), 4),
                   "first": idx[0], "last": idx[-1]}
    out["summary"] = summ
    with open(os.path.join(OUT, f"run_{key}.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(key, len(rows), summ)


def main():
    os.makedirs(OUT, exist_ok=True)
    for k, r in RUNS.items():
        export_run(k, r)
    var = json.load(open(os.path.join(ROOT, "reports", "position_variants_20261210", "variant_compare.json")))
    meta = {
        "ro_sites": [[36, 30], [36, 50], [54, 30], [54, 50], [80, 100], [100, 130], [80, 20], [100, 60]],
        "ro_note": "SLICE sites from constraints/ro_sensors.tcl; each RO = 1 NAND + 6 inverter LUTs (7 LUTs)",
        "positions": {
            "A": {"x": [26, 65], "y": [0, 74], "label": "left"},
            "B": {"x": [70, 109], "y": [84, 149], "label": "top-right"},
            "C": {"x": [70, 109], "y": [0, 74], "label": "bottom-right"},
        },
        "variants": {k: {kk: v[kk] for kk in ("run", "false_alarm_rate", "detection", "signature_counts") if kk in v}
                     for k, v in var.items() if k in ("A", "B", "C", "golden")},
        "utilization": {"LUT": [1840, 53200], "FF": [10237, 106400], "BRAM36": [32, 140],
                        "WNS_ns": 0.920, "WHS_ns": 0.018, "clock_MHz": 100},
        "live_detection": {"samples": 24233,
                           "fast": {"normal": 0.0001, "T1": 0.996, "T2": 0.739, "T3": 0.998, "T4": 0.007},
                           "any": {"normal": 0.005, "T1": 0.996, "T2": 0.992, "T3": 0.998, "T4": 0.986}},
        "sim_checks": {"testbench": "14/14", "sim_vs_board": "22/22"},
        "replay": {"trojan": {"samples": 14144, "mismatches": 0}, "golden": {"samples": 15483, "mismatches": 0}},
    }
    with open(os.path.join(OUT, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)
    print("meta written")


if __name__ == "__main__":
    main()
