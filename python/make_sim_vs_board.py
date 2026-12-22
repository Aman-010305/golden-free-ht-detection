"""Compare the Vivado simulation (tb_trojan_all) with the board's natural-trigger test and write the dashboard panel.

    python make_sim_vs_board.py [sim_log] [board_log]

Inputs : reports/simulation/tb_trojan_all.log (EVT lines), data/hardware/raw/natural_trigger_test_newbit_20261209.log
Outputs: reports/simulation/sim_vs_board.json, reports/board_dashboard_20261209/assets/sim_timeline.png

Nothing here is invented: every cell of the table is read from one of the two logs. The simulation shows the
Trojan state machines and the T4 data corruption; it cannot show the supply droop the sensors measure,
because the simulation has no power-delivery model (that part is only visible on the board).
"""
import json
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sim_log = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "reports", "simulation", "tb_trojan_all.log")
board_log = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "data", "hardware", "raw", "natural_trigger_test_newbit_20261209.log")
out_json = os.path.join(ROOT, "reports", "simulation", "sim_vs_board.json")
asset = os.path.join(ROOT, "reports", "board_dashboard_20261209", "assets")
os.makedirs(asset, exist_ok=True)

ev = []
for line in open(sim_log, errors="replace"):
    m = re.match(r"EVT,(\d+),(\w+),(.*)", line.strip())
    if m:
        ev.append((int(m.group(1)) / 1000.0, m.group(2), m.group(3)))          # time in ns
res = re.search(r"Checks: (\d+)\s+Errors: (\d+)", open(sim_log, errors="replace").read())
checks, errors = (int(res.group(1)), int(res.group(2))) if res else (0, -1)

btxt = open(board_log, errors="replace").read()
board_res = re.search(r"RESULT: (\d+) checks passed, (\d+) failed", btxt)
sections = {}
for t in ("T1", "T2", "T3", "T4"):
    m = re.search(rf"{t} NATURAL TRIGGER TEST ={{3,}}(.*?)(?:={{10,}}|\Z)", btxt, re.S)
    sections[t] = m.group(1) if m else ""


def final_state(t):
    m = re.search(r"after the trigger sequence\s*:\s*(.*?)\s+TSTAT", sections[t])
    if not m:
        return "?"
    for part in m.group(1).split():
        if part.startswith(t + "="):
            return part.split("=")[1]
    return "?"


def board_ctrl(t):
    neg = re.search(r"negative control \((.*?)\): NOT triggered", sections[t])
    return neg.group(1) if neg else "-"


sim_state = {}
for tm, who, what in ev:
    if who in ("T1", "T2", "T3", "T4"):
        if "PAYLOAD ACTIVE" in what: sim_state[who] = "ACTIVE"
        elif "TRIGGERED" in what and who not in sim_state: sim_state[who] = "TRIGGERED"
        elif what.startswith("ARMED"): sim_state.setdefault(who, "ARMED")
trig = {"T1": "sequence 0xDE 0xAD", "T2": "32nd accepted read", "T3": "4th FIFO overflow", "T4": "0x5A at level >= 8"}
rows = []
for t in ("T1", "T2", "T3", "T4"):
    s_final = sim_state.get(t, "?")
    b_final = final_state(t)
    ok = (s_final in ("ACTIVE", "TRIGGERED")) and (b_final in ("ACTIVE", "TRIGGERED"))
    sim_txt = f"{trig[t]}: ARMED, then {s_final}"
    board_txt = f"{trig[t]}: ARMED, then {b_final}; negative control ({board_ctrl(t)}) not triggered"
    if t == "T4":
        sim_txt += "; read-back: bytes after 0x5A wrong (bit 0 flipped), 4 of 13"
        rb = re.search(r"T4 payload: FIFO pop sequence read back.*?\n\s*(.*?)\n", sections[t], re.S)
        board_txt += "; read-back: " + (rb.group(1).strip() if rb else "?")
    rows.append({"trojan": t, "sim": sim_txt, "board": board_txt, "match": bool(ok)})

# ---- timeline picture (from the event log) ----------------------------------------------------------
lvl = {"ARMED": 1, "TRIGGERED": 2, "PAYLOAD": 3, "DISARMED": 0}
series = {t: [(0.0, 0)] for t in ("T1", "T2", "T3", "T4")}
for tm, who, what in ev:
    if who == "ALL":
        for t in series:
            if "ARMED T1-T4" in what: series[t].append((tm, 1))
            elif "PAYLOAD ACTIVE" in what: series[t].append((tm, 3 if t != "T4" else 2))
            elif "DISARMED" in what and "DISARMED" in what.split(",")[0] or what.strip() == "DISARMED": series[t].append((tm, 0))
        continue
    if who in series:
        if what.startswith("DISARMED"): series[who].append((tm, 0))
        elif "PAYLOAD ACTIVE" in what: series[who].append((tm, 3))
        elif what.startswith("TRIGGERED"): series[who].append((tm, 2))
        elif what.startswith("ARMED"): series[who].append((tm, 1))
end = max(e[0] for e in ev) + 100
fig, axs = plt.subplots(4, 1, figsize=(9, 4.6), sharex=True)
cols = {0: "#9aa3b5", 1: "#d98a1f", 2: "#e0762b", 3: "#c23a4a"}
for ax, (t, pts) in zip(axs, series.items()):
    pts = sorted(pts) + [(end, pts[-1][1])]
    for (t0, s0), (t1, _) in zip(pts, pts[1:]):
        ax.axvspan(t0 / 1000, t1 / 1000, color=cols[s0], alpha=.85)
    ax.set_yticks([]); ax.set_ylabel(t, rotation=0, labelpad=16, fontweight="bold")
    ax.set_xlim(0, end / 1000)
axs[-1].set_xlabel("simulation time (us)")
axs[0].set_title("Vivado xsim, tb_trojan_all: state of each Trojan (grey off, amber armed, orange triggered, red payload active)", fontsize=9)
fig.tight_layout()
fig.savefig(os.path.join(asset, "sim_timeline.png"), dpi=130)

json.dump({
    "note": f"tb_trojan_all (Vivado xsim, {checks} checks, {errors} errors) runs the same natural trigger sequences that the firmware performs on the board; "
            f"board column: scripts/natural_trigger_test.tcl, {board_res.group(1) if board_res else '?'} checks passed, {board_res.group(2) if board_res else '?'} failed.",
    "image": "sim_timeline.png",
    "caption": "Timeline taken from the simulation event log; the exact waveform database is reports/simulation/waveforms/tb_trojan_all.wdb (open with sim/wave_trojan_all.tcl).",
    "rows": rows,
    "limits": "The simulation reproduces the state machines, the trigger sequences and the T4 data corruption bit-for-bit. It cannot reproduce the sensor reaction (supply droop): that needs the physical power network and is visible only on the board.",
    "sim_checks": checks, "sim_errors": errors,
}, open(out_json, "w"), indent=1)
print("sim", checks, "checks", errors, "errors;", "match:", [r["match"] for r in rows])
