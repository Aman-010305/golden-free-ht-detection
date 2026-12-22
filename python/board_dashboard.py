"""PYNQ-Z2 live board status dashboard (separate from dashboard_live.py). Shows REAL measured values.

    python board_dashboard.py --port COM6 --board pynqz2_1 --auto-start               # live from the board
    python board_dashboard.py --from-log ..\\data\\hardware\\raw\\demo_raw_pilot_20261209.log --board pynqz2_1   # REPLAY

It opens a web page (http://127.0.0.1:47654, local only, no internet needed) with:
  * MANUAL CONTROL: activate Trojans T1-T4 yourself (forced, or by their natural trigger sequence), disarm
    them, and load a different Trojan POSITION variant (A, B, C) or the Trojan-free golden design.
    The controls need the interactive firmware: load vitis/ws/collect/build/collect_interactive.elf
    (the dashboard's "Program" button does it, or scripts/run_interactive.tcl). In replay mode they are off.
  * the circuit (AXI slave, FIFO, Trojan controller, the four payloads, the sensors) with each Trojan marked
    FOUND when the monitor has detected and named it, and the FPGA floorplan with the real placement of every
    Trojan block and every sensor as reported by Vivado (reports/placement_variants/floorplan_<variant>.json),
  * the anomaly detector (GMM score, threshold, 3-of-5 alarm, slow 3-of-20 alarm, likely Trojan, T4 FIFO data
    alarm), how often it alarms in normal operation, temperature, VCCINT, RO0-RO7 traces and an event log,
  * the Vivado simulation of the same circuit next to the board, and the golden-free versus golden-reference
    comparison, when their result files exist.

Same scoring pipeline as dashboard_live.py. Only one program can own the serial port: close dashboard_live.py
first. The data source is always stated on the page ("REAL FPGA DATA (live UART)" or "REPLAYED DATA").
Each run saves raw.log and scores.csv in data/hardware/runs/<time>_board/.

What is measured and what is inferred: Trojan ARMED / PAYLOAD ACTIVE come from hardware status bits in each
record, the commanded Trojans from the firmware's mask field. The monitor's verdict (anomaly, "likely" Trojan)
is inferred from sensors and the FIFO check only. The sensor-based location estimate is experimental.
"""
import argparse
import csv
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import webbrowser
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

from collect_uart import parse_line
from common import ROOT, SENSORS
from detect_live import lines_from, to_scored_row
from gmm_model import M_OF_N, load, score
from identify import features as ident_features
from identify import load as load_ident
from identify import TROJANS
from preprocess import AVG

HTTP_PORT = 47654
SHOW = 300
MODEL_DIR = os.path.join(ROOT, "reports", "hardware_model_calibrated_block")
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "board_dashboard.html")
FLOOR_DIR = os.path.join(ROOT, "reports", "placement_variants")
ASSET_DIR = os.path.join(ROOT, "reports", "board_dashboard_20261209", "assets")
COMPARE = os.path.join(ROOT, "reports", "golden_comparison_20261209", "compare.json")
SIMMATCH = os.path.join(ROOT, "reports", "simulation", "sim_vs_board.json")
XSDB = os.environ.get("XSDB", r"D:\Xilinx_Vivado\2025.2\Vivado\bin\xsdb.bat")
INTERACTIVE_ELF = os.path.join(ROOT, "vitis", "ws", "collect", "build", "collect_interactive.elf")
VARIANT_DIR = {"A": "bd_pynqz2_v2", "B": "bd_pynqz2_v2_posB", "C": "bd_pynqz2_v2_posC", "golden": "bd_pynqz2_v2_golden"}
ACTIVATION = "FORCED by the ARM firmware on a schedule (not natural triggers)"


def variant_bit(v):
    d = VARIANT_DIR.get(v)
    return os.path.join(ROOT, d, "ht.runs", "impl_1", "system_wrapper.bit") if d else None


