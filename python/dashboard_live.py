"""Live dashboard for the hardware Trojan detector (PC side). Shows REAL measured values only.

    python dashboard_live.py --port COM6 --board pynqz2_1 --auto-start          # live from the board
    python dashboard_live.py --from-log ..\\data\\hardware\\raw\\demo_live_20261209.log --board pynqz2_1   # REPLAY
    python dashboard_live.py --from-log x.log --board pynqz2_1 --headless       # no window, files only

It uses the same pipeline as detect_live.py (checksum check, per-group calibration, rolling
re-calibration, GMM score, threshold, 3-of-5 filter, FIFO data alarm, Trojan identification) and adds
a window with: RO0-RO7 readings, GMM score and threshold, NORMAL/ANOMALY, ALARM, likely Trojan,
T4 data alarm, temperature, voltage, port, link status, sample count and invalid records.

Every run writes a new folder data/hardware/runs/<timestamp>/ with raw.log, scores.csv (one row per
scored sample), dashboard.png, results.png and report.md. The source of the data is stated on screen
and in every file: "REAL FPGA DATA (live UART)" or "REPLAYED DATA (from <file>)". The activation
method of the Trojans is also stated: the ARM firmware forces them on a schedule (not natural triggers).

At the end of a run the report and graph are opened once (use --no-open to prevent it). Only one
dashboard can run at a time (a second start is refused).
"""
import argparse
import csv
import json
import os
import socket
import sys
import threading
import time
from collections import Counter, defaultdict, deque

ACTIVATION = "FORCED by the ARM firmware on a schedule (not natural triggers)"

import numpy as np

import matplotlib
if "--headless" in sys.argv:
    matplotlib.use("Agg")
import matplotlib.pyplot as plt

from collect_uart import parse_line
from common import ROOT, SENSORS
from detect_live import lines_from, to_scored_row
from gmm_model import M_OF_N, load, score
from identify import features as ident_features
from identify import load as load_ident
from identify import TROJANS
from preprocess import AVG

SHOW = 600                                   # samples kept in the live plots
MODEL_DIR = os.path.join(ROOT, "reports", "hardware_model_calibrated_block")


class State:
    """Everything the window shows; the worker thread writes, the window reads (under a lock)."""
    def __init__(self, source_label, port, threshold):
        self.lock = threading.Lock()
        self.source_label = source_label
        self.port = port
        self.threshold = threshold
        self.link = "waiting for data"
        self.seq = deque(maxlen=SHOW)
        self.counts = [deque(maxlen=SHOW) for _ in range(8)]
        self.scores = deque(maxlen=SHOW)
        self.alarm = deque(maxlen=SHOW)
        self.cond = deque(maxlen=SHOW)
        self.temp = self.vcc = None
        self.status = "-"
        self.filtered = "-"
        self.slow = "-"
        self.likely = "-"
        self.data_alarm = ""
        self.info = ""
        self.n_scored = self.n_cal = self.n_alarm = 0
        self.stats = {}
        self.skipped = 0
        self.done = False
        self.rows = []                        # for scores.csv
        self.by_cond = defaultdict(lambda: [0, 0, 0, 0, 0])      # scored, alarms, raw anomalies, data alarms
        self.likely_by_cond = defaultdict(Counter)


