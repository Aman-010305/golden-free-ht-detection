"""Builds the two-sided EL poster (front + reverse) from the RVCE SDG poster sample.

    python poster/build_poster.py

Keeps every shape and style of the sample (5th_sem_sdg_poster.pptx) and replaces the text, tables and
pictures with this project's content. The "Scan to view" boxes are left empty on purpose.
"""
import copy
import os
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SAMPLE = r"C:\Users\LENOVO\Downloads\5th_sem_sdg_poster.pptx"
OUT = os.path.join(ROOT, "poster", "HT_Detection_Poster.pptx")
FIG = os.path.join(ROOT, "reports", "figures")

TITLE = "Golden-Free Hardware Trojan Detection"
TITLE2 = "in an AXI4-Lite Memory Controller"
SHORT = "Golden-Free Hardware Trojan Detection in an AXI4-Lite Memory Controller"

p = Presentation(SAMPLE)
S1, S2 = p.slides[0], p.slides[1]


def sh(slide, n):
    for s in slide.shapes:
        if s.name.startswith(f"Google Shape;{n};"):
            return s
    raise KeyError(n)


def set_par(par, text):
    runs = par.runs
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)


def set_pars(shape, texts):
    """One text per paragraph; extra paragraphs are removed, missing ones copied from the last."""
    tf = shape.text_frame
    while len(tf.paragraphs) < len(texts):
        tf.paragraphs[-1]._p.addnext(copy.deepcopy(tf.paragraphs[-1]._p))
    for par in list(tf.paragraphs)[len(texts):]:
        par._p.getparent().remove(par._p)
    for par, t in zip(tf.paragraphs, texts):
        set_par(par, t)


def set_bullets(shape, texts):
    """Paragraphs are [bullet run (bold), text run]; keep the bullet and replace the text."""
    tf = shape.text_frame
    while len(tf.paragraphs) < len(texts):
        tf.paragraphs[-1]._p.addnext(copy.deepcopy(tf.paragraphs[-1]._p))
    for par in list(tf.paragraphs)[len(texts):]:
        par._p.getparent().remove(par._p)
    for par, t in zip(tf.paragraphs, texts):
        runs = par.runs
        runs[0].text = "•  "
        runs[1].text = t
        for r in runs[2:]:
            r._r.getparent().remove(r._r)


def set_cell(cell, text):
    par = cell.text_frame.paragraphs[0]
    if par.runs:
        set_par(par, text)
    elif text:
        r = par.add_run(); r.text = text


def drop_rows(table, idx):
    trs = table._tbl.tr_lst
    for i in sorted(idx, reverse=True):
        table._tbl.remove(trs[i])


def remove(shape):
    shape._element.getparent().remove(shape._element)


# ============================== FRONT ==============================
set_pars(sh(S1, 86), ["Dept. of ECE · Experiential Learning · SDG 9"])
set_pars(sh(S1, 87), [TITLE, TITLE2])
for par in sh(S1, 87).text_frame.paragraphs:
    for r in par.runs:
        r.font.size = Pt(24)
set_pars(sh(S1, 88), ["Ring-oscillator sensors + GMM on PYNQ-Z2"])
set_pars(sh(S1, 90), ["Nikhil Kumar (1RV24EC136)", "Aman Soni (1RV24EC021)", "Mohammad Asif (1RV24EC123)",
                      "Annem Ganith Reddy (1RV24EE006)", "Aditya Narayan Tiwari (1RV24ET005)"])
set_pars(sh(S1, 92), ["Dr. S Praveen, Assistant Professor"])

# 1 objectives
set_bullets(sh(S1, 96), [
    "To design and verify an AXI4-Lite memory controller with four hardware Trojans (T1-T4) and eight "
    "on-chip ring-oscillator sensors read by the ARM processor.",
    "To detect and name an active Trojan live on the PYNQ-Z2 with a golden-free GMM and under 0.1 % false alarms."])

# 2 methodology (7 boxes: title + body)
meth = [
    ("Literature review", "IEEE 2020-2025, golden-free methods"),
    ("Problem definition", "tiny Trojan effect, sensor drift"),
    ("RTL design", "AXI4-Lite, FIFO, Trojans T1-T4"),
    ("Sensors", "8 ring oscillators, safe scan"),
    ("Detector", "golden-free GMM, calibrated"),
    ("Live detection", "3-of-5, 3-of-20, T4 FIFO check"),
    ("Validation", "3 positions, golden, xsim replay"),
]
for n, (a, b) in zip((101, 104, 107, 110, 113, 116, 119), meth):
    set_pars(sh(S1, n), [a, b])

