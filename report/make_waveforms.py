"""Render xsim VCD dumps as waveform figures for the project report.

Usage: python report/make_waveforms.py <vcd_dir> <out_dir>
<vcd_dir> holds <tb>/<tb>.vcd produced by xsim (open_vcd / log_vcd of the testbench top).
"""
import sys, os, re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon


def parse_vcd(path):
    sigs, by_id, vals = {}, {}, {}
    scale_ps = 1000  # 1 ns default
    t = 0
    with open(path) as f:
        header = True
        for line in f:
            line = line.strip()
            if not line:
                continue
            if header:
                if line.startswith("$timescale"):
                    m = re.search(r"(\d+)\s*(ps|ns|us)", line + next(f, ""))
                    if m:
                        scale_ps = int(m.group(1)) * {"ps": 1, "ns": 1000, "us": 1000000}[m.group(2)]
                elif line.startswith("$var"):
                    p = line.split()
                    w, code, name = int(p[2]), p[3], p[4]
                    if name not in sigs:
                        sigs[name] = (code, w)
                        by_id.setdefault(code, []).append(name)
                        vals[name] = []
                elif line.startswith("$enddefinitions"):
                    header = False
                continue
            if line[0] == "#":
                t = int(line[1:]) * scale_ps / 1000.0  # ns
            elif line[0] in "bB":
                v, code = line[1:].split()
                for n in by_id.get(code, []):
                    vals[n].append((t, v))
            elif line[0] in "01xXzZ":
                code = line[1:]
                for n in by_id.get(code, []):
                    vals[n].append((t, line[0]))
    return sigs, vals, t


def to_int(v):
    try:
        return int(v, 2)
    except ValueError:
        return None


def draw(vcd, rows, out, t0=None, t1=None, title="", width=15, fmt=None, clock_every=1):
    sigs, vals, tend = parse_vcd(vcd)
    t0 = 0 if t0 is None else t0
    t1 = tend if t1 is None else t1
    fmt = fmt or {}
    h = 0.42 * len(rows) + 0.9
    fig, ax = plt.subplots(figsize=(width, h), dpi=170)
    ax.set_xlim(t0, t1)
    ax.set_ylim(-0.5, len(rows) - 0.2)
    ax.invert_yaxis()
    for i, item in enumerate(rows):
        if item.startswith("--"):
            ax.text(t0, i, item.strip("- "), fontsize=8.5, fontweight="bold", color="#555",
                    va="center", ha="left", transform=ax.transData)
            ax.axhline(i + 0.45, color="#ddd", lw=0.5)
            continue
        name = item
        label = name
        if name not in sigs:
            continue
        w = sigs[name][1]
        ch = [(t, v) for t, v in vals[name]]
        # value at t0
        seg = []
        last = None
        for t, v in ch:
            if t <= t0:
                last = v
            elif t < t1:
                seg.append((t, v))
        pts = ([(t0, last)] if last is not None else []) + seg + [(t1, None)]
        y_hi, y_lo = i - 0.3, i + 0.3
        if w == 1 and name not in fmt:
            xs, ys = [], []
            for k in range(len(pts) - 1):
                ta, va = pts[k]
                tb = pts[k + 1][0]
                y = y_hi if va == "1" else y_lo
                xs += [ta, tb]
                ys += [y, y]
            col = "#1f6f8b" if "clk" not in name.lower() else "#2e8b57"
            ax.plot(xs, ys, color=col, lw=0.9 if "clk" not in name.lower() else 0.5, drawstyle="default")
        else:
            for k in range(len(pts) - 1):
                ta, va = pts[k]
                tb = pts[k + 1][0]
                if tb <= ta:
                    continue
                d = min((t1 - t0) * 0.002, (tb - ta) / 3)
                poly = [(ta, i), (ta + d, y_hi), (tb - d, y_hi), (tb, i), (tb - d, y_lo), (ta + d, y_lo)]
                iv = to_int(va) if va else None
                zero = iv == 0
                ax.add_patch(Polygon(poly, closed=True, fc="#eef6f9" if not zero else "#fafafa",
                                     ec="#1f6f8b", lw=0.7))
                f = fmt.get(name, "hex")
                if iv is None:
                    txt = "X"
                elif f == "hex":
                    txt = format(iv, "X")
                elif f == "dec":
                    txt = str(iv)
                elif f == "bin":
                    txt = format(iv, "0%db" % w)
                elif callable(f):
                    txt = f(iv)
                else:
                    txt = str(iv)
                span = (tb - ta) / (t1 - t0) * width * 72  # points
                if span > 6.5 * len(txt) + 4:
                    ax.text((ta + tb) / 2, i, txt, fontsize=7, ha="center", va="center", color="#111")
        ax.text(-0.005, i, label, fontsize=8.5, ha="right", va="center", transform=ax.get_yaxis_transform(),
                family="monospace")
    ax.set_yticks([])
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)
    ax.set_xlabel("time (ns)", fontsize=9)
    ax.tick_params(axis="x", labelsize=8)
    ax.grid(axis="x", color="#eee", lw=0.5)
    if title:
        ax.set_title(title, fontsize=10, loc="left")
    fig.subplots_adjust(left=0.13, right=0.99, top=0.93 if title else 0.98, bottom=0.6 / h)
    fig.savefig(out)
    plt.close(fig)
    print("wrote", out)


