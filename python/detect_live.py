"""Score samples from the board with a saved GMM model, one line per sample (PC side).

    python detect_live.py --model ..\\reports\\hardware_model\\gmm.joblib --port COM5 --board pynqz2_1
    python detect_live.py --model ... --from-log data\\hardware\\raw\\uart_x.log --board pynqz2_1

The ARM program only sends measurements; the feature calculation, GMM score, threshold and
the 3-of-5 filter all run here. Samples with a bad checksum, a fault flag or an impossible
count are skipped and counted, never scored. A model file is loaded with joblib, so only
load model files you created yourself.

Calibration (--calibration calibration.json): the first N known-normal samples of every group
(session, workload, intensity) are used to shift that group onto the reference counts stored with
the model (see evaluate_calibrated.py). Those samples are shown as "calibrating" and not scored. Use
only with a model made by evaluate_calibrated.py and only when each group starts in a trusted
clean state: a Trojan that is already active during calibration is absorbed into the baseline.

Rolling re-calibration (--recal-tau N, with --calibration): after the first calibration the offset keeps
following slow drift, updated only from samples the detector judges normal. This is self-referencing:
a slow change that stays below the threshold gets absorbed. It is a drift tracker, not a Trojan-proof one.

Note: sw/ps_collect.c forces the Trojans on for known conditions (the "mask" column), so a
live run shows how the detector reacts to those blocks; it is not an untriggered test.
"""
import argparse
import json
from collections import defaultdict, deque

import numpy as np

from collect_uart import parse_line
from common import SENSORS
from gmm_model import M_OF_N, load, score
from identify import features as ident_features
from identify import load as load_ident
from identify import TROJANS
from preprocess import AVG


def to_scored_row(row):
    """Add what the model code needs; return None for samples that must not be scored."""
    counts = [row[s] for s in SENSORS]
    if row["fault"] or any(c <= 0 or c >= 2 ** 24 for c in counts):
        return None
    row = dict(row)
    row["counts"] = np.array(counts, dtype=float)
    return row