# 3 tools
set_bullets(sh(S1, 123), [
    "PYNQ-Z2 (Zynq-7020) FPGA board",
    "Vivado 2025.2: synthesis, implementation, xsim",
    "Vitis bare-metal C firmware on the ARM core",
    "Python: scikit-learn GMM, live dashboard",
    "Self-checking Verilog testbenches (5)",
    "xsdb / JTAG and UART for board runs",
])

# results graphs (replace the two pictures)
for n in (126, 127):
    remove(sh(S1, n))
pic1 = S1.shapes.add_picture(os.path.join(FIG, "gmm_trojan_vs_golden.png"), Inches(6.0), Inches(6.72), width=Inches(2.65))
pic2 = S1.shapes.add_picture(os.path.join(FIG, "vivado_live_trojan_chip_gmm.jpg"), Inches(8.8), Inches(6.72), width=Inches(2.45))
for pic in (pic1, pic2):
    pic.line.color.rgb = RGBColor(0xC8, 0xD0, 0xDC); pic.line.width = Pt(0.75)
set_pars(sh(S1, 128), ["GMM score: Trojan chip vs golden chip"])
set_pars(sh(S1, 129), ["Vivado replay of the live run"])
for n in (128, 129):
    sh(S1, n).top = Inches(8.12)

# 4 experimental work table (header + 7 rows)
rows = [
    ("RTL testbenches", "5 self-checking, xsim", "0 errors"),
    ("Trojans T1-T4", "trigger + payload", "22/22 checks"),
    ("RO sensors (8)", "supply-noise sensing", "0.2-0.6 % slower"),
    ("GMM detector", "golden-free, live", "0.01 % false alarms"),
    ("Detection T1-T3", "live on PYNQ-Z2", ">99 % (T2 99 %)"),
    ("T4 FIFO read-back", "data-path Trojan", "98.6 %"),
    ("Board vs RTL replay", "Vivado xsim", "0 mismatches"),
]
t = sh(S1, 133).table
for i, row in enumerate(rows, start=1):
    for j, v in enumerate(row):
        set_cell(t.cell(i, j), v)

# 5 results and discussions
set_bullets(sh(S1, 137), [
    "Live on the board (24,233 samples): T1, T3 > 99 %, T2 99 % with the slow alarm, T4 98.6 % by FIFO check.",
    "False alarms 0.01 %, below the 0.1 % target.",
    "Same result at three Trojan positions (A, B, C): detection 99.8-100 %.",
    "A golden from 2 days earlier gives 99 % false alarms; golden-free calibration avoids it.",
    "Real Trojan-free bitstream: golden-free matches a same-day golden.",
    "Vivado replay: 0 mismatches over 14,144 + 15,483 samples.",
    "Limits: effect is only 0.2-0.6 %; needs a trusted calibration period; one board.",
])

# 6 conclusion
conc = sh(S1, 141)
set_par(conc.text_frame.paragraphs[0],
        "A golden-free monitor on a low-cost PYNQ-Z2 detects and names active Trojans live, with 0.01 % false alarms.")
pn = conc.text_frame.paragraphs[1]
pn.runs[1].text = " more boards and Trojan types, longer drift study, automatic recalibration."

# 8 scan to view: empty frames, labels only
def empty_frame(slide, pic):
    l, t_, w, h = pic.left, pic.top, pic.width, pic.height
    remove(pic)
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l, t_, w, h)
    box.fill.background()
    box.line.color.rgb = RGBColor(0x9A, 0xA5, 0xB5); box.line.width = Pt(1.25); box.line.dash_style = MSO_LINE.DASH
    box.shadow.inherit = False
    return box
for n in (145, 147, 149):
    empty_frame(S1, sh(S1, n))
set_pars(sh(S1, 146), ["Project slides"])
set_pars(sh(S1, 148), ["Project report"])
set_pars(sh(S1, 150), ["Project files"])

# 7 references
set_pars(sh(S1, 154), [
    "[1] Xiao & Feng. RO Network Supply-Noise Monitoring. AEMCSE, 2020.",
    "[2] Pyrgas et al. ROs Without a Combinatorial Loop for HT Detection. DSD, 2020.",
    "[3] Pearce et al. Detecting HTs in PCBs Using Side Channel Loopbacks. TVLSI, 2022."])
set_pars(sh(S1, 155), [
    "[4] Ghimire et al. Golden-Free ML Approach for FPGA HT Detection. NAECON, 2023.",
    "[5] Ghimire et al. Reference-Free Clustering. VLSID, 2024.",
    "[6] Saraf et al. Deep Learning, PUF and Side-Channel HT Detection. SATC, 2025."])
set_pars(sh(S1, 156), [
    "[7] ARM Ltd. AMBA AXI and ACE Protocol Specification, 2013.",
    "[8] Reynolds. Gaussian Mixture Models. Encyclopedia of Biometrics, 2009."])