def worker(args, st, run_dir):
    model = load(args.model)
    ident = load_ident(args.ident_model) if args.ident_model else None
    cal = json.load(open(args.calibration)) if args.calibration else None
    ref = np.array(cal["reference"]) if cal else None
    cal_buf, cal_shift = defaultdict(list), {}
    recent, flags = deque(maxlen=max(AVG, args.n)), deque(maxlen=args.n)
    flags20 = deque(maxlen=20)
    block = None
    raw_out = open(os.path.join(run_dir, "raw.log"), "w", newline="")
    stats = st.stats
    try:
        for line in lines_from(args):
            if line.strip():
                raw_out.write(line if line.endswith("\n") else line + "\n")
                with st.lock:
                    st.link = "receiving" if args.port else "replaying log"
            if line.startswith(("I,", "E,")):
                with st.lock:
                    st.info = line.strip()
            if args.from_log and args.speed > 0 and line.startswith("D,"):
                time.sleep(1.0 / args.speed)
            row = parse_line(line, args.board, stats)
            if row is None:
                continue
            row = to_scored_row(row)
            if row is None:
                with st.lock:
                    st.skipped += 1
                continue
            group = (row["session_id"], row["workload_id"], row["intensity"])
            raw_counts = row["counts"].copy()
            if cal is not None:
                if group not in cal_shift:
                    cal_buf[group].append(row["counts"])
                    with st.lock:
                        st.n_cal += 1
                        st.status = f"calibrating ({len(cal_buf[group])}/{cal['n_cal']})"
                    if len(cal_buf[group]) < cal["n_cal"]:
                        continue
                    cal_shift[group] = np.mean(cal_buf[group], axis=0) - ref
                    del cal_buf[group]
                    continue
                row["counts"] = row["counts"] - cal_shift[group]
            key = (row["session_id"], row["workload_id"], row["condition"], row["intensity"])
            if key != block:
                block = key
                recent.clear()
                flags.clear()
                flags20.clear()
            recent.append(row)
            s = float(score(model, list(recent))[-1])
            raw = int(s < model["threshold"])
            flags.append(raw)
            flags20.append(raw)
            filt = int(sum(flags) >= args.m)
            slow = int(sum(flags20) >= 3)
            if cal is not None and args.recal_tau > 0 and not raw and not filt and row["data_mismatch"] == 0:
                a = 1.0 / args.recal_tau
                cal_shift[group] = (1 - a) * cal_shift[group] + a * (raw_counts - ref)
            likely = "-"
            if ident is not None and (raw or row["data_mismatch"] > 0):
                pred, proba = ident.predict_features(ident_features(list(recent), ident.scaler)[-1:])
                names = [t for j, t in enumerate(TROJANS) if pred[0][j]]
                likely = ", ".join(names) if names else "none of T1-T4 (unknown cause)"
            dal = row["data_mismatch"] > 0
            with st.lock:
                st.seq.append(row["sample_seq"])
                for i in range(8):
                    st.counts[i].append(raw_counts[i])
                st.scores.append(s)
                st.alarm.append(filt)
                st.cond.append(row["condition"])
                st.temp, st.vcc = row["temp_c"], row["vccint_v"]
                st.status = "ANOMALY" if raw else "normal"
                st.filtered = "ALARM" if filt else "-"
                st.slow = "SLOW ALARM" if slow else "-"
                st.likely = likely
                st.data_alarm = (f"T4-like FIFO corruption: {row['data_mismatch']} of {row['data_checked']} bytes wrong"
                                 if dal else "")
                st.n_scored += 1
                st.n_alarm += filt
                c = st.by_cond[row["condition"]]
                c[0] += 1; c[1] += filt; c[2] += raw; c[3] += int(dal); c[4] += slow
                if likely != "-":
                    st.likely_by_cond[row["condition"]][likely] += 1
                st.rows.append([row["sample_seq"], row["time_ms"], row["condition"], row["temp_c"], row["vccint_v"]]
                                + [int(x) for x in raw_counts] + [round(s, 4), raw, filt, int(dal), likely, slow])
    finally:
        raw_out.close()
        with st.lock:
            st.done = True
            if st.n_scored == 0:
                st.link = "no valid data received"
            else:
                st.link = "finished"


