"""Show a LIVE board run in the Vivado simulator (xsim).

    python live_to_sim.py <run_dir>/scores.csv [--gui] [--max 20000] [--tick 1000]

The live dashboard (board_dashboard.py) records every sample in scores.csv: what was commanded (mask, forced or
natural), the hardware's own armed/payload bits, the GMM score, raw anomaly, 3-of-5 alarm, slow alarm, FIFO data
alarm and which Trojan was named (found_mask). This script writes them as memory files and runs tb/tb_live_replay.v:
the same activations are applied to the real RTL, and the board's verdict ("T1 DETECTED", ...) is shown as
waveforms next to the simulated Trojan states. With --gui the Vivado simulator window opens with
sim/wave_live_replay.tcl. Without --gui it runs in batch and writes reports/simulation/live_replay_<run>.log/.json.

Long runs are thinned to at most --max samples (every change of any field is always kept).
"""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BIN = os.environ.get("VIVADO_BIN", r"D:\Xilinx_Vivado\2025.2\Vivado\bin")
RTL = ["sync_fifo", "register_bank", "trojan_ctrl", "trojan_toggle_bank", "trojan_bram_hammer", "axi4_lite_slave"]


def txt_hex(s, n=24):
    b = s.encode("ascii")[:n].rjust(n, b" ")
    return b.hex()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scores")
    ap.add_argument("--gui", action="store_true")
    ap.add_argument("--max", type=int, default=25000)
    ap.add_argument("--golden", action="store_true", help="build the RTL without Trojans (golden chip run)")
    ap.add_argument("--threshold", type=float, default=None, help="GMM threshold (default: from models/gmm.joblib)")
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.scores)))
    if not rows:
        sys.exit("no samples")
    recs = []
    for r in rows:
        cond = r.get("condition_commanded") or r.get("condition_scheduled") or "normal"
        mask = 0 if cond == "normal" else sum(1 << i for i in range(4) if f"T{i + 1}" in cond.split("+"))
        nat = int(r.get("cmd_mode", "") == "natural")
        alarm, slow, fifo, raw = (int(r[k]) for k in ("alarm_3of5", "alarm_3of20", "t4_data_alarm", "raw_anomaly"))
        if r.get("found_mask") not in (None, ""):
            found = int(r["found_mask"])
        else:                                        # older runs: same rule as the dashboard
            lk = r.get("likely_trojan", "")
            found = sum(1 << i for i in range(4) if f"T{i + 1}" in lk) | (8 if fifo else 0) if (alarm or slow or fifo) else 0
        score = max(-2 ** 31 + 1, min(2 ** 31 - 1, int(round(float(r["gmm_score"]) * 10))))
        word = (mask & 0xF) | (nat << 4) | ((int(r["armed_mask"]) & 0xF) << 5) | ((int(r["payload_on"]) & 0xF) << 9) | \
               (raw << 13) | (alarm << 14) | (slow << 15) | (fifo << 16) | ((found & 0xF) << 17)
        word |= (score & 0xFFFFFFFF) << 32
        names = [f"T{i + 1}" for i in range(4) if found >> i & 1]
        if names and (alarm or fifo or slow):
            det = "+".join(names) + " DETECTED"
        elif alarm or fifo:
            det = "ANOMALY (cause unknown)"
        elif slow:
            det = "slow alarm"
        else:
            det = "no Trojan"
        cmd = ("+".join(f"T{i + 1}" for i in range(4) if mask >> i & 1) + (" natural" if nat else " forced")) if mask else "all disarmed"
        recs.append((word, det, cmd))
    # thin long runs, keeping every change
    if len(recs) > a.max:
        keep, step = [], max(1, len(recs) // a.max)
        for i, rec in enumerate(recs):
            if i % step == 0 or i == 0 or (rec[0] & 0xFFFFFFFF) != (recs[i - 1][0] & 0xFFFFFFFF):
                keep.append(rec)
        recs = keep[:60000]
    run = os.path.basename(os.path.dirname(os.path.abspath(a.scores)))
    if a.golden:
        run += "_golden"
    thr = a.threshold
    if thr is None:
        try:
            import joblib
            thr = float(joblib.load(os.path.join(ROOT, "models", "gmm.joblib"))["threshold"])
        except Exception:
            thr = -15.45
    work = os.path.join(os.environ.get("TEMP", "."), "ht_sim_run", "live_" + run)
    os.makedirs(work, exist_ok=True)
    with open(os.path.join(work, "live_stim.mem"), "w") as f:
        f.writelines(f"{w:016x}\n" for w, _, _ in recs)
    with open(os.path.join(work, "live_det.mem"), "w") as f:
        f.writelines(txt_hex(d) + "\n" for _, d, _ in recs)
    with open(os.path.join(work, "live_cmd.mem"), "w") as f:
        f.writelines(txt_hex(c) + "\n" for _, _, c in recs)
    n = len(recs)
    with open(os.path.join(work, "live_n.mem"), "w") as f:
        f.write(f"{n:08x}\n{int(round(thr * 10)) & 0xFFFFFFFF:08x}\n")
    files = [os.path.join(ROOT, "rtl", m + ".v") for m in RTL] + [os.path.join(ROOT, "tb", "tb_live_replay.v")]
    run_cmd = lambda c: subprocess.run(c, cwd=work, shell=True, capture_output=True, text=True)
    r = run_cmd(f'"{BIN}\\xvlog.bat" ' + ("-d GOLDEN " if a.golden else "") + " ".join(f'"{x}"' for x in files))
    if r.returncode:
        sys.exit("xvlog failed:\n" + r.stdout[-2000:])
    r = run_cmd(f'"{BIN}\\xelab.bat" tb_live_replay -s live -debug all')
    if r.returncode:
        sys.exit("xelab failed:\n" + r.stdout[-2000:])
    print(f"{n} board samples prepared in {work}")
    if a.gui:
        wave = os.path.join(ROOT, "sim", "wave_live_replay.tcl").replace("\\", "/")
        subprocess.Popen(f'"{BIN}\\xsim.bat" live -gui -tclbatch "{wave}"', cwd=work, shell=True)
        print("Vivado simulator window is opening")
        return
    with open(os.path.join(work, "batch.tcl"), "w") as f:
        f.write("run all\nquit\n")
    r = run_cmd(f'"{BIN}\\xsim.bat" live -tclbatch batch.tcl -log live.log')
    log = open(os.path.join(work, "live.log"), errors="replace").read()
    out_log = os.path.join(ROOT, "reports", "simulation", f"live_replay_{run}.log")
    shutil.copy(os.path.join(work, "live.log"), out_log)
    mism = [l for l in log.splitlines() if l.startswith("LIVE,armed_mask_mismatch_samples")]
    applies = [l for l in log.splitlines() if l.startswith("LIVE,apply")]
    det = {}
    for _, d, _ in recs:
        det[d] = det.get(d, 0) + 1
    summary = {"run": run, "samples_shown": n, "commands_replayed": len(applies),
               "armed_mask_mismatch_samples": int(mism[0].split(",")[-1]) if mism else None,
               "board_verdicts": det, "log": os.path.relpath(out_log, ROOT)}
    json.dump(summary, open(os.path.join(ROOT, "reports", "simulation", f"live_replay_{run}.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