for n in (154, 155, 156):
    for par in sh(S1, n).text_frame.paragraphs:
        for r in par.runs:
            r.font.size = Pt(8.5)
sh(S1, 156).width = Inches(3.35)
set_pars(sh(S1, 159), ["Golden-Free Hardware Trojan Detection · Front"])

# ============================== REVERSE ==============================
set_pars(sh(S2, 165), ["RV COLLEGE OF ENGINEERING® · ECE"])
set_pars(sh(S2, 167), ["Golden-Free Hardware Trojan Detection on PYNQ-Z2"])
set_pars(sh(S2, 168), ["Guide: Dr. S Praveen"])
set_pars(sh(S2, 204), ["Golden-Free Hardware Trojan Detection · Reverse"])

# A courses (9 mapped)
courses = {
    "MA231AT": "Statistics, Gaussian models and matrix maths for the GMM",
    "EC234AI": "RTL design of the AXI4-Lite slave, FIFO and Trojans",
    "EC233AI": "Inverter delay and supply-voltage effect on ring oscillators",
    "EC241AT": "Random variables and Gaussian distributions for scoring",
    "EI243AI": "ARM-side C firmware, drivers and board bring-up",
    "EC247DL": "Problem definition and creative solution approach",
    "HS248AT": "Ethics and responsibility in hardware security work",
    "EC352IA": "FPGA implementation, placement, timing and resources",
    "EC354TA": "SoC partitioning: ARM control with programmable logic",
}
t = sh(S2, 175).table
drop = [i for i, r in enumerate(t.rows) if i > 0 and t.cell(i, 1).text_frame.text.strip() not in courses]
drop_rows(t, drop)
for i in range(1, len(t.rows)):
    set_cell(t.cell(i, 3), courses[t.cell(i, 1).text_frame.text.strip()])
set_pars(sh(S2, 174), ["Total courses mapped: 9"])
for r in t.rows:
    r.height = Inches(0.33)

# B objectives -> COs
t = sh(S2, 180).table
objs = [
    ("Obj. 1: AXI4-Lite controller, Trojans, RO sensors", "CO1, CO4",
     "Creative problem solving; HDL design with Vivado and xsim"),
    ("Obj. 2: golden-free GMM, live detection and naming", "CO2, CO4",
     "Literature review and data analysis; ARM firmware and Python tools"),
    ("Obj. 3: validate on board and in Vivado", "CO2, CO3",
     "Testing, honest reporting and team execution"),
]
for i, row in enumerate(objs, start=1):
    for j, v in enumerate(row):
        set_cell(t.cell(i, j), v)

# C applicable WKs
t = sh(S2, 185).table
wks = ["WK2: statistics, GMM scoring, data analysis",
       "WK3, WK4: digital design, VLSI, hardware security",
       "WK5, WK6: resource use, Vivado / PYNQ-Z2 practice",
       "WK7, WK9: supply-chain trust, authorised experiments",
       "WK8: current IEEE research literature (2020-2025)"]
for i, v in enumerate(wks, start=1):
    set_cell(t.cell(i, 0), v)

# D programme outcomes: evidence column
t = sh(S2, 190).table
evid = ["Digital design, AXI4-Lite, statistics (GMM)",
        "Tiny Trojan effect vs 10 % sensor drift",
        "Controller, Trojans, sensors, detector designed",
        "Positions A, B, C; real golden bitstream test",
        "Vivado, xsim, Vitis, PYNQ-Z2, Python",
        "Trust in chips and the hardware supply chain",
        "Authorised experiments; limits stated",
        "Five-member team execution",
        "Report, poster, slides, demo",
        "Planned in EL schedule",
        "Learnt GMM, ring oscillators, AXI"]
for i, v in enumerate(evid, start=1):
    set_cell(t.cell(i, 5), v)

# SDG 9 box
set_pars(sh(S2, 192), [
    "SDG 9: Industry, Innovation and Infrastructure",
    "Target 9.1 resilient infrastructure: golden-free Trojan detection protects chips in critical electronics "
    "without needing a trusted reference chip (PO6, PO7).",
    "Target 9.5 research and innovation: RO sensors + GMM detector designed, built and measured on a PYNQ-Z2 "
    "(PO3, PO4, PO5).",
    "PSO1, PSO2, PSO3: semiconductor technology, embedded systems and modern design tools.",
])

# E scan to view: empty frames, labels only
for n in (196, 198, 200):
    empty_frame(S2, sh(S2, n))
set_pars(sh(S2, 197), ["Project slides", "Experiential Learning deck"])
set_pars(sh(S2, 199), ["Project report", "In-depth report PDF"])
set_pars(sh(S2, 201), ["Project files", "RTL, results"])

p.save(OUT)
print("saved", OUT)