class Dashboard:
    def __init__(self, st, args):
        self.st, self.args = st, args
        self.fig = plt.figure(figsize=(15, 8.4))
        self.fig.suptitle(f"Hardware Trojan detector - {st.source_label}", fontsize=13, fontweight="bold")
        gs = self.fig.add_gridspec(4, 4, left=0.05, right=0.98, top=0.92, bottom=0.07, hspace=0.55, wspace=0.28)
        self.ro_ax, self.ro_line = [], []
        for i in range(8):
            ax = self.fig.add_subplot(gs[i // 4, i % 4])
            ax.set_title(f"RO{i}", fontsize=9)
            ax.tick_params(labelsize=7)
            ln, = ax.plot([], [], lw=0.8, color="#1f6fb2")
            self.ro_ax.append(ax); self.ro_line.append(ln)
        self.sc_ax = self.fig.add_subplot(gs[2, :3])
        self.sc_ax.set_title("GMM log-likelihood (lower = more anomalous)", fontsize=9)
        self.sc_line, = self.sc_ax.plot([], [], lw=0.7, color="#333333")
        self.sc_ax.axhline(st.threshold, color="#b23a48", ls="--", lw=1, label=f"threshold {st.threshold:.2f}")
        self.sc_ax.legend(loc="lower left", fontsize=7)
        self.sc_ax.tick_params(labelsize=7)
        self.al_ax = self.fig.add_subplot(gs[3, :3])
        self.al_ax.set_title("3-of-5 alarm (1 = ALARM)", fontsize=9)
        self.al_line, = self.al_ax.step([], [], where="post", color="#b23a48")
        self.al_ax.set_ylim(-0.1, 1.2); self.al_ax.tick_params(labelsize=7)
        self.txt_ax = self.fig.add_subplot(gs[2:, 3])
        self.txt_ax.axis("off")
        self.txt = self.txt_ax.text(0, 1, "", va="top", ha="left", family="monospace", fontsize=7.5)

    def update(self, _frame=None):
        st = self.st
        with st.lock:
            seq = list(st.seq)
            if seq:
                for i in range(8):
                    y = list(st.counts[i])
                    self.ro_line[i].set_data(seq, y)
                    self.ro_ax[i].set_xlim(seq[0], seq[-1] + 1)
                    lo, hi = min(y), max(y)
                    pad = max(5, (hi - lo) * 0.1)
                    self.ro_ax[i].set_ylim(lo - pad, hi + pad)
                    self.ro_ax[i].set_title(f"RO{i}   {int(y[-1])}", fontsize=9)
                sc = list(st.scores)
                self.sc_line.set_data(seq, sc)
                self.sc_ax.set_xlim(seq[0], seq[-1] + 1)
                self.sc_ax.set_ylim(min(min(sc), st.threshold) - 5, max(max(sc), st.threshold) + 5)
                self.al_line.set_data(seq, list(st.alarm))
                self.al_ax.set_xlim(seq[0], seq[-1] + 1)
            color = "#b23a48" if st.filtered == "ALARM" else "#2d7d46"
            lines = [
                f"SOURCE : {st.source_label}",
                f"PORT   : {st.port or 'replay (no port)'}",
                f"LINK   : {st.link}",
                f"SAMPLES: {st.n_scored} scored, {st.n_cal} calibrating",
                f"INVALID: {st.stats.get('bad_checksum', 0)} checksum, {st.stats.get('bad_field_count', 0)} field count,",
                f"         {st.stats.get('not_numeric', 0)} non-numeric, {st.skipped} fault/count",
                "",
                f"TEMP   : {'-' if st.temp is None else f'{st.temp:.1f} C'}",
                f"VCCINT : {'-' if st.vcc is None else f'{st.vcc:.3f} V'}",
                "",
                f"STATUS : {st.status}",
                f"ALARM  : {st.filtered}   (3 of 5)",
                f"SLOW   : {st.slow}   (3 of 20, catches T2)",
                f"LIKELY : {st.likely}",
                f"T4     : {st.data_alarm or 'no FIFO data error'}",
                "",
                f"FIRMWARE: {st.info[:44]}",
                f"ACTIVATION: {ACTIVATION}",
            ]
            import textwrap
            wrapped = []
            for ln in lines:
                wrapped += textwrap.wrap(ln, 38, subsequent_indent="  ") or [""]
            self.txt.set_text("\n".join(wrapped))
            self.txt.set_color(color if st.filtered == "ALARM" else "black")
            done = st.done
        self.fig.canvas.draw_idle()
        return done


def finalize(st, args, run_dir, dash):
    """Write scores.csv, graphs and the report; return the paths."""
    with st.lock:
        rows = list(st.rows)
        by_cond = {k: list(v) for k, v in st.by_cond.items()}
        likely_by_cond = {k: v.most_common(3) for k, v in st.likely_by_cond.items()}
        stats = dict(st.stats)
        skipped, n_cal = st.skipped, st.n_cal
    head = ["sample_seq", "time_ms", "condition_scheduled", "temp_c", "vccint_v"] + list(SENSORS) + \
           ["gmm_score", "raw_anomaly", "alarm_3of5", "t4_data_alarm", "likely_trojan", "alarm_3of20"]
    with open(os.path.join(run_dir, "scores.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(head); w.writerows(rows)
    dash.update()
    dash.fig.savefig(os.path.join(run_dir, "dashboard.png"), dpi=110)
    # results graph: score over time coloured by scheduled condition, alarm rate per condition
    order = ["normal", "T1", "T2", "T3", "T4"] + sorted(c for c in by_cond if c not in ("normal", "T1", "T2", "T3", "T4"))
    order = [c for c in order if c in by_cond]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5), gridspec_kw={"width_ratios": [2, 1]})
    if rows:
        sc = np.array([r[5 + 8] for r in rows], dtype=float)
        cond = [r[2] for r in rows]
        palette = {"normal": "#8a94a6", "T1": "#d9822b", "T2": "#1f6fb2", "T3": "#b23a48", "T4": "#2d7d46"}
        for c in order:
            idx = [i for i, x in enumerate(cond) if x == c]
            a1.plot(idx, sc[idx], ".", ms=2, color=palette.get(c, "#6a4c93"), label=c)
        a1.axhline(st.threshold, color="k", ls="--", lw=1, label="threshold")
        a1.set_xlabel("scored sample"); a1.set_ylabel("GMM log-likelihood"); a1.legend(markerscale=4, fontsize=8)
        a1.set_yscale("symlog", linthresh=50)
    a1.set_title(f"GMM score by scheduled condition\n{st.source_label}", fontsize=10)
    ar = [by_cond[c][1] / by_cond[c][0] for c in order]
    dr = [by_cond[c][3] / by_cond[c][0] for c in order]
    x = np.arange(len(order))
    a2.bar(x - 0.2, ar, 0.4, label="sensor alarm (3 of 5)", color="#1f6fb2")
    a2.bar(x + 0.2, dr, 0.4, label="FIFO data alarm", color="#2d7d46")
    a2.set_xticks(x); a2.set_xticklabels(order, rotation=30); a2.set_ylim(0, 1.05)
    a2.set_title("Alarm rate per scheduled condition", fontsize=10); a2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(run_dir, "results.png"), dpi=110)
    plt.close(fig)
    lines = [f"# Detection run report", "",
             f"- Source: **{st.source_label}**",
             f"- Port: {st.port or 'none (replay)'}   Board label: {args.board}",
             f"- Model: `{args.model}`  threshold {st.threshold:.3f}, filter {args.m} of {args.n}",
             f"- Calibration: `{args.calibration}` (first calibration samples are not scored), re-calibration tau {args.recal_tau}",
             f"- Trojan activation method: {ACTIVATION}",
             f"- Calibration samples (not scored): {n_cal}; scored: {len(rows)}; fault/count skipped: {skipped}; "
             f"bad checksum: {stats.get('bad_checksum', 0)}; bad field count: {stats.get('bad_field_count', 0)}; "
             f"non-numeric: {stats.get('not_numeric', 0)}", "",
             "| scheduled condition | scored | alarm rate (3 of 5) | slow alarm rate (3 of 20) | raw anomaly rate | T4 FIFO data alarm rate | most common 'likely' text |",
             "|---|---|---|---|---|---|---|"]
    for c in order:
        n, al, rw, da, sl = by_cond[c]
        lk = "; ".join(f"{k} ({v})" for k, v in likely_by_cond.get(c, [])) or "-"
        lines.append(f"| {c} | {n} | {al / n:.3f} | {sl / n:.3f} | {rw / n:.3f} | {da / n:.3f} | {lk} |")
    lines += ["", "Read with care: an anomaly is not an identification. 'likely' comes from the identification model "
              "(T1-T3) and the FIFO read-back rule (T4). The scheduled condition is the firmware's ground truth.",
              "Files: raw.log, scores.csv, dashboard.png, results.png in this folder."]
    rp = os.path.join(run_dir, "report.md")
    open(rp, "w", encoding="utf-8").write("\n".join(lines))
    return rp, os.path.join(run_dir, "results.png"), os.path.join(run_dir, "dashboard.png")


def single_instance():
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 47653))
    except OSError:
        return None
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", default=os.path.join(MODEL_DIR, "gmm.joblib"))
    ap.add_argument("--calibration", default=os.path.join(MODEL_DIR, "calibration.json"))
    ap.add_argument("--ident-model", default=os.path.join(MODEL_DIR, "identify.joblib"))
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port")
    src.add_argument("--from-log")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--board", required=True)
    ap.add_argument("--auto-start", action="store_true")
    ap.add_argument("--recal-tau", type=float, default=10000)
    ap.add_argument("--m", type=int, default=M_OF_N[0])
    ap.add_argument("--n", type=int, default=M_OF_N[1])
    ap.add_argument("--activation", choices=["forced", "natural"], default="forced",
                    help="how the firmware activates the Trojans (label only): forced = FORCE bit on a schedule, "
                         "natural = FORCE bit 0, documented trigger sequence performed by the firmware")
    ap.add_argument("--speed", type=float, default=150, help="replay speed in samples per second (0 = as fast as possible)")
    ap.add_argument("--headless", action="store_true", help="no window; write the files only")
    ap.add_argument("--no-open", action="store_true", help="do not open the report and graph at the end")
    ap.add_argument("--out", help="output folder (default data/hardware/runs/<timestamp>)")
    args = ap.parse_args()
    global ACTIVATION
    if args.activation == "natural":
        ACTIVATION = "NATURAL trigger sequence (FORCE bit 0), performed by the ARM firmware"

    lock = single_instance()
    if lock is None:
        sys.exit("A dashboard is already running (port 47653 in use); close it first.")

    stamp = time.strftime("%Y%m%d_%H%M%S")
    run_dir = args.out or os.path.join(ROOT, "data", "hardware", "runs", stamp + ("_replay" if args.from_log else "_live"))
    os.makedirs(run_dir, exist_ok=True)
    label = (f"REPLAYED DATA (recorded real FPGA stream: {os.path.basename(args.from_log)})" if args.from_log
             else f"REAL FPGA DATA (live UART {args.port}, board {args.board})")
    model = load(args.model)
    st = State(label, args.port, float(model["threshold"]))
    th = threading.Thread(target=worker, args=(args, st, run_dir), daemon=True)
    th.start()
    print(label); print("output folder:", run_dir)
    if args.headless:
        th.join()
        dash = Dashboard(st, args)
        rp, g1, g2 = finalize(st, args, run_dir, dash)
    else:
        dash = Dashboard(st, args)
        closed = {"v": False}
        dash.fig.canvas.mpl_connect("close_event", lambda e: closed.__setitem__("v", True))
        dash.fig.show()
        finalized = False
        rp = g1 = g2 = None
        while not closed["v"]:
            done = dash.update()
            plt.pause(0.3)
            if done and not finalized:
                rp, g1, g2 = finalize(st, args, run_dir, dash)
                finalized = True
                if not args.no_open:
                    for p in (g1, rp):
                        try:
                            os.startfile(p)
                        except Exception as e:
                            print("could not open", p, e)
        if not finalized:
            th_done = st.done
            rp, g1, g2 = finalize(st, args, run_dir, dash)
    print("report:", rp)


if __name__ == "__main__":
    main()



