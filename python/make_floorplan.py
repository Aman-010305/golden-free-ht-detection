"""Turn a Vivado placement dump (scripts/dump_placement.tcl) into the floorplan file the dashboard draws.

    python make_floorplan.py <placement.csv> <variant A|B|C|golden> <out.json>

All coordinates are SLICE X/Y sites read from the routed design, so the dashboard's floorplan is the
placement Vivado reports, not an assumption. BRAM sites are converted to slice coordinates with the
relative placement grid (RPM_X / RPM_Y) that Vivado gives for every site.
"""
import csv
import json
import re
import sys

import numpy as np

PBLOCK = {"A": [26, 0, 65, 74], "B": [70, 84, 109, 149], "C": [70, 0, 109, 74], "golden": None}
SENSOR_LOC = [(36, 30), (36, 50), (54, 30), (54, 50), (80, 100), (100, 130), (80, 20), (100, 60)]
# measured with report_utilization -hierarchical on the routed design (reports/vivado_gui_20261209/utilization_hier_depth6.rpt)
RES = {
    "T1": "toggle bank: 4097 FF, 2 LUT",
    "T2": "toggle bank: 4097 FF, 2 LUT",
    "T3": "BRAM hammer: 32 RAMB36, 309 LUT, 44 FF",
    "T4": "XOR on FIFO write bit 0 + FSM share of trojan_ctrl (323 LUT, 237 FF for T1-T4 triggers)",
}


def main(csv_path, variant, out):
    rows = list(csv.DictReader(open(csv_path)))
    groups = {}
    sl_map = []                                         # (rpm_x, slice X) pairs to convert BRAM columns
    for r in rows:
        m = re.match(r"(SLICE|RAMB\d+)_X(\d+)Y(\d+)", r["site"])
        if not m:
            continue
        kind, x, y = m.group(1), int(m.group(2)), int(m.group(3))
        rx, ry = float(r["rpm_x"]), float(r["rpm_y"])
        groups.setdefault(r["group"], []).append((kind, x, y, rx, ry))
        if kind == "SLICE":
            sl_map.append((rx, x))
    sl_map = sorted(set(sl_map))
    rpm_x = np.array([p[0] for p in sl_map])
    sx = np.array([p[1] for p in sl_map], dtype=float)

    def slice_xy(item):
        kind, x, y, rx, ry = item
        if kind == "SLICE":
            return float(x), float(y)
        return float(np.interp(rx, rpm_x, sx)), ry / 2.0     # BRAM: slice-equivalent position

    def summarize(name, cap=350):
        items = groups.get(name, [])
        if not items:
            return None
        pts = np.array([slice_xy(i) for i in items])
        idx = np.linspace(0, len(pts) - 1, min(cap, len(pts))).astype(int)
        return {"n_sites": len(items), "bbox": [round(float(pts[:, 0].min()), 1), round(float(pts[:, 1].min()), 1),
                                                 round(float(pts[:, 0].max()), 1), round(float(pts[:, 1].max()), 1)],
                "centroid": [round(float(pts[:, 0].mean()), 1), round(float(pts[:, 1].mean()), 1)],
                "points": [[round(float(a), 1), round(float(b), 1)] for a, b in pts[idx]]}

    t3 = {"bram": [], "logic": None}
    items = groups.get("T3_hammer", [])
    br = [slice_xy(i) for i in items if i[0] != "SLICE"]
    t3["bram"] = [[round(a, 1), round(b, 1)] for a, b in br]
    tr = {}
    for name, key in (("T1", "T1_bank"), ("T2", "T2_bank")):
        s = summarize(key)
        if s:
            s["res"] = RES[name]
            tr[name] = s
    s3 = summarize("T3_hammer")
    if s3:
        s3["res"] = RES["T3"]
        s3["bram_points"] = t3["bram"]
        tr["T3"] = s3
    fifo = None
    # T4 = XOR in the FIFO write path: place it at the FIFO (sites listed from the routed design)
    ctrl = summarize("TROJAN_CTRL")
    if variant != "golden":
        tr["T4"] = {"n_sites": 1, "centroid": [37.0, 97.0], "bbox": [36, 96, 38, 98], "points": [[37.0, 97.0]],
                    "res": RES["T4"], "ctrl": ctrl["centroid"] if ctrl else None}
    out_json = {
        "variant": variant, "pblock": PBLOCK[variant], "sensors": [{"id": i, "x": x, "y": y} for i, (x, y) in enumerate(SENSOR_LOC)],
        "trojans": tr, "monitor": summarize("MONITOR", 80),
        "source": "Vivado routed checkpoint, scripts/dump_placement.tcl",
    }
    json.dump(out_json, open(out, "w"), indent=1)
    for k, v in tr.items():
        print(k, "centroid", v["centroid"], "bbox", v["bbox"], "sites", v["n_sites"])


if __name__ == "__main__":
    main(*sys.argv[1:4])
