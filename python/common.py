"""Shared definitions: CSV format, loading, validation."""
import csv
import os

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SENSORS = [f"ro{i}" for i in range(8)]

COLUMNS = (
    ["source", "board_id", "session_id", "split_hint", "sample_seq", "time_ms",
     "workload_id", "condition", "window_log2", "temp_c", "vccint_v"]
    + SENSORS
    + ["armed_mask", "payload_on_any", "payload_on_all", "state_changed",
       "intensity", "forced", "events", "fault", "data_mismatch", "data_checked", "label"]
)

# data_mismatch / data_checked: FIFO bytes read back wrong / bytes checked since the previous
# sample (ARM read-back check; a Trojan T4 flips bit 0). Older CSV files without them load as 0.
OPTIONAL_COLUMNS = ("data_mismatch", "data_checked")

# label: 0 normal, 1 a payload was on for the whole scan, -1 mixed (dropped)


def condition_name(mask):
    """Bit i of mask = Trojan T(i+1)."""
    if mask == 0:
        return "normal"
    return "+".join(f"T{i + 1}" for i in range(4) if mask & (1 << i))


def label_from_flags(flags, armed_mask=0):
    """Label from the monitor's SAMPLE_FLAGS register.

    T4 (bit 3) only acts while bytes are pushed into the FIFO, so its payload bit toggles inside
    every scan and the monitor's 'changed' flag (one bit for all Trojans) is always set for it.
    Measured on the board: every T4 sample came out as -1 and was dropped. When T4 is armed
    (forced + repeat) the label therefore ignores 'changed' and T4's own bit, and requires that
    every armed T1..T3 payload was on for the whole scan (on_all); a T4-only block is label 1.
    T4's evidence is the FIFO read-back (data_mismatch), not the sensors."""
    on_any = flags & 1
    changed = (flags >> 2) & 1
    on_all = (flags >> 12) & 0xF
    if armed_mask & 0x8:
        need = armed_mask & 0x7
        return 1 if (on_all & need) == need else -1
    if changed:
        return -1
    if not on_any:
        return 0
    return 1 if on_all else -1


def write_csv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def load_csv(path):
    """Load and validate. Returns (rows, report). Bad rows are dropped,
    sensor values are never invented (no imputation of counts)."""
    report = {"file": os.path.basename(path), "read": 0, "missing_value": 0,
              "bad_count": 0, "fault": 0, "mixed": 0, "duplicate": 0, "kept": 0}
    rows, seen = [], set()
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS
                   if c not in (reader.fieldnames or []) and c not in OPTIONAL_COLUMNS]
        if missing:
            raise ValueError(f"{path}: missing columns {missing}")
        for r in reader:
            report["read"] += 1
            if any((r[c] is None or r[c] == "") for c in SENSORS + ["label", "session_id", "sample_seq"]):
                report["missing_value"] += 1
                continue
            try:
                counts = [int(r[c]) for c in SENSORS]
                label = int(r["label"])
                seq = int(r["sample_seq"])
            except ValueError:
                report["bad_count"] += 1
                continue
            if any(c <= 0 or c >= 2 ** 24 for c in counts):
                report["bad_count"] += 1
                continue
            if r["fault"] == "1":
                report["fault"] += 1
                continue
            if label not in (0, 1):
                report["mixed"] += 1
                continue
            key = (r["session_id"], r["condition"], r["workload_id"], r["intensity"], seq)
            if key in seen:
                report["duplicate"] += 1
                continue
            seen.add(key)
            for c in OPTIONAL_COLUMNS:
                try:
                    r[c] = int(r.get(c) or 0)
                except ValueError:
                    r[c] = 0
            r["counts"] = np.array(counts, dtype=float)
            r["label"] = label
            r["sample_seq"] = seq
            rows.append(r)
    report["kept"] = len(rows)
    return rows, report


def matrix(rows):
    return np.vstack([r["counts"] for r in rows])