STATE = {0: "OFF", 1: "ARMED", 2: "TRIG", 3: "ACTIVE", 4: "EXPIRED"}

if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    p = lambda n: os.path.join(src, n, n + ".vcd")

    draw(p("tb_sync_fifo"),
         ["-- Clock and reset", "clk", "rst_n", "-- Write interface", "wr_en", "wr_data",
          "-- Read interface", "rd_en", "rd_data", "-- FIFO status", "level", "empty", "full"],
         os.path.join(out, "wave_fifo.png"), fmt={"level": "dec"},
         title="tb_sync_fifo: fill to 16 (full), then empty in FIFO order")

    draw(p("tb_axi4_lite_slave"),
         ["-- Clock and reset", "aclk", "aresetn", "-- Write address (AW)", "awaddr", "awvalid", "awready",
          "-- Write data (W)", "wdata", "wstrb", "wvalid", "wready", "-- Write response (B)", "bresp", "bvalid",
          "bready", "-- Read address (AR)", "araddr", "arvalid", "arready", "-- Read data (R)", "rdata", "rresp",
          "rvalid", "rready"],
         os.path.join(out, "wave_axi.png"), fmt={"wstrb": "bin", "bresp": "bin", "rresp": "bin"},
         title="tb_axi4_lite_slave: write 0xA5 to DATA_IN (0x08), read it back from DATA_OUT (0x0C)")

    st = lambda v: STATE.get(v, str(v))
    draw(p("tb_trojan"),
         ["-- Clock and reset", "aclk", "aresetn", "-- Register write", "awaddr", "wdata", "wvalid", "bvalid",
          "-- Trojan status", "t1_state", "t1_payload", "t4_state", "t4_payload", "activations",
          "-- FIFO read-back", "arvalid", "rvalid", "rdata"],
         os.path.join(out, "wave_trojan.png"),
         fmt={"t1_state": st, "t4_state": st, "activations": "dec"},
         title="tb_trojan: arm T1+T4, trigger T1 with DE AD, trigger T4 (one corrupted byte), disarm")

    draw(p("tb_trojan_all"),
         ["-- Clock and reset", "aclk", "aresetn", "-- Register access", "awaddr", "wdata", "wvalid", "araddr",
          "rdata", "rvalid", "-- Trojan state", "t1_state", "t2_state", "t3_state", "t4_state",
          "-- Payload / armed (T4..T1)", "payload_on", "armed"],
         os.path.join(out, "wave_trojan_all.png"),
         fmt={"t1_state": st, "t2_state": st, "t3_state": st, "t4_state": st, "payload_on": "bin", "armed": "bin"},
         title="tb_trojan_all: natural trigger of T1, T2, T3, T4 in turn, then all four forced", width=16)

    # zoom on the T4 phase of tb_trojan_all
    draw(p("tb_trojan_all"),
         ["aclk", "-- Register access", "awaddr", "wdata", "wvalid", "araddr", "rdata", "rvalid",
          "-- T4", "t4_state", "payload_on", "armed"],
         os.path.join(out, "wave_trojan_t4_zoom.png"), t0=7100, t1=7800,
         fmt={"t4_state": st, "payload_on": "bin", "armed": "bin"},
         title="tb_trojan_all, T4 phase (7.10-7.80 us): 0x5A at level >= 8 triggers T4; read-back bytes 20,21,22,23 return 21,20,23,22")
