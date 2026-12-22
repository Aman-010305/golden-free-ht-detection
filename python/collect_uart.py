"""Record REAL measurements from the PYNQ-Z2 (sw/ps_collect.c output) as CSV.

    python collect_uart.py --list-ports
    python collect_uart.py --port COM5 --board pynqz2_1            (needs pyserial)
    python collect_uart.py --from-log a.log b.log --board pynqz2_1

The ARM program prints one line per sample:
    D,<23 comma separated integers>*XX      XX = byte sum of the text before '*', hex
Lines with a wrong checksum, wrong field count or non-numeric field are counted and
dropped; nothing is repaired or invented. Lines starting with I, or E, are information
or errors from the program.

Everything received is first stored unchanged in data/hardware/raw/ so the CSV files can
be rebuilt with --from-log. CSV files go to data/hardware/ and an existing file is never
overwritten unless --overwrite is given. Never put synthetic data there.
"""
import argparse
import os
import time

from common import COLUMNS, ROOT, SENSORS, condition_name, label_from_flags, write_csv

SPLITS = {0: "train", 1: "validation", 2: "test"}
N_FIELDS = 24                       # 'D' + 23 integers (the last two: FIFO read-back check)


def checksum_ok(line):
    """True if the text after the last '*' equals the byte sum of the text before it."""
    line = line.strip()
    body, star, tail = line.rpartition("*")
    if not star or len(tail) != 2:
        return False
    try:
        want = int(tail, 16)
    except ValueError:
        return False
    return (sum(body.encode("ascii", errors="replace")) & 0xFF) == want


def parse_line(line, board, stats=None):
    """Return a CSV row for a valid 'D,' line, or None. stats (dict) counts the reasons."""
    def bump(key):
        if stats is not None:
            stats[key] = stats.get(key, 0) + 1

    line = line.strip()
    if not line.startswith("D,"):
        return None
    if not checksum_ok(line):
        bump("bad_checksum")
        return None
    p = line.rpartition("*")[0].split(",")
    if len(p) != N_FIELDS:
        bump("bad_field_count")
        return None
    try:
        v = [int(x) for x in p[1:]]
    except ValueError:
        bump("not_numeric")
        return None
    session, split, seq, t_ms, workload, mask, window, temp_mc, vcc_mv = v[:9]
    counts = v[9:17]
    flags, intensity, events, fault, fifo_bad, fifo_checked = v[17:23]
    row = {
        "source": "hardware", "board_id": board, "session_id": f"s{session}",
        "split_hint": SPLITS.get(split, "test"), "sample_seq": seq, "time_ms": t_ms,
        "workload_id": workload, "condition": condition_name(mask), "window_log2": window,
        "temp_c": temp_mc / 1000.0, "vccint_v": vcc_mv / 1000.0,
        "armed_mask": (flags >> 16) & 0xF, "payload_on_any": (flags >> 8) & 0xF,
        "payload_on_all": (flags >> 12) & 0xF, "state_changed": (flags >> 2) & 1,
        "intensity": intensity, "forced": int(mask != 0), "events": events,
        "fault": int(fault or (flags >> 3) & 1 or (flags >> 4) & 1),
        "data_mismatch": fifo_bad, "data_checked": fifo_checked,
        "label": label_from_flags(flags, (flags >> 16) & 0xF),
    }
    row.update(dict(zip(SENSORS, counts)))
    assert set(row) == set(COLUMNS)
    bump("good")
    return row


def count_gaps(rows):
    """Number of missing sequence numbers inside blocks (scans the monitor dropped or
    lines lost on the way). Reported only; the data itself is not changed."""
    gaps, last = 0, {}
    for r in rows:
        key = (r["session_id"], r["workload_id"], r["condition"], r["intensity"])
        if key in last and r["sample_seq"] > last[key] + 1:
            gaps += r["sample_seq"] - last[key] - 1
        last[key] = r["sample_seq"]
    return gaps


def save(rows, out_dir, overwrite=False):
    written = []
    for split in ("train", "validation", "test"):
        part = [r for r in rows if r["split_hint"] == split]
        if not part:
            continue
        path = os.path.join(out_dir, f"{split}.csv")
        if os.path.exists(path) and not overwrite:
            alt = os.path.join(out_dir, f"{split}_{time.strftime('%Y%m%d_%H%M%S')}.csv")
            print(f"{path} exists, writing {alt} instead (use --overwrite to replace)")
            path = alt
        write_csv(path, part)
        written.append((path, len(part)))
    return written


def report(stats, rows):
    print(f"valid samples {stats.get('good', 0)}, bad checksum {stats.get('bad_checksum', 0)}, "
          f"bad field count {stats.get('bad_field_count', 0)}, "
          f"not numeric {stats.get('not_numeric', 0)}, missing sequence numbers {count_gaps(rows)}")
    if rows:
        t = [r["temp_c"] for r in rows]
        print(f"die temperature {min(t):.1f} .. {max(t):.1f} C; "
              f"faults {sum(r['fault'] for r in rows)}")


def record(port, baud, board, raw_path, stats, auto_start):
    import serial                                       # pip install pyserial
    rows = []
    os.makedirs(os.path.dirname(raw_path), exist_ok=True)
    with serial.Serial(port, baud, timeout=1) as s, open(raw_path, "a", newline="") as raw:
        print(f"recording from {port}; raw text goes to {raw_path}; Ctrl+C stops and saves")
        try:
            while True:
                line = s.readline().decode(errors="replace")
                if not line.strip():
                    continue
                raw.write(line if line.endswith("\n") else line + "\n")
                if line.startswith(("I,", "E,")):
                    print(line.strip())
                    if "press any key" in line:
                        if not auto_start:
                            input("press Enter to start this session ")
                        s.write(b"\r")
                r = parse_line(line, board, stats)
                if r:
                    rows.append(r)
                    if len(rows) % 200 == 0:
                        print(f"  {len(rows)} samples")
                if "I,done" in line:
                    break
        except KeyboardInterrupt:
            print("stopped by user")
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port", help="serial port, for example COM5")
    src.add_argument("--from-log", nargs="+", help="one or more saved raw logs")
    src.add_argument("--list-ports", action="store_true")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--board", help="label for this board, for example pynqz2_1")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "hardware"))
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--auto-start", action="store_true",
                    help="answer 'press any key' prompts automatically (no pause between sessions)")
    a = ap.parse_args()

    if a.list_ports:
        from serial.tools import list_ports
        for p in list_ports.comports():
            print(p.device, "-", p.description)
        return
    if not a.board:
        ap.error("--board is required")

    stats, rows = {}, []
    if a.from_log:
        for path in a.from_log:
            with open(path, errors="replace") as f:
                for line in f:
                    r = parse_line(line, a.board, stats)
                    if r:
                        rows.append(r)
    else:
        raw = os.path.join(a.out, "raw", f"uart_{time.strftime('%Y%m%d_%H%M%S')}.log")
        rows = record(a.port, a.baud, a.board, raw, stats, a.auto_start)
    report(stats, rows)
    for path, n in save(rows, a.out, a.overwrite):
        print(f"saved {n} samples to {path}")


if __name__ == "__main__":
    main()