class State:
    def __init__(self, label, port, threshold, board, variant):
        self.lock = threading.Lock()
        self.label, self.port, self.threshold, self.board, self.variant = label, port, threshold, board, variant
        self.t0 = time.time()
        self.link = "waiting for data"
        self.info = ""
        self.seq = deque(maxlen=SHOW)
        self.counts = [deque(maxlen=SHOW) for _ in range(8)]
        self.scores = deque(maxlen=SHOW)
        self.alarm = deque(maxlen=SHOW)
        self.cond = deque(maxlen=SHOW)
        self.temp = self.vcc = None
        self.status = "waiting"
        self.alarm_now = self.slow_now = 0
        self.likely = "-"
        self.data_alarm = ""
        self.armed = self.payload = self.mask = 0
        self.found = [False] * 4
        self.n_scored = self.n_cal = self.skipped = 0
        self.stats = {}
        self.dev = [None] * 8
        self.dev_ready = False
        self.events = deque(maxlen=80)
        self.by_cond = defaultdict(lambda: [0, 0, 0, 0, 0])
        self.clean = [0, 0, 0]                  # samples with all Trojans disarmed, 3-of-5 alarms, slow alarms
        self.active = [0, 0, 0, 0]              # samples with a Trojan commanded, 3-of-5, slow, FIFO alarm
        self.rows = []
        self.done = False
        self.last_rx = None
        self.interactive = False
        self.cal_done = False
        self.reset = False
        self.programming = ""
        self.cmd_log = []
        self.cmd_mode = "none"
        self.run_dir = ""

    def log(self, text):
        self.events.appendleft({"t": time.strftime("%H:%M:%S"), "text": text})


class Link:
    """The serial port: a reader thread feeds lines to the worker, write() sends commands to the firmware."""
    def __init__(self, args):
        self.args = args
        self.ser = None
        self.wlock = threading.Lock()
        self.skipped = 0
        self.raw = None

    def write(self, text):
        with self.wlock:
            if self.ser is None:
                raise RuntimeError("serial port not open")
            self.ser.write(text.encode("ascii"))

    def lines(self):
        import serial                                           # pip install pyserial
        q = queue.Queue()
        stop = threading.Event()
        with serial.Serial(self.args.port, self.args.baud, timeout=0.2) as s:
            self.ser = s

            def reader():
                buf = b""
                while not stop.is_set():
                    chunk = s.read(max(1, s.in_waiting))
                    if not chunk:
                        continue
                    buf += chunk
                    while b"\n" in buf:
                        raw, buf = buf.split(b"\n", 1)
                        q.put(raw.decode("ascii", errors="replace").replace("\ufffd", "?") + "\n")
            threading.Thread(target=reader, daemon=True).start()
            try:
                while True:
                    try:
                        line = q.get(timeout=1)
                    except queue.Empty:
                        yield ""
                        continue
                    # keep up with the board: if the scorer falls behind (identification is slow during
                    # alarms), score only every 4th queued sample until the backlog is gone; the raw log
                    # still receives every line, so nothing is lost from the recording.
                    if line.startswith("D,") and q.qsize() > 100:
                        self.skipped += 1
                        if self.raw is not None:
                            self.raw.write(line)
                        if self.skipped % 4:
                            continue
                    if line.startswith(("I,", "E,")):
                        print(line.strip())
                        if "press any key" in line and self.args.auto_start:
                            self.write("\r")
                    yield line
            finally:
                stop.set()


def mask_of(condition):
    names = condition.split("+")
    return sum(1 << i for i in range(4) if f"T{i + 1}" in names)