def lines_from(args):
    if args.from_log:
        with open(args.from_log, errors="replace") as f:
            yield from f
        return
    import queue
    import threading
    import serial                                           # pip install pyserial
    # A separate thread does the serial reads, so scoring a sample (GMM, identification model)
    # never delays reading the next line; otherwise the driver's small receive buffer can overflow
    # and lines are lost (found in the first live demo run).
    q = queue.Queue()
    stop = threading.Event()
    with serial.Serial(args.port, args.baud, timeout=0.2) as s:
        def reader():
            buf = b""
            while not stop.is_set():
                chunk = s.read(max(1, s.in_waiting))
                if not chunk:
                    continue
                buf += chunk
                while b"\n" in buf:
                    raw, buf = buf.split(b"\n", 1)
                    q.put(raw.decode(errors="replace") + "\n")
        t = threading.Thread(target=reader, daemon=True)
        t.start()
        try:
            while True:
                try:
                    line = q.get(timeout=1)
                except queue.Empty:
                    yield ""
                    continue
                if line.startswith(("I,", "E,")):
                    print(line.strip())
                    if "press any key" in line and args.auto_start:
                        s.write(b"\r")
                yield line
                if "I,done" in line:
                    return
        finally:
            stop.set()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port")
    src.add_argument("--from-log")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--board", required=True)
    ap.add_argument("--auto-start", action="store_true")
    ap.add_argument("--ident-model", help="identify.joblib from evaluate_hardware.py: print which Trojans are likely")
    ap.add_argument("--calibration", help="calibration.json next to a calibrated model (per-group calibration)")
    ap.add_argument("--recal-tau", type=float, default=0,
                    help="with --calibration: keep updating each group's offset from samples judged normal, "
                         "exponential time constant in samples (0 = calibrate once, the default)")
    ap.add_argument("--tally", action="store_true", help="at the end, print alarms per true condition (log replays)")
    ap.add_argument("--m", type=int, default=M_OF_N[0])
    ap.add_argument("--n", type=int, default=M_OF_N[1])
    args = ap.parse_args()

    model = load(args.model)
    ident = load_ident(args.ident_model) if args.ident_model else None
    keep = max(AVG, args.n)
    recent, flags = deque(maxlen=keep), deque(maxlen=args.n)
    block, stats = None, {}
    total = alarms = skipped = 0
    cal = json.load(open(args.calibration)) if args.calibration else None
    cal_buf, cal_shift = defaultdict(list), {}          # per group: samples seen / offset once known
    tally = defaultdict(lambda: [0, 0])                  # condition -> [scored, alarms]
    print(f"model: features {model['feature_set']}, K {model['k']}, "
          f"threshold {model['threshold']:.3f}, filter {args.m} of {args.n}")
    print("seq  temp_C  log-likelihood  raw      filtered")
    try:
        for line in lines_from(args):
            row = parse_line(line, args.board, stats)
            if row is None:
                continue
            row = to_scored_row(row)
            if row is None:
                skipped += 1
                continue
            if cal is not None:
                group = (row["session_id"], row["workload_id"], row["intensity"])
                if group not in cal_shift:
                    cal_buf[group].append(row["counts"])
                    n_seen = len(cal_buf[group])
                    if n_seen < cal["n_cal"]:
                        print(f"{row['sample_seq']:<5d}{row['temp_c']:6.1f}  calibrating ({n_seen}/{cal['n_cal']})")
                        continue
                    cal_shift[group] = np.mean(cal_buf[group], axis=0) - np.array(cal["reference"])
                    del cal_buf[group]
                    print(f"calibration done for group {group}: largest offset removed "
                          f"{int(np.abs(cal_shift[group]).max())} counts")
                    continue
                row["raw_counts"] = row["counts"]
                row["counts"] = row["counts"] - cal_shift[group]
            key = (row["session_id"], row["workload_id"], row["condition"], row["intensity"])
            if key != block:                         # never mix samples of different blocks
                block = key
                recent.clear()
                flags.clear()
            recent.append(row)
            s = float(score(model, list(recent))[-1])
            raw = int(s < model["threshold"])
            flags.append(raw)
            filt = int(sum(flags) >= args.m)
            total += 1
            alarms += filt
            if cal is not None and args.recal_tau > 0 and not raw and not filt and row["data_mismatch"] == 0:
                # Rolling re-calibration: follow slow drift using only samples the detector itself
                # calls normal (no raw anomaly, no alarm, no FIFO data error). Exponential average
                # of the raw counts with time constant recal_tau samples; the offset is its distance
                # from the reference. A step change (a Trojan switching on) is flagged before it can
                # move the average much; a weak, slow change can be absorbed (see the results doc).
                a = 1.0 / args.recal_tau
                cal_shift[group] = (1 - a) * cal_shift[group] + a * (row["raw_counts"] - np.array(cal["reference"]))
            tally[row["condition"]][0] += 1
            tally[row["condition"]][1] += filt
            extra = ""
            if row["data_mismatch"] > 0:
                extra += f"  DATA ALARM: {row['data_mismatch']} of {row['data_checked']} FIFO bytes wrong (T4-like)"
            if ident is not None and (raw or row["data_mismatch"] > 0):
                pred, proba = ident.predict_features(ident_features(list(recent), ident.scaler)[-1:])
                likely = [f"{t} {proba[0][j]:.2f}" for j, t in enumerate(TROJANS) if pred[0][j]]
                extra += "  likely: " + (", ".join(likely) if likely else "none of T1-T4 (unknown cause)")
            print(f"{row['sample_seq']:<5d}{row['temp_c']:6.1f}  {s:14.2f}  "
                  f"{'ANOMALY' if raw else 'normal ':8s} {'ALARM' if filt else '-'}{extra}")
    except KeyboardInterrupt:
        pass
    print(f"\n{total} samples scored, {alarms} with alarm, {skipped} skipped (fault/count), "
          f"{stats.get('bad_checksum', 0)} bad checksum lines")
    if args.tally:
        print("condition   scored  alarm-rate (3-of-5 filter)")
        for c in sorted(tally):
            n, a = tally[c]
            print(f"{c:12s}{n:7d}  {a / n:.3f}")


if __name__ == "__main__":
    main()