def worker(args, st, run_dir, link):
    model = load(args.model)
    ident = load_ident(args.ident_model) if args.ident_model else None
    cal = json.load(open(args.calibration)) if args.calibration else None
    ref = np.array(cal["reference"]) if cal else None
    cal_buf, cal_shift = defaultdict(list), {}
    recent, flags = deque(maxlen=max(AVG, args.n)), deque(maxlen=args.n)
    flags20 = deque(maxlen=20)
    block = None
    n_base, mean_b, var_b = 0, np.zeros(8), np.ones(8)
    resid = deque(maxlen=3)
    prev = {"armed": 0, "data": False}
    settle = 0
    raw_out = open(os.path.join(run_dir, "raw.log"), "w", newline="", encoding="ascii", errors="replace")
    if link is not None:
        link.raw = raw_out
    source = link.lines() if link is not None else lines_from(args)
    try:
        for line in source:
            with st.lock:
                do_reset = st.reset
                st.reset = False
            if do_reset:                                  # new bitstream: calibration and baselines start again
                cal_buf.clear(); cal_shift.clear(); recent.clear(); flags.clear(); flags20.clear(); resid.clear()
                block, n_base, mean_b, var_b = None, 0, np.zeros(8), np.ones(8)
                settle = 0
                with st.lock:
                    st.cal_done, st.dev_ready, st.dev, st.n_cal = False, False, [None] * 8, 0
                    st.armed = st.payload = st.mask = 0
                    st.found = [False] * 4
            if line.strip():
                raw_out.write(line if line.endswith("\n") else line + "\n")
                with st.lock:
                    st.link = "receiving" if args.port else "replaying log"
                    st.last_rx = time.time()
            if line.startswith(("I,", "E,")):
                with st.lock:
                    st.info = line.strip()
                    st.log("firmware: " + line.strip()[:100])
                    if "INTERACTIVE" in line or "streaming" in line:
                        st.interactive = True
                    if line.startswith("I,streaming"):
                        # new firmware start (after programming): everything before came from the previous
                        # bitstream, so drop it and calibrate again on this chip
                        st.reset, st.cal_done = True, False
                        st.rows.clear(); st.by_cond.clear()
                        st.clean[:] = [0] * len(st.clean); st.active[:] = [0] * len(st.active)
            if args.from_log and args.speed > 0 and line.startswith("D,"):
                time.sleep(1.0 / args.speed)
            row = parse_line(line, args.board, st.stats)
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
                    # learn only from samples the firmware reports as "all Trojans off", after 50 settling
                    # samples (the PC may still be reading samples recorded before the disarm command)
                    if mask_of(row["condition"]) != 0:
                        settle = 0
                        continue
                    settle += 1
                    if settle <= 50:
                        continue
                    cal_buf[group].append(row["counts"])
                    with st.lock:
                        st.n_cal += 1
                        st.status = f"calibrating {len(cal_buf[group])}/{cal['n_cal']}"
                    if len(cal_buf[group]) < cal["n_cal"]:
                        continue
                    cal_shift[group] = np.mean(cal_buf[group], axis=0) - ref
                    del cal_buf[group]
                    with st.lock:
                        st.cal_done = True
                        st.log("calibration finished: you can activate Trojans now" if st.interactive else "calibration finished")
                    continue
                row["counts"] = row["counts"] - cal_shift[group]
            key = (row["session_id"], row["workload_id"], row["condition"], row["intensity"])
            if key != block:
                block = key
                recent.clear(); flags.clear(); flags20.clear(); resid.clear()
            recent.append(row)
            s = float(score(model, list(recent))[-1])
            raw = int(s < model["threshold"])
            flags.append(raw); flags20.append(raw)
            filt = int(sum(flags) >= args.m)
            slow = int(sum(flags20) >= 3)
            dal = row["data_mismatch"] > 0
            if cal is not None and args.recal_tau > 0 and not raw and not filt and not dal:
                a = 1.0 / args.recal_tau
                cal_shift[group] = (1 - a) * cal_shift[group] + a * (raw_counts - ref)
            c = row["counts"]
            if not raw and not filt and not dal:
                n_base += 1
                d = c - mean_b
                mean_b = mean_b + d / min(n_base, 200)
                var_b = var_b + (d * (c - mean_b) - var_b) / min(n_base, 200) if n_base > 1 else var_b
            resid.append(c)
            dev = None
            if n_base >= 30:
                dev = ((np.mean(resid, axis=0) - mean_b) / np.sqrt(np.maximum(var_b, 1.0))).tolist()
            likely, names = "-", []
            if ident is not None and (raw or dal):
                pred, _ = ident.predict_features(ident_features(list(recent), ident.scaler)[-1:])
                names = [t for j, t in enumerate(TROJANS) if pred[0][j]]
                likely = ", ".join(names) if names else "none of T1-T4 (unknown cause)"
            if dal and "T4" not in names:
                names = names + ["T4"]
            mask = mask_of(row["condition"])
            alarm_any = bool(filt or slow or dal)
            with st.lock:
                st.seq.append(row["sample_seq"])
                for i in range(8):
                    st.counts[i].append(float(raw_counts[i]))
                st.scores.append(s); st.alarm.append(filt); st.cond.append(row["condition"])
                st.temp, st.vcc = row["temp_c"], row["vccint_v"]
                st.status = "ANOMALY" if raw else "normal"
                st.alarm_now, st.slow_now, st.likely = filt, slow, likely
                st.armed, st.payload, st.mask = row["armed_mask"], row["payload_on_any"], mask
                st.found = [alarm_any and (f"T{j + 1}" in names) for j in range(4)]
                st.data_alarm = f"{row['data_mismatch']} of {row['data_checked']} FIFO bytes wrong" if dal else ""
                if dev is not None:
                    st.dev, st.dev_ready = dev, True
                st.n_scored += 1
                bc = st.by_cond[row["condition"]]
                bc[0] += 1; bc[1] += filt; bc[2] += raw; bc[3] += int(dal); bc[4] += slow
                if mask == 0:
                    st.clean[0] += 1; st.clean[1] += filt; st.clean[2] += slow
                else:
                    st.active[0] += 1; st.active[1] += filt; st.active[2] += slow; st.active[3] += int(dal)
                st.rows.append([row["sample_seq"], row["time_ms"], row["condition"], row["armed_mask"], row["payload_on_any"],
                                row["temp_c"], row["vccint_v"]] + [int(x) for x in raw_counts]
                               + [round(s, 4), raw, filt, slow, int(dal), likely,
                                  sum(1 << j for j in range(4) if st.found[j]), st.cmd_mode])
                now = time.time()
                if (alarm_any) != prev.get("alarm_logged", False) and now - prev.get("alarm_t", 0) > 5:
                    prev["alarm_logged"], prev["alarm_t"] = alarm_any, now
                    st.log(("ALARM raised" if alarm_any else "alarm cleared") + f" (commanded: {row['condition']}, score {s:.1f}, likely {likely})")
                if row["armed_mask"] != prev["armed"]:
                    st.log("hardware: armed Trojans = " + (",".join(f"T{j+1}" for j in range(4) if row['armed_mask'] >> j & 1) or "none"))
                if row["payload_on_any"] != prev.get("pay_logged", 0) and now - prev.get("pay_t", 0) > 5:
                    prev["pay_logged"], prev["pay_t"] = row["payload_on_any"], now
                    st.log("hardware: payload ACTIVE = " + (",".join(f"T{j+1}" for j in range(4) if row['payload_on_any'] >> j & 1) or "none"))
                if dal != prev["data"]:
                    st.log("FIFO data error " + ("detected" if dal else "cleared"))
                prev.update(armed=row["armed_mask"], data=dal)
    finally:
        raw_out.close()
        with st.lock:
            st.done = True
            st.link = "finished" if st.n_scored else "no valid data received"
            st.log("data source finished" if st.n_scored else "no valid data received")
            save_scores(st, run_dir)


def save_scores(st, run_dir):
    head = ["sample_seq", "time_ms", "condition_commanded", "armed_mask", "payload_on", "temp_c", "vccint_v"] + list(SENSORS) + \
           ["gmm_score", "raw_anomaly", "alarm_3of5", "alarm_3of20", "t4_data_alarm", "likely_trojan", "found_mask", "cmd_mode"]
    with open(os.path.join(run_dir, "scores.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(head); w.writerows(st.rows)


def snapshot(st):
    with st.lock:
        age = None if st.last_rx is None else round(time.time() - st.last_rx, 1)
        return {
            "label": st.label, "port": st.port, "board": st.board, "link": st.link, "link_age": age,
            "activation": ACTIVATION, "info": st.info, "threshold": st.threshold, "variant": st.variant,
            "status": st.status, "alarm": st.alarm_now, "slow": st.slow_now, "likely": st.likely,
            "data_alarm": st.data_alarm, "armed": st.armed, "payload": st.payload, "mask": st.mask, "found": st.found,
            "scheduled": "+".join(f"T{j+1}" for j in range(4) if st.mask >> j & 1) or "normal",
            "temp": st.temp, "vcc": st.vcc, "n_scored": st.n_scored, "n_cal": st.n_cal, "skipped": st.skipped,
            "bad": [st.stats.get("bad_checksum", 0), st.stats.get("bad_field_count", 0), st.stats.get("not_numeric", 0)],
            "dev": st.dev, "dev_ready": st.dev_ready, "done": st.done,
            "interactive": st.interactive, "cal_done": st.cal_done, "programming": st.programming, "live": st.port is not None,
            "clean": st.clean, "active": st.active,
            "seq": list(st.seq), "counts": [list(c) for c in st.counts], "scores": list(st.scores),
            "alarms": list(st.alarm), "events": list(st.events), "by_cond": {k: v[:] for k, v in st.by_cond.items()},
            "uptime": int(time.time() - st.t0),
            "variants": {v: os.path.exists(variant_bit(v)) for v in VARIANT_DIR},
        }


def send_cmd(st, link, cmd):
    if cmd == "RECAL":
        if link is None or not st.interactive:
            return 409, {"ok": False, "msg": "re-calibration needs the live board with the interactive firmware"}
        try:
            link.write("X")                                      # all Trojans off, then learn the clean state again
        except Exception as e:                                   # noqa: BLE001
            return 500, {"ok": False, "msg": f"could not send: {e}"}
        with st.lock:
            st.reset = True
            st.clean, st.active = [0, 0, 0], [0, 0, 0, 0]
            st.by_cond.clear()
            st.log("re-calibration started: all Trojans disarmed, learning the clean state from the next 200 samples")
        return 200, {"ok": True, "msg": "re-calibrating: Trojans off, 200 clean samples"}
    if not re.fullmatch(r"[FND][1-4]|X", cmd):
        return 400, {"ok": False, "msg": "unknown command"}
    if link is None:
        return 409, {"ok": False, "msg": "replay mode: no board is connected, controls are off"}
    if st.programming:
        return 409, {"ok": False, "msg": "the board is being programmed"}
    if not st.interactive:
        return 409, {"ok": False, "msg": "the firmware is not the interactive one: use Program (or scripts/run_interactive.tcl with collect_interactive.elf)"}
    if not st.cal_done:
        return 409, {"ok": False, "msg": "wait until the calibration (first 200 samples, all Trojans off) has finished"}
    try:
        # Commands are idempotent, so each is sent three times: the board's UART receiver occasionally
        # missed a lone command in testing (2026-12-09); repeats cost nothing.
        for _ in range(3):
            link.write(cmd)
            time.sleep(0.25)
    except Exception as e:                                       # noqa: BLE001
        return 500, {"ok": False, "msg": f"could not send: {e}"}
    with st.lock:
        st.log(f"command sent to the board: {cmd}")
        if cmd[0] in "FN":
            st.cmd_mode = "forced" if cmd[0] == "F" else "natural"
    return 200, {"ok": True, "msg": f"sent {cmd}"}


def program(st, variant):
    """Load the bitstream of a position variant and the interactive firmware (needs the board on JTAG)."""
    bit = variant_bit(variant)
    if bit is None or not os.path.exists(bit):
        return 404, {"ok": False, "msg": f"variant {variant} has not been built"}
    if st.programming:
        return 409, {"ok": False, "msg": "already programming"}
    if not os.path.exists(INTERACTIVE_ELF):
        return 404, {"ok": False, "msg": "collect_interactive.elf is missing"}

    def run():
        with st.lock:
            st.programming = f"programming variant {variant} (about 30 s) ..."
            st.log(f"programming bitstream of variant {variant} and the interactive firmware")
        try:
            r = subprocess.run([XSDB, os.path.join(ROOT, "scripts", "run_interactive.tcl"), bit, INTERACTIVE_ELF],
                               capture_output=True, text=True, timeout=240, cwd=ROOT)
            ok = "ELF running" in r.stdout
            msg = "programmed" if ok else "programming FAILED: " + (r.stdout + r.stderr)[-300:].replace("\n", " ")
        except Exception as e:                                   # noqa: BLE001
            ok, msg = False, f"programming FAILED: {e}"
        with st.lock:
            st.programming = ""
            st.log(f"variant {variant}: {msg}")
            if ok:
                st.variant = variant
                st.reset = True
                st.interactive = False                          # set again when the firmware prints its banner
    threading.Thread(target=run, daemon=True).start()
    return 200, {"ok": True, "msg": f"programming variant {variant}"}


def to_vivado(st):
    """Save the live run so far and open it in the Vivado simulator (python/live_to_sim.py)."""
    with st.lock:
        save_scores(st, st.run_dir)
        n = len(st.rows)
    if n < 10:
        return 409, {"ok": False, "msg": "not enough live samples yet"}
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_to_sim.py")
    subprocess.Popen([sys.executable, script, os.path.join(st.run_dir, "scores.csv"), "--gui"], cwd=ROOT,
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    with st.lock:
        st.log(f"live run ({n} samples) sent to the Vivado simulator; xsim opens in about a minute")
    return 200, {"ok": True, "msg": f"{n} samples sent to Vivado xsim (window opens in about a minute)"}


def make_handler(st, link):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, body, ctype, code=200):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(json.dumps(obj).encode(), "application/json", code)

        def _file_json(self, path):
            if os.path.exists(path):
                self._send(open(path, "rb").read(), "application/json")
            else:
                self._json({"missing": True}, 404)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/state":
                self._json(snapshot(st))
            elif path == "/api/floorplan":
                m = re.search(r"variant=([A-Za-z]+)", self.path)
                v = m.group(1) if m else st.variant
                self._file_json(os.path.join(FLOOR_DIR, f"floorplan_{v}.json"))
            elif path == "/api/compare":
                self._file_json(COMPARE)
            elif path == "/api/sim":
                self._file_json(SIMMATCH)
            elif path in ("/", "/index.html"):
                self._send(open(PAGE, encoding="utf-8").read().encode("utf-8"), "text/html; charset=utf-8")
            elif path.startswith("/assets/"):
                name = os.path.basename(path)
                p = os.path.join(ASSET_DIR, name)
                if not os.path.isfile(p):
                    self.send_error(404)
                    return
                ctype = {".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml"}.get(os.path.splitext(name)[1].lower(), "application/octet-stream")
                self._send(open(p, "rb").read(), ctype)
            else:
                self.send_error(404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                self._json({"ok": False, "msg": "bad JSON"}, 400)
                return
            if self.path == "/api/cmd":
                code, out = send_cmd(st, link, str(body.get("cmd", "")))
            elif self.path == "/api/save":
                with st.lock:
                    save_scores(st, st.run_dir)
                    if link is not None and link.raw is not None:
                        link.raw.flush()
                code, out = 200, {"ok": True, "msg": "saved", "run_dir": st.run_dir}
            elif self.path == "/api/to_vivado":
                code, out = to_vivado(st)
            elif self.path == "/api/program":
                if not body.get("confirm") or link is None:
                    code, out = 409, {"ok": False, "msg": "needs confirm=true and a live board"}
                else:
                    code, out = program(st, str(body.get("variant", "")))
            else:
                code, out = 404, {"ok": False, "msg": "unknown"}
            self._json(out, code)
    return H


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
    ap.add_argument("--activation", choices=["forced", "natural"], default="forced")
    ap.add_argument("--variant", default="A", choices=list(VARIANT_DIR), help="which bitstream is on the board (selects the floorplan)")
    ap.add_argument("--speed", type=float, default=150, help="replay speed in samples per second")
    ap.add_argument("--http-port", type=int, default=HTTP_PORT)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--interactive", action="store_true", help="the board already runs the interactive firmware (its banner was missed)")
    ap.add_argument("--out")
    args = ap.parse_args()
    global ACTIVATION
    if args.activation == "natural":
        ACTIVATION = "NATURAL trigger sequence (FORCE bit 0), performed by the ARM firmware"
    stamp = time.strftime("%Y%m%d_%H%M%S")
    run_dir = args.out or os.path.join(ROOT, "data", "hardware", "runs", stamp + ("_board_replay" if args.from_log else "_board"))
    os.makedirs(run_dir, exist_ok=True)
    label = (f"REPLAYED DATA (recorded real FPGA stream: {os.path.basename(args.from_log)})" if args.from_log
             else f"REAL FPGA DATA (live UART {args.port}, board {args.board})")
    model = load(args.model)
    st = State(label, args.port, float(model["threshold"]), args.board, args.variant)
    st.interactive = bool(args.interactive)
    st.run_dir = run_dir
    link = Link(args) if args.port else None
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", args.http_port), make_handler(st, link))
    except OSError:
        sys.exit(f"Port {args.http_port} is in use: a board dashboard is already running.")
    threading.Thread(target=worker, args=(args, st, run_dir, link), daemon=True).start()
    url = f"http://127.0.0.1:{args.http_port}/"
    print(label); print("output folder:", run_dir); print("dashboard:", url, " (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        with st.lock:
            save_scores(st, run_dir)
        print("saved", run_dir)


if __name__ == "__main__":
    main()

