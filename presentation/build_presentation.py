"""Fill the RVCE PBL template (base.pptx, 18 slides) with the HT-detection project content."""
import copy
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.oxml.ns import qn
from lxml import etree

ROOT = r"C:\RVCE\AXI4_Lite_Slave_RTL_Design_and_Simulation"
TEAL = RGBColor(0x17, 0x60, 0x7D)
NAVY = RGBColor(0x1F, 0x38, 0x64)
RED = RGBColor(0xC0, 0x00, 0x00)
GREEN = RGBColor(0x2E, 0x7D, 0x32)
AMBER = RGBColor(0xC7, 0x7C, 0x02)
INK = RGBColor(0x22, 0x22, 0x22)
MUTED = RGBColor(0x59, 0x59, 0x59)
TINT = RGBColor(0xE8, 0xF0, 0xF4)
TINT_R = RGBColor(0xFB, 0xE9, 0xE9)
TINT_G = RGBColor(0xE8, 0xF3, 0xE9)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Calibri"

p = Presentation(ROOT + r"\presentation\template_base_v2.pptx")   # template + 4 blank copies at the end
_lst = p.slides._sldIdLst
_ids = list(_lst)
_new_ids = _ids[20:28]
for _e in _new_ids:
    _lst.remove(_e)
for _e in (_ids[10], _ids[9]):
    _lst.remove(_e)
    _lst.insert(14, _e)
S = list(p.slides)
for _e in _new_ids:
    _lst.append(_e)
NEW = list(p.slides)[20:28]   # top module, RO schematics, AXI waveform, FIFO waveform, research gap, novelty, tb_trojan_all, T4 zoom


# ---------- helpers ----------
def find(slide, text):
    for sh in slide.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip() == text:
            return sh
    return None


def set_run_text(shape, text):
    """Replace the text of a one-paragraph box, keeping the first run's formatting."""
    tf = shape.text_frame
    para = tf.paragraphs[0]
    runs = para.runs
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    for extra in tf.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)


def set_title(slide, old, new, x=3.02, y=1.70, w=17.0):
    sh = find(slide, old)
    if sh.is_placeholder:
        y += 0.14
    set_run_text(sh, new)
    sh.left, sh.top, sh.width, sh.height = Inches(x), Inches(y), Inches(w), Inches(0.92)
    for r in sh.text_frame.paragraphs[0].runs:
        r.font.size = Pt(54); r.font.bold = True; r.font.name = FONT
    return sh


def renumber(slide, n):
    for sh in slide.shapes:
        if (sh.has_text_frame and sh.text_frame.text.strip().isdigit() and Emu(sh.left).inches > 15
                and Emu(sh.top).inches > 11.3 and sh.text_frame.paragraphs[0].runs):
            set_run_text(sh, str(n))


def bullets(para, on=True, level=0):
    pPr = para._p.get_or_add_pPr()
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum", "a:buFont"):
        for e in pPr.findall(qn(tag)):
            pPr.remove(e)
    if on:
        indent = 457200 + level * 457200
        pPr.set("marL", str(indent)); pPr.set("indent", str(-342900))
        f = etree.SubElement(pPr, qn("a:buFont")); f.set("typeface", "Arial")
        c = etree.SubElement(pPr, qn("a:buChar")); c.set("char", "•" if level == 0 else "–")
    else:
        etree.SubElement(pPr, qn("a:buNone"))


def text(slide, x, y, w, h, items, size=28, color=INK, bold=False, bullet=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, space=10, name=None, italic=False):
    """items: list of str or list of runs [(text, {opts})]; a tuple (level, item) indents."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = anchor
    for i, it in enumerate(items):
        level = 0
        if isinstance(it, tuple):
            level, it = it
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.space_after = Pt(space)
        runs = it if isinstance(it, list) else [(it, {})]
        for t, o in runs:
            r = para.add_run()
            r.text = t
            f = r.font
            f.name = FONT
            f.size = Pt(o.get("size", size - 2 * level))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.color.rgb = o.get("color", color)
        if bullet:
            bullets(para, True, level)
    return tb


def box(slide, x, y, w, h, fill=TINT, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=None, radius=0.08):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        s.name = name
    s.fill.solid(); s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line; s.line.width = Pt(2)
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    s.text_frame.text = ""
    return s


def card(slide, x, y, w, h, head, body, fill=TINT, head_color=TEAL, size=24, head_size=28, name=None):
    box(slide, x, y, w, h, fill=fill, name=name)
    text(slide, x + 0.3, y + 0.2, w - 0.6, 0.7, [head], size=head_size, bold=True, color=head_color)
    text(slide, x + 0.3, y + 0.95, w - 0.6, h - 1.1, body, size=size, color=INK, bullet=isinstance(body, list) and len(body) > 1, space=6)


def stat(slide, x, y, w, value, label, color=TEAL, fill=TINT, h=2.1):
    box(slide, x, y, w, h, fill=fill)
    text(slide, x, y + 0.15, w, 1.1, [value], size=60, bold=True, color=color, align=PP_ALIGN.CENTER)
    text(slide, x + 0.2, y + 1.25, w - 0.4, h - 1.3, [label], size=22, color=MUTED, align=PP_ALIGN.CENTER)


def arrow(slide, x1, y1, x2, y2, color=NAVY):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color; c.line.width = Pt(3)
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd")); tail.set("type", "triangle"); tail.set("w", "med"); tail.set("len", "med")
    return c


def picture(slide, path, x, y, w=None, h=None, crop=None, name=None, alt=""):
    pic = slide.shapes.add_picture(path, Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    if crop:
        pic.crop_left, pic.crop_top, pic.crop_right, pic.crop_bottom = crop
        # keep the aspect ratio of the cropped region
        if w and not h:
            iw, ih = pic.image.size
            cw = iw * (1 - crop[0] - crop[2]); ch = ih * (1 - crop[1] - crop[3])
            pic.height = int(pic.width * ch / cw)
    pic.line.color.rgb = RGBColor(0xBF, 0xBF, 0xBF); pic.line.width = Pt(1)
    if name:
        pic.name = name
    pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def caption(slide, x, y, w, t):
    return text(slide, x, y, w, 0.5, [t], size=20, color=MUTED, italic=True)


def notes(slide, t):
    slide.notes_slide.notes_text_frame.text = t


def remove(shape):
    shape._element.getparent().remove(shape._element)


def table(slide, x, y, w, rows, colw, size=22, head_fill=TEAL, row_h=0.62, bold_first_col=False, fills=None):
    shp = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    tbl = shp.table
    for j, cw in enumerate(colw):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.12)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            para = tf.paragraphs[0]
            runs = val if isinstance(val, list) else [(str(val), {})]
            for t, o in runs:
                r = para.add_run(); r.text = t
                r.font.name = FONT; r.font.size = Pt(o.get("size", size))
                r.font.bold = o.get("bold", i == 0 or (bold_first_col and j == 0))
                r.font.color.rgb = WHITE if i == 0 else o.get("color", INK)
            para.alignment = PP_ALIGN.CENTER if (i == 0 or j > 0) else PP_ALIGN.LEFT
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = head_fill
            elif fills and fills.get(i):
                cell.fill.fore_color.rgb = fills[i]
            else:
                cell.fill.fore_color.rgb = TINT if i % 2 else WHITE
    return shp


def fill_table_cell(cell, t, size=22, bold=False, align=PP_ALIGN.LEFT):
    tf = cell.text_frame
    para = tf.paragraphs[0]
    if para.runs:
        para.runs[0].text = t
        for r in para.runs[1:]:
            r._r.getparent().remove(r._r)
        r = para.runs[0]
    else:
        r = para.add_run(); r.text = t
    r.font.size = Pt(size); r.font.bold = bold; r.font.name = FONT
    para.alignment = align
    para.line_spacing = 1.0; para.space_before = Pt(0); para.space_after = Pt(0)
    pPr = para._p.get_or_add_pPr()
    for a in ('marL', 'indent'):
        if a in pPr.attrib:
            del pPr.attrib[a]
    for extra in tf.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    return r


TITLE = "Golden-Free Hardware Trojan Detection in an AXI4-Lite Memory Controller Using Ring-Oscillator Sensors and GMM"

# ---------- 1 title ----------
s = S[0]
for sh in s.shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("Implement High-Speed"):
        set_run_text(sh, TITLE)
        for r in sh.text_frame.paragraphs[0].runs:
            r.font.size = Pt(48)
    elif sh.has_text_frame and "Project Based Learning" in sh.text_frame.text:
        for para in sh.text_frame.paragraphs:
            for r in para.runs:
                r.text = r.text.replace("Project Based Learning", "Experiential Learning")
# team table: name | USN, five members
TEAM = [
    ("Nikhil Kumar", "1RV24EC136"),
    ("Aman Soni", "1RV24EC021"),
    ("Mohammad Asif", "1RV24EC123"),
    ("Annem Ganith Reddy", "1RV24EE006"),
    ("Aditya Narayan Tiwari", "1RV24ET005"),
]
_tsh = [sh for sh in s.shapes if sh.has_table][0]
_t = _tsh.table
_tr = _t._tbl.tr_lst
while len(_t._tbl.tr_lst) < len(TEAM):
    _t._tbl.tr_lst[-1].addnext(copy.deepcopy(_t._tbl.tr_lst[-1]))
for i, (name, usn) in enumerate(TEAM):
    _t.rows[i].height = Inches(0.42)
    fill_table_cell(_t.cell(i, 0), name, size=24, align=PP_ALIGN.CENTER)
    fill_table_cell(_t.cell(i, 1), usn, size=24, align=PP_ALIGN.CENTER)
_tsh.top = Inches(6.05)
text(s, 3.85, 8.85, 14.66, 0.55, [[("Mentor: ", {"bold": True}), ("Dr. S Praveen, Assistant Professor, Department of ECE", {})]],
     size=24, align=PP_ALIGN.CENTER, space=0)
notes(s, "Project: detecting hardware Trojans in an AXI4-Lite memory controller on a PYNQ-Z2 board, using on-chip ring-oscillator sensors and a Gaussian Mixture Model, without needing a Trojan-free golden chip.")

# ---------- 2 outline ----------
s = S[1]
for sh in list(s.shapes):
    if sh.has_text_frame and sh.text_frame.text.startswith("About the organization"):
        remove(sh)
    elif sh.is_placeholder and not sh.text_frame.text.strip():
        remove(sh)
for sh in s.shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("Introduction"):
        tf = sh.text_frame
        items = ["Introduction", "Literature Survey", "Research Gap and Novelty", "Motivation", "Problem Statement",
                 "Objectives of the Project", "Design Methodology", "Results Discussion", "Conclusion", "References"]
        _full = [pa for pa in tf.paragraphs if pa.runs]
        for pa in tf.paragraphs:
            if not pa.runs:
                pa._p.getparent().remove(pa._p)
        while len(tf.paragraphs) < len(items):
            tf.paragraphs[-1]._p.addnext(copy.deepcopy(_full[1]._p))
        for para, t in zip(tf.paragraphs, items):
            para.runs[0].text = t
            for r in para.runs[1:]:
                r._r.getparent().remove(r._r)

# ---------- 3 introduction ----------
s = S[2]
set_title(s, "Introduction", "Introduction")
text(s, 1.0, 3.05, 11.4, 7.9, [
    [("Hardware Trojan: ", {"bold": True}), ("a hidden, malicious change to a chip's circuit, inserted by an untrusted designer, IP vendor or foundry", {})],
    "It stays dormant during normal testing and fires only on a rare trigger, then leaks data, corrupts results or wastes power",
    "Each active Trojan switches extra logic, which draws current and slightly lowers the local supply voltage",
    [("Ring oscillators (RO) ", {"bold": True}), ("placed across the PYNQ board run slower when the voltage drops: their counts act as on-chip sensors", {})],
    "This project builds an AXI4-Lite memory controller with four Trojans on a PYNQ-Z2 (Zynq XC7Z020) and detects them from the RO counts with a Gaussian Mixture Model trained only on clean data",
], size=28, bullet=True, space=14)
card(s, 13.0, 3.15, 8.0, 3.7, "Hardware platform", [
    "PYNQ-Z2 board, Zynq-7020 (ARM + PL)", "Vivado / Vitis 2025.2", "8 RO sensors, 4 Trojans T1-T4", "PC link: UART 115200 baud"], size=24)
card(s, 13.0, 7.15, 8.0, 3.7, "Detection idea", [
    "Learn the clean behaviour on this chip", "Flag samples that do not fit it", "No golden (Trojan-free) chip needed"], size=24, fill=TINT_G, head_color=GREEN)
notes(s, "Introduce what a hardware Trojan is and why side-channel sensing with ring oscillators can detect its activation.")

# ---------- 4 literature survey ----------
s = S[3]
tbl = [sh for sh in s.shapes if sh.has_table][0].table
lit = [
    ("Y. Xiao and S. Feng, \"Detecting Hardware Trojans by Monitoring Power-Supply Noise Based on Ring Oscillator Network in FPGA,\" IEEE AEMCSE, 2020",
     "A ring-oscillator network monitors the supply of the whole FPGA; the RO frequency is the sensitive factor for non-destructive detection and locating of the Trojan"),
    ("L. Pyrgas, A. Panagiotarou and P. Kitsos, \"Are Ring Oscillators Without a Combinatorial Loop Good Enough for Hardware Trojan Detection?,\" IEEE Euromicro DSD, 2020",
     "Run-time sensors are mostly classical ROs whose frequency shifts when a Trojan is present; compares new loop-free oscillators statistically as an alternative sensor"),
    ("H. Pearce, V. R. Surabhi, P. Krishnamurthy, J. Trujillo, R. Karri and F. Khorrami, \"Detecting Hardware Trojans in PCBs Using Side Channel Loopbacks,\" IEEE Trans. VLSI Systems, vol. 30, no. 7, 2022",
     "Run-time, data-driven detection from timing, magnetic, power and performance-counter side channels; works without golden boards, but at PCB level with external sensing"),
    ("A. Ghimire, F. Amsaad, T. Hossain, T. Hoque and A. Sherif, \"FPGA Hardware Trojan Detection: Golden-Free Machine Learning Approach,\" IEEE NAECON, 2023",
     "Unsupervised clustering of features from on-chip RO networks detects Trojans on FPGAs without a golden chip, 99 % accuracy; centroid-based clustering performs best"),
    ("A. Ghimire, M. Alkurdi and F. Amsaad, \"Enhancing Hardware Trojan Security through Reference-Free Clustering using Representatives,\" IEEE VLSID, 2024",
     "Reference-free detection combining centroid- and hierarchy-based clustering of RO-network features; 99 % accuracy with lower false-positive rate"),
    ("M. Saraf, A. R. Kulkarni and M. Niamat, \"Detecting Hardware Trojans: Deep Learning Solutions Combining PUF Metrics and Side-Channel Observations,\" IEEE SATC, 2025",
     "Trojan-infected RO-PUF on an Artix-7 (Vivado); CNN, RNN, LSTM on power traces and PUF responses; LSTM reaches 87 % accuracy, trained on Trojan-active data"),
]
# the template table has 5 paper rows: add a sixth by copying the last row
_tr = tbl._tbl.tr_lst
_tr[-1].addnext(copy.deepcopy(_tr[-1]))
for i, (paper, finding) in enumerate(lit, start=1):
    fill_table_cell(tbl.cell(i, 0), str(i), size=22, align=PP_ALIGN.CENTER)
    fill_table_cell(tbl.cell(i, 1), paper, size=20)
    # findings cell: replace bullets with one paragraph
    cell = tbl.cell(i, 2)
    tf = cell.text_frame
    for extra in tf.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    r = fill_table_cell(cell, finding, size=20)
    r.font.bold = False
    bullets(tf.paragraphs[0], False)
    for k in range(3):
        tbl.cell(i, k).vertical_anchor = MSO_ANCHOR.MIDDLE
for i in range(1, 7):
    tbl.rows[i].height = Inches(1.3)
tbl.columns[0].width = Inches(1.0)
tbl.columns[1].width = Inches(9.4)
tbl.columns[2].width = Inches(10.4)
gf = [sh for sh in s.shapes if sh.has_table][0]
gf.top = Inches(2.0)
tbl.rows[0].height = Inches(0.8)
for i in range(1, 7):
    for k in (1, 2):
        for para in tbl.cell(i, k).text_frame.paragraphs:
            for r in para.runs:
                r.font.size = Pt(17)
notes(s, "Six IEEE papers from 2020 to 2025: two on ring-oscillator sensors on FPGAs, one on golden-free run-time detection at board level, two on golden-free clustering of RO-network data, and one deep-learning method on an Artix-7 RO-PUF.")

# ---------- 5 motivation ----------
s = S[4]
set_title(s, "Motivation", "Motivation")
cards = [
    ("Untrusted supply chain", "Chips and PYNQ board designs use third-party IP and outsourced fabrication: anyone in the chain can add a Trojan", TINT, TEAL),
    ("Trojans hide from testing", "A rare trigger (a magic data value, an access count) keeps the Trojan silent during functional tests", TINT, TEAL),
    ("The golden chip problem", "Classic side-channel detection compares with a known-clean chip, which is often unavailable, and sensor drift between days breaks the comparison", TINT_R, RED),
    ("Memory controllers are a prime target", "Every read and write passes through the AXI bus and FIFO: a Trojan here can corrupt or leak all data", TINT, TEAL),
]
for k, (h, b, f, c) in enumerate(cards):
    x = 1.0 + (k % 2) * 10.2
    y = 3.1 + (k // 2) * 4.1
    card(s, x, y, 9.8, 3.7, h, [b], fill=f, head_color=c, size=26, head_size=30)
notes(s, "Why this matters: Trojans are inserted in an untrusted supply chain, and detection that depends on a golden chip is fragile.")

# ---------- 6 problem statement ----------
s = S[5]
set_title(s, "Problem Statement", "Problem Statement")
box(s, 1.0, 3.05, 20.0, 2.75, fill=TINT)
text(s, 1.4, 3.15, 19.2, 2.55, [
    "Design and validate, on a PYNQ-Z2 board, a run-time monitor that detects when a hardware Trojan inside an AXI4-Lite memory controller becomes active, names the Trojan (T1-T4) and keeps false alarms below 0.1 %, using only on-chip ring-oscillator sensors and a model learned on the same chip, with no Trojan-free golden chip."
], size=28, color=NAVY, bold=True, anchor=MSO_ANCHOR.MIDDLE)
_cols = [
    (1.0, "Gap in existing methods", [
        "Side-channel detection compares with a golden chip, which is rarely available",
        "Sensor counts drift with temperature and day: an old golden reference raises 99 % false alarms",
        "Data-path Trojans (T4) change values, not power",
    ], TINT_R, RED),
    (7.8, "Constraints", [
        "Only 8 ring-oscillator sensors and the board's ARM processor",
        "Trojans stay dormant until a rare trigger",
        "Normal operation must stay alarm-free",
    ], TINT, TEAL),
    (14.6, "Success criteria", [
        "> 99 % of active-Trojan samples flagged, correct Trojan named",
        "< 0.1 % false alarms with no Trojan",
        "Board results reproduced in Vivado simulation; same detection at 3 positions and vs. a golden chip",
    ], TINT_G, GREEN),
]
for x, h, items, f, c in _cols:
    box(s, x, 6.15, 6.4, 5.0, fill=f)
    text(s, x + 0.2, 6.25, 6.0, 0.7, [h], size=26, bold=True, color=c)
    text(s, x + 0.2, 7.0, 6.0, 4.1, items, size=21, bullet=True, space=8)
notes(s, "The problem in one sentence, then why existing golden-chip methods fall short, the limits we work under, and the measurable targets the results are checked against.")

# ---------- 7 objectives ----------
s = S[6]
set_title(s, "Objectives of the Project", "Objectives of the Project")
objs = [
    ("1", "Design an AXI4-Lite slave memory controller with a FIFO in Verilog and verify it in Vivado simulation"),
    ("2", "Insert four hardware Trojans T1-T4 with different triggers and payloads, with a safe key-protected arm/force interface"),
    ("3", "Build 8 on-chip ring-oscillator sensors and a scan monitor; stream samples from the Zynq ARM to a PC"),
    ("4", "Train a golden-free Gaussian Mixture Model on clean samples and raise filtered alarms (3-of-5) that name the Trojan"),
    ("5", "Validate live on the PYNQ-Z2: manual activation, three Trojan positions and a real golden chip, and replay the live run in Vivado simulation"),
]
for k, (n, t) in enumerate(objs):
    y = 3.05 + k * 1.62
    c = box(s, 1.0, y, 1.25, 1.25, fill=TEAL, shape=MSO_SHAPE.OVAL)
    text(s, 1.0, y, 1.25, 1.25, [n], size=40, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, space=0)
    text(s, 2.6, y + 0.05, 18.4, 1.3, [t], size=28, anchor=MSO_ANCHOR.MIDDLE)

# ---------- 8 methodology: architecture ----------
s = S[7]
set_title(s, "Design Methodology", "Design Methodology: System Architecture")
cols = [
    (1.0, "ARM processor (PS)", ["Firmware ps_collect.c", "Arms / forces Trojans", "FIFO workload", "Reads sensor snapshot", "Sends D-records on UART"], TINT, TEAL),
    (6.25, "PYNQ board logic (PL)", ["AXI4-Lite slave + register bank", "16 x 8 sync FIFO", "Trojans T1-T4 + control", "Key 0x7A5C protects arming"], TINT_R, RED),
    (11.5, "Sensors + monitor", ["8 ring oscillators (7 LUTs)", "Scan: one RO at a time", "24-bit counters, 2^16 clocks", "Snapshot + status word"], TINT, TEAL),
    (16.75, "PC (Python)", ["Checksum + parse", "Calibrate on clean samples", "GMM score, 3-of-5 alarm", "Identify T1-T4, dashboard", "Replay in Vivado xsim"], TINT_G, GREEN),
]
for x, h, items, f, c in cols:
    box(s, x, 3.2, 4.25, 6.0, fill=f)
    text(s, x + 0.15, 3.35, 3.95, 0.8, [h], size=28, bold=True, color=c, align=PP_ALIGN.CENTER)
    text(s, x + 0.15, 4.3, 3.95, 4.8, items, size=24, bullet=True, space=10)
for x in (5.35, 10.6, 15.85):
    arrow(s, x, 6.2, x + 0.8, 6.2)
text(s, 1.0, 9.6, 20.0, 0.6, ["AXI4-Lite (GP0, 100 MHz) between PS and PL    |    UART0 COM6 at 115200 baud between board and PC"],
     size=22, color=MUTED, align=PP_ALIGN.CENTER, italic=True)
notes(s, "Four parts: the ARM runs the workload and streams samples, the PYNQ board logic holds the controller, Trojans and sensors, and the PC scores each sample.")

# ---------- 9 methodology: trojans + detection ----------
s = S[8]
set_title(s, "Design Methodology", "Design Methodology: Trojans and Detection")
rows = [
    ["Trojan", "Natural trigger", "Payload", "Resources"],
    ["T1", "Data 0xDE then 0xAD pushed", "4096-FF toggle bank (power)", "4097 FF"],
    ["T2", "32nd accepted FIFO pop", "Second toggle bank (power)", "4097 FF"],
    ["T3", "4th FIFO overflow", "BRAM hammer (power + heat)", "32 BRAM36, 309 LUT"],
    ["T4", "0x5A pushed at level >= 8", "Flips bit 0 of next 4 pushes", "in FIFO path"],
]
table(s, 1.0, 3.1, 11.0, rows, [1.4, 3.6, 3.6, 2.4], size=21, row_h=0.95)
caption(s, 1.0, 7.95, 11.0, "Firmware can also force any Trojan on (key-protected) for controlled tests")
steps = [
    ("Calibrate", "200 clean samples on this chip (after 50 settling)"),
    ("Score", "GMM log-likelihood of the 8 RO counts"),
    ("Filter", "Alarm if 3 of last 5 below threshold; slow 3-of-20"),
    ("Identify", "Model names T1-T4; FIFO read-back flags T4"),
]
for k, (h, b) in enumerate(steps):
    y = 3.1 + k * 2.0
    box(s, 12.8, y, 8.2, 1.6, fill=TINT_G if k == 3 else TINT)
    text(s, 13.05, y + 0.1, 2.4, 1.4, [h], size=28, bold=True, color=GREEN if k == 3 else TEAL, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 15.4, y + 0.1, 5.5, 1.4, [b], size=22, anchor=MSO_ANCHOR.MIDDLE)
    if k < 3:
        arrow(s, 16.9, y + 1.62, 16.9, y + 1.98)

# ---------- 10 results: implementation ----------
s = S[9]
set_title(s, "Results Discussion", "Results: PYNQ Board Implementation")
picture(s, ROOT + r"\reports\vivado_gui_20261209\screenshot_01_block_design.jpg", 1.0, 3.1, w=11.6,
        crop=(0.437, 0.19, 0.0065, 0.418), alt="Vivado block design: Zynq PS7, AXI interconnect and the HT detection IP")
caption(s, 1.0, 8.35, 11.6, "Vivado block design: Zynq PS7 -> AXI interconnect -> HT detection IP (ht_detect)")
stat(s, 13.2, 3.1, 3.7, "1840", "LUTs (3.5 % of 53,200)")
stat(s, 17.3, 3.1, 3.7, "10,237", "flip-flops (9.6 %)")
stat(s, 13.2, 5.5, 3.7, "32", "BRAM36 (23 %), all T3")
stat(s, 17.3, 5.5, 3.7, "+0.92 ns", "setup slack at 100 MHz", color=GREEN, fill=TINT_G)
text(s, 13.2, 8.0, 7.8, 3.0, [
    "Timing met: WNS +0.920 ns, WHS +0.018 ns, 0 failing endpoints",
    "Trojans are about half of all flip-flops, yet idle they change nothing visible to the user",
], size=24, bullet=True, space=8)

# ---------- 11 results: simulation ----------
s = S[10]
set_title(s, "Results Discussion", "Results: Vivado Simulation of T1-T4")
picture(s, ROOT + r"\reports\board_dashboard_20261209\assets\sim_timeline.png", 1.0, 3.0, w=11.6,
        alt="xsim timeline of the four Trojan state machines: off, armed, triggered, payload active")
text(s, 13.2, 3.1, 7.8, 0.7, ["What the testbench shows"], size=30, bold=True, color=TEAL)
text(s, 13.2, 3.9, 7.8, 4.2, [
    "Each Trojan stays armed until its natural trigger, then its payload turns on",
    "At the end all four are forced on together",
    "T4 corrupts exactly the bits on the board",
], size=24, bullet=True, space=10)
stat(s, 13.2, 8.4, 3.7, "14 / 14", "testbench checks pass", color=GREEN, fill=TINT_G, h=2.5)
stat(s, 17.3, 8.4, 3.7, "22 / 22", "simulation matches the board", color=GREEN, fill=TINT_G, h=2.5)

# ---------- 12 results: live detection ----------
s = S[11]
set_title(s, "Results Discussion", "Results: Live Detection on the PYNQ-Z2")
cd = CategoryChartData()
cd.categories = ["No Trojan (false alarms)", "T1", "T2", "T3", "T4"]
cd.add_series("Fast alarm (3 of 5)", (0.0001, 0.996, 0.739, 0.998, 0.007))
cd.add_series("Any alarm (incl. slow alarm, FIFO check)", (0.005, 0.996, 0.992, 0.998, 0.986))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1.0), Inches(3.0), Inches(12.6), Inches(8.1), cd)
ch = gf.chart
ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False
ch.legend.font.size = Pt(18); ch.legend.font.name = FONT
ch.has_title = True
ch.chart_title.text_frame.text = "Share of samples with an alarm (live run, 24,233 samples)"
tr = ch.chart_title.text_frame.paragraphs[0].runs[0]; tr.font.size = Pt(22); tr.font.bold = True; tr.font.name = FONT
va = ch.value_axis; va.maximum_scale = 1.0; va.minimum_scale = 0
va.has_major_gridlines = True; va.major_gridlines.format.line.color.rgb = RGBColor(0xD9, 0xD9, 0xD9)
va.tick_labels.font.size = Pt(16); va.tick_labels.number_format = "0%"; va.tick_labels.number_format_is_linked = False
va.format.line.fill.background()
ca = ch.category_axis; ca.tick_labels.font.size = Pt(18); ca.tick_labels.font.name = FONT
plot = ch.plots[0]; plot.gap_width = 60; plot.overlap = -10
plot.has_data_labels = True
dl = plot.data_labels; dl.number_format = "0.0%"; dl.number_format_is_linked = False
dl.position = XL_LABEL_POSITION.OUTSIDE_END; dl.font.size = Pt(14); dl.font.name = FONT
plot.series[0].format.fill.solid(); plot.series[0].format.fill.fore_color.rgb = TEAL
plot.series[1].format.fill.solid(); plot.series[1].format.fill.fore_color.rgb = RGBColor(0x8F, 0xBC, 0xCF)
stat(s, 14.2, 3.1, 6.8, "0.01 %", "false alarms with no Trojan active (fast alarm)", color=GREEN, fill=TINT_G)
stat(s, 14.2, 5.45, 6.8, "> 99 %", "of T1, T3 samples alarmed; T2 99 % incl. slow alarm")
text(s, 14.2, 7.85, 6.8, 3.3, [
    "T4 changes data, not power: the FIFO read-back check catches it (98.6 %)",
    "Correct Trojan named: T1, T3, T4; T2 named together with T1 or T3",
], size=22, bullet=True, space=8)
notes(s, "Live run with the interactive firmware on bitstream A. Trojans were switched on and off from the dashboard; the detector re-learns the clean state after each disarm.")

# ---------- 13 results: live run in Vivado ----------
s = S[12]
set_title(s, "Results Discussion", "Results: Live Board Run Replayed in Vivado")
picture(s, ROOT + r"\reports\live_vivado_20261210\vivado_live_T1_detected.jpg", 1.0, 3.0, w=13.4,
        crop=(0.02, 0.124, 0.008, 0.118), alt="Vivado xsim waveform: board verdict T1+T2 DETECTED while T1 forced, simulated RTL shows T1 state 3")
caption(s, 1.0, 9.85, 13.4, "xsim waveform at T1 forced: board verdict and simulated RTL side by side")
text(s, 15.0, 3.1, 6.0, 0.7, ["In one waveform"], size=30, bold=True, color=TEAL)
text(s, 15.0, 3.9, 6.0, 4.0, [
    "What was commanded on the board",
    "TROJAN_DETECTED and which Trojan (text)",
    "Alarms and GMM score",
    "Board status bits vs. simulated T1-T4 states",
], size=24, bullet=True, space=8)
stat(s, 15.0, 8.3, 6.0, "0", "mismatches between board and RTL (14,144 + 15,483 replayed samples)", color=GREEN, fill=TINT_G, h=2.6)

# ---------- 14 NEW: Vivado replay, Trojan chip vs golden chip ----------
s = S[13]
set_title(s, "Design Methodology", "Results: Vivado Replay, Trojan vs. Golden Chip")
picture(s, ROOT + r"\reports\figures\vivado_live_trojan_chip_gmm.jpg", 1.0, 2.95, w=9.85,
        alt="Vivado xsim waveform of the Trojan-chip live run: alarms, GMM score analog trace dropping during T1-T3, armed bits and simulated Trojan states")
picture(s, ROOT + r"\reports\figures\vivado_live_golden_chip_gmm.jpg", 11.15, 2.95, w=9.85,
        alt="Vivado xsim waveform of the golden-chip live run: same commands, GMM score stays flat, armed bits and Trojan states stay 0")
caption(s, 1.0, 7.4, 9.85, "Trojan chip (bitstream A): T1, T2, T3, T4 forced in turn")
caption(s, 11.15, 7.4, 9.85, "Golden chip (no Trojan logic): the same commands sent")
rows = [
    ["Waveform signal", "Trojan chip", "Golden chip"],
    ["board_armed / sim_armed", "0001, 0010, 0100, 1000 as commanded", "0000 always: nothing to arm"],
    ["GMM_score (analog trace)", "falls far below the threshold for T1-T3", "stays near -9 (x10: -90) all run"],
    ["TROJAN_DETECTED, which_trojan", "T1, T2, T3 by power; T4 by FIFO check", "only short false blips (0.5 % fast alarm)"],
    ["Simulated RTL vs. board", "0 mismatches / 14,144 samples", "0 mismatches / 15,483 samples"],
]
table(s, 1.0, 8.0, 20.0, rows, [5.6, 7.4, 7.0], size=18, row_h=0.6)
notes(s, "Both live board runs were replayed in Vivado xsim with python/live_to_sim.py. The golden run is compiled with -d GOLDEN, so the RTL has no Trojan logic, matching the golden bitstream. The analog row is the GMM model output; the flat line is the alarm threshold -15.4 (x10 = -154).")

# ---------- 15 NEW: GMM model output ----------
s = S[14]
set_title(s, "Design Methodology", "Results: GMM Output, Trojan vs. Golden Chip")
picture(s, ROOT + r"\reports\figures\gmm_trojan_vs_golden.png", 1.0, 2.95, w=13.2,
        alt="GMM score per board sample for the Trojan chip and the golden chip, with threshold and the T1-T4 command windows shaded")
caption(s, 1.0, 9.35, 13.2, "GMM log-likelihood per sample (clipped at -60); dashed line = alarm threshold -15.45")
rows = [
    ["Window", "Trojan: median score", "Trojan: alarm", "Golden: median score", "Golden: alarm"],
    ["No Trojan", "-9.0", "0.0 %", "-9.3", "0.6 %"],
    ["T1 on", [("-263", {"bold": True, "color": RED})], "99.8 %", "-9.6", "0.2 %"],
    ["T2 on", [("-540", {"bold": True, "color": RED})], "61.4 %", "-10.1", "0.0 %"],
    ["T3 on", [("-328", {"bold": True, "color": RED})], "99.8 %", "-9.7", "0.7 %"],
    ["T4 on", "-9.3", "100 % (FIFO)", "-9.2", "0.3 %"],
]
table(s, 14.6, 3.0, 6.4, rows, [1.3, 1.3, 1.25, 1.3, 1.25], size=15, row_h=0.85)
text(s, 14.6, 8.3, 6.4, 2.8, [
    "Same commands, same board: only the chip with Trojans moves the score",
    "T2: 61 % by the fast alarm, 99.8 % with the slow 3-of-20 alarm",
    "T4 does not change power; the FIFO read-back check finds it",
], size=19, bullet=True, space=6)
notes(s, "Alarm = fast 3-of-5 alarm for T1-T3 and the no-Trojan window; for T4 the FIFO data check. T2 is the weakest power signature: the fast alarm fires on 61.4 % of T2 samples, the slow 3-of-20 alarm on 99.8 %. Trojan chip run 20261210_121354, golden run 20261210_120623.")

# ---------- 14 results: positions ----------
s = S[15]
set_title(s, "Results Discussion", "Results: Moving the Trojans (Positions A, B, C)")
picture(s, ROOT + r"\reports\position_variants_20261210\variant_signatures.png", 1.0, 3.0, w=20.0,
        alt="Bar charts: change in each ring-oscillator count when T1-T4 are on, for positions A, B, C and the golden chip")
rows = [
    ["Position (PYNQ board region)", "False alarms", "T1", "T2", "T3", "T4", "Sensor reacting most to T1"],
    ["A  left (X26-65, Y0-74)", "0.03 %", "99.8 %", "99.8 %", "99.8 %", "100 %", "RO1  (-165)"],
    ["B  top-right (X70-109, Y84-149)", "0.01 %", "99.8 %", "99.8 %", "99.8 %", "100 %", "RO5, RO7  (-105)"],
    ["C  bottom-right (X70-109, Y0-74)", "0.00 %", "99.8 %", "99.8 %", "99.8 %", "100 %", "RO7  (-145)"],
]
table(s, 1.0, 7.8, 20.0, rows, [5.6, 2.2, 1.7, 1.7, 1.7, 1.6, 5.5], size=20, row_h=0.62)
caption(s, 1.0, 10.4, 20.0, "Detection is the same at every position, while the sensor pattern points to where the Trojan sits (signature plot above)")
notes(s, "Three bitstreams with the Trojan block in different PYNQ board regions, each programmed and measured on the same board.")

# ---------- 15 results: golden comparison ----------
s = S[16]
set_title(s, "Results Discussion", "Results: Golden-Free vs. Golden Chip")
rows = [
    ["Method", "Needs golden chip?", "False alarms", "Detects active T1-T4", "Detects dormant Trojan"],
    ["This project: calibrated GMM (golden-free)", [("No", {"bold": True, "color": GREEN})], "0.00-0.03 %", "99.8-100 %", "No"],
    ["Golden reference, golden from the same session", "Yes", "0.0 %", "99.5 % / 82 % / 100 % / 100 %", "-"],
    ["Golden reference, golden from 2 days earlier", "Yes", [("99 %", {"bold": True, "color": RED})], "100 %", "-"],
    ["Golden reference vs. real golden bitstream (board)", "Yes", "-", "-", "Yes: clean counts shift up to 3200"],
]
table(s, 1.0, 3.1, 20.0, rows, [7.2, 3.0, 2.6, 4.2, 3.0], size=20, row_h=0.95)
card(s, 1.0, 8.2, 9.7, 2.9, "Golden-free advantage", ["Same detection as a same-day golden, without any trusted chip, and no false alarms from day-to-day drift"],
     fill=TINT_G, head_color=GREEN, size=22)
card(s, 11.3, 8.2, 9.7, 2.9, "Honest limit", ["A golden chip also sees a never-activated Trojan; the golden-free GMM needs the Trojan to switch on"],
     fill=TINT_R, head_color=RED, size=22)
notes(s, "Rows 1-3: recorded pilot data. Row 4: a Trojan-free bitstream was built and measured on the board on 2026-12-10.")

# ---------- 16 conclusion ----------
s = S[17]
set_title(s, "Conclusion", "Conclusion")
text(s, 1.0, 3.05, 12.4, 8.0, [
    "An AXI4-Lite memory controller with four Trojans and eight RO sensors was built, verified in Vivado and run on a PYNQ-Z2",
    "The golden-free GMM detects active Trojans live: T1, T3 > 99 %, T2 99 % (with slow alarm), T4 98.6 % via FIFO check, with 0.01 % false alarms",
    "Results hold when the Trojans are moved to three PYNQ board regions, and the sensor pattern shows the region",
    "Vivado simulation matches the board: 22/22 trigger checks and 0 mismatches over the replayed live runs (14,144 and 15,483 samples)",
    "Without any golden chip, detection matches a same-day golden reference and avoids its drift false alarms",
], size=26, bullet=True, space=14)
card(s, 14.0, 3.15, 7.0, 5.2, "Future scope", [
    "Detect dormant Trojans (combine with a golden snapshot when one exists)",
    "Train identification at every position",
    "Run the GMM on the ARM, no PC needed",
    "More boards to cover chip-to-chip variation",
], fill=TINT, size=24)

# ---------- 17 references ----------
s = S[18]
tbl = [sh for sh in s.shapes if sh.has_table][0].table
refs = [
    ("Y. Xiao and S. Feng, \"Detecting hardware Trojans by monitoring power-supply noise based on ring oscillator network in FPGA,\" IEEE AEMCSE, pp. 410-413, doi:10.1109/AEMCSE50948.2020.00095", "2020"),
    ("L. Pyrgas, A. Panagiotarou and P. Kitsos, \"Are ring oscillators without a combinatorial loop good enough for hardware Trojan detection?,\" Euromicro DSD, pp. 218-221, doi:10.1109/DSD51259.2020.00044", "2020"),
    ("H. Pearce et al., \"Detecting hardware Trojans in PCBs using side channel loopbacks,\" IEEE Trans. VLSI Systems, vol. 30, no. 7, pp. 926-937, doi:10.1109/TVLSI.2022.3171174", "2022"),
    ("A. Ghimire et al., \"FPGA hardware Trojan detection: golden-free machine learning approach,\" IEEE NAECON, pp. 181-186, doi:10.1109/NAECON58068.2023.10365812", "2023"),
    ("A. Ghimire, M. Alkurdi and F. Amsaad, \"Enhancing hardware Trojan security through reference-free clustering using representatives,\" IEEE VLSID, pp. 467-473, doi:10.1109/VLSID60093.2024.00084", "2024"),
    ("M. Saraf, A. R. Kulkarni and M. Niamat, \"Detecting hardware Trojans: deep learning solutions combining PUF metrics and side-channel observations,\" IEEE SATC, doi:10.1109/SATC65530.2025.11137155", "2025"),
    ("ARM Ltd., \"AMBA AXI and ACE Protocol Specification,\" IHI 0022E", "2013"),
    ("D. Reynolds, \"Gaussian mixture models,\" in Encyclopedia of Biometrics, Springer", "2009"),
]
for i, (r_, y) in enumerate(refs, start=1):
    fill_table_cell(tbl.cell(i, 1), r_, size=20)
    fill_table_cell(tbl.cell(i, 2), y, size=20, align=PP_ALIGN.CENTER)
    for k in range(3):
        tbl.cell(i, k).vertical_anchor = MSO_ANCHOR.MIDDLE

# ---------- NEW A: top module ----------
FIG = ROOT + r"\report\figures"
s = NEW[0]
set_title(s, "Design Methodology", "Design Methodology: Top Module ht_detect_ip")
picture(s, FIG + r"\schem_01a.png", 1.0, 3.0, w=8.3,
        alt="Vivado RTL schematic of the top module ht_detect_ip: u_controller and u_monitor joined by trojan_status[63:0]")
caption(s, 1.0, 8.85, 8.3, "RTL schematic of the top module: controller + monitor")
picture(s, FIG + r"\schem_01b.png", 9.9, 3.0, w=11.1,
        alt="Vivado RTL schematic of the controller: register bank, sync FIFO, Trojan controller, T1/T2 toggle banks and T3 BRAM hammer")
caption(s, 9.9, 9.4, 11.1, "Inside u_controller: register bank, FIFO, trojan_ctrl, T1/T2 toggle banks, T3 BRAM hammer")
text(s, 1.0, 9.7, 8.3, 1.6, [
    "Two AXI4-Lite slaves on one clock and reset",
    "Only link: the 64-bit trojan_status label bus",
], size=20, bullet=True, space=4)
text(s, 9.9, 10.1, 11.1, 1.2, [
    "T4 has no block of its own: it flips bit 0 of the FIFO write data inside the controller",
], size=20, bullet=True)
notes(s, "Schematics exported from Vivado 2025.2 with scripts/gen_schematics.tcl (TROJAN_INCLUDE=1, T3_NUM_BRAM=32). The full set of 11 PDFs is in reports/schematics.")

# ---------- NEW B: RO sensor schematics ----------
s = NEW[1]
set_title(s, "Design Methodology", "Design Methodology: Ring-Oscillator Sensors")
picture(s, FIG + r"\schem_01f.png", 1.0, 3.0, w=11.6,
        alt="Vivado RTL schematic of the ring-oscillator scan controller with eight ro_sensor instances")
caption(s, 1.0, 8.9, 11.6, "RTL: scan controller with 8 ro_sensor instances, select muxes, window counter, capture registers")
picture(s, FIG + r"\schem_02e.png", 13.0, 3.0, w=8.0,
        alt="Synthesized schematic of one ring-oscillator cell: one LUT2 NAND and six LUT1 inverters in a closed loop")
caption(s, 13.0, 5.8, 8.0, "Synthesized: one RO cell = LUT2 NAND + 6 LUT1 inverters")
text(s, 13.0, 6.6, 8.0, 4.6, [
    "NAND (INIT 4'h7) enables the ring; its 2nd input closes the loop",
    "DONT_TOUCH keeps the combinational loop after synthesis",
    "8 identical cells, measured 113-126 MHz on the board",
    "Scanned one at a time for 2^16 clocks, 24-bit counts",
], size=21, bullet=True, space=6)
notes(s, "The synthesized schematic confirms each oscillator is exactly the intended 7-stage structure, which is why the eight counts can be compared.")

# ---------- NEW C: AXI waveform ----------
s = NEW[2]
set_title(s, "Results Discussion", "Results: AXI4-Lite Write and Read (Vivado xsim)")
picture(s, ROOT + r"\reports\figures\vivado_wave_axi_write_read.jpg", 1.0, 3.0, w=11.0,
        alt="Vivado xsim waveform of tb_axi4_lite_slave: write 0xA5 to address 0x08, OKAY response, read 0xA5 back from 0x0C")
caption(s, 1.0, 10.5, 11.0, "tb_axi4_lite_slave: write 0x000000A5, then read it back")
text(s, 12.6, 3.0, 8.4, 0.7, ["What the waveform shows"], size=28, bold=True, color=TEAL)
text(s, 12.6, 3.75, 8.4, 3.6, [
    "Write: AWADDR 0x08 (DATA_IN), WDATA 0xA5, WSTRB 0xF; AWVALID/WVALID meet AWREADY/WREADY",
    "Response: BVALID with BRESP = 00 (OKAY), cleared by BREADY",
    "Read: ARADDR 0x0C (DATA_OUT) returns RDATA 0x000000A5",
], size=20, bullet=True, space=6)
rows = [
    ["Testbench (re-run)", "Checks", "Errors"],
    ["tb_sync_fifo", "228", "0"],
    ["tb_axi4_lite_slave", "67", "0"],
    ["tb_trojan", "16", "0"],
    ["tb_trojan_all", "14", "0"],
    ["tb_ro_monitor", "58", "0"],
]
table(s, 12.6, 6.9, 8.4, rows, [4.6, 1.9, 1.9], size=18, row_h=0.6)
notes(s, "Every transfer happens on the clock edge where VALID and READY are both high. All five demonstration testbenches were re-run in Vivado xsim and pass with zero errors.")

# ---------- NEW D: FIFO waveform ----------
s = NEW[3]
set_title(s, "Results Discussion", "Results: Synchronous FIFO (Vivado xsim)")
picture(s, ROOT + r"\reports\figures\vivado_wave_sync_fifo.jpg", 1.0, 3.0, w=20.0,
        alt="Vivado xsim waveform of tb_sync_fifo: four bytes written and read in order, fill to 16 with full high, then simultaneous read and write")
caption(s, 1.0, 7.65, 20.0, "tb_sync_fifo: 16 x 8 FIFO, writes and reads on the rising clock edge")
card(s, 1.0, 8.3, 6.4, 2.5, "1. First in, first out", ["A1, B2, C3, D4 written (level 0 to 4), read back in the same order; empty rises again"], size=20, head_size=24)
card(s, 7.8, 8.3, 6.4, 2.5, "2. Full and overflow", ["0x10-0x1F fill all 16 entries: full rises; the extra write 0xEE is refused, level stays 16"], size=20, head_size=24)
card(s, 14.6, 8.3, 6.4, 2.5, "3. Drain and stream", ["Bytes read back from 0x10 upward; then 5A, 6B written and read with level only 0-1"],
     fill=TINT_G, head_color=GREEN, size=20, head_size=24)
notes(s, "228 checks, 0 errors. The FIFO is the path every Trojan watches for its trigger, and T4's data corruption is caught by reading it back.")

# ---------- NEW E: research gap ----------
s = NEW[4]
set_title(s, "Design Methodology", "Research Gap")
rows = [
    ["Recent work (IEEE, 2020-2025)", "What it achieves", "What is still missing"],
    ["Xiao & Feng 2020 [1]; Pyrgas et al. 2020 [2]", "RO networks on FPGAs sense Trojan supply noise; better oscillator sensors",
     "Sensor level: no learned model, no filtered run-time alarm"],
    ["Pearce et al. 2022 [3]", "Golden-free, run-time detection from several side channels",
     "Board (PCB) level with external sensing, not on-chip"],
    ["Ghimire et al. 2023 [4], 2024 [5]", "Golden-free clustering of on-chip RO data, 99 % accuracy",
     "Evaluated offline on collected data; no live alarm, no naming of the Trojan, no drift handling reported"],
    ["Saraf et al. 2025 [6]", "Deep learning (LSTM) on RO-PUF power traces, 87 %",
     "Needs Trojan-active training data and an external power analyser"],
]
table(s, 1.0, 2.95, 20.0, rows, [5.2, 6.8, 8.0], size=19, row_h=0.95)
box(s, 1.0, 8.55, 20.0, 2.6, fill=TINT_R)
text(s, 1.3, 8.65, 19.4, 0.6, ["Gap addressed by this project"], size=26, bold=True, color=RED)
text(s, 1.3, 9.3, 19.4, 1.8, [
    "No surveyed work runs a golden-free model live on the board with on-chip sensors, keeps false alarms low across "
    "days of sensor drift, names which Trojan is active, also catches a data-path Trojan that changes no power, "
    "and cross-checks the board result against the RTL in simulation.",
], size=22)
notes(s, "Each row is taken from the paper's IEEE abstract. The gap is the combination: on-chip, golden-free, live, drift-robust, identifying, and covering data-path Trojans.")

# ---------- NEW F: novelty ----------
s = NEW[5]
set_title(s, "Design Methodology", "Novelty of the Project")
nov = [
    ("Golden-free and live on the board", "GMM learned on this chip's own clean samples; detects T1-T3 at run time on the PYNQ-Z2 with 0.01 % false alarms"),
    ("Drift-robust features and calibration", "Count minus the 8-sensor mean removes temperature/voltage drift; per-run calibration avoids the 99 % false alarms of a 2-day-old golden"),
    ("Power + data integrity in one detector", "Power side channel for T1-T3 and a FIFO read-back check for T4, which flips data but changes no power"),
    ("Names and locates the Trojan", "Classifier names T1-T4; the sensor pattern shows the Trojan region at positions A, B and C"),
    ("Board run replayed on the RTL", "Live runs (14,144 Trojan-chip and 15,483 golden-chip samples) replayed in Vivado xsim: 0 mismatches; checked against a real Trojan-free golden bitstream"),
]
for k, (h, b) in enumerate(nov):
    y = 2.95 + k * 1.65
    box(s, 1.0, y, 1.25, 1.25, fill=GREEN if k else TEAL, shape=MSO_SHAPE.OVAL)
    text(s, 1.0, y, 1.25, 1.25, [str(k + 1)], size=36, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, space=0)
    box(s, 2.5, y - 0.05, 18.5, 1.4, fill=TINT_G if k % 2 else TINT)
    text(s, 2.75, y, 6.0, 1.3, [h], size=24, bold=True, color=TEAL, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 8.9, y, 11.9, 1.3, [b], size=20, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Novelty is claimed relative to the surveyed 2020-2025 works: the parts exist separately, the combination on one board with live validation is what is new here. Every number is a measured project result.")

# ---------- NEW G: tb_trojan_all waveform ----------
s = NEW[6]
set_title(s, "Results Discussion", "Results: All Four Trojans (tb_trojan_all, xsim)")
picture(s, ROOT + r"\report\figures\wave_trojan_all.png", 0.6, 2.85, w=15.4,
        alt="xsim waveform of tb_trojan_all: T1, T2, T3 and T4 triggered naturally in turn, then all four forced")
caption(s, 0.6, 11.0, 15.4, "tb_trojan_all: natural trigger of T1, T2, T3, T4 in turn, then all four forced (14 checks, 0 errors)")
text(s, 16.3, 2.95, 5.2, 8.0, [
    "T1: armed, then 0xDE, 0xAD pushed: payload_on = 0001 (380 ns)",
    "T2: on the 32nd pop goes ACTIVE, payload follows the popped bits, then EXPIRED (3,080 ns)",
    "T3: FIFO full, fourth rejected push: ACTIVE, payload_on = 0100 (6,230 ns)",
    "T4: 0x5A pushed at level 8 or more: TRIG (7,160 ns)",
    "Finally all four forced together",
], size=19, space=12, bullet=True)
notes(s, "Same register sequences as the board test and the firmware. Event log: T1 active at 380 ns, T2 at 3,080 ns, T3 at 6,230 ns, T4 triggered at 7,160 ns.")

# ---------- NEW H: T4 zoom ----------
s = NEW[7]
set_title(s, "Results Discussion", "Results: T4 Data Corruption (zoom 7.10-7.80 us)")
picture(s, ROOT + r"\report\figures\wave_trojan_t4_zoom.png", 1.0, 2.85, w=20.0,
        alt="Zoom of the T4 phase of tb_trojan_all: bytes 20 21 22 23 written, read back as 21 20 23 22")
caption(s, 1.0, 10.85, 20.0, "0x5A at level 8 or more triggers T4; bytes 20, 21, 22, 23 written are read back as 21, 20, 23, 22 (bit 0 inverted, 4 of 13 bytes wrong)")
notes(s, "0x5A pushed with 8 or more bytes stored triggers T4 (TRIG, then ACTIVE). Bytes 0x20, 0x21, 0x22, 0x23 are written but read back as 0x21, 0x20, 0x23, 0x22: bit 0 of each byte is inverted; the testbench reports 4 of 13 bytes wrong. The same corruption was seen on the board, and the FIFO read-back check is how the detector catches T4, which changes no power.")

# ---------- final order: A, B after slide 9; C, D before the T1-T4 simulation slide ----------
def _sid(slide):
    return [e for e in _lst if int(e.get("id")) == slide.slide_id][0]
for _e in _new_ids:
    _lst.remove(_e)
_i = list(_lst).index(_sid(S[8]))          # after "Trojans and Detection"
_lst.insert(_i + 1, _new_ids[0]); _lst.insert(_i + 2, _new_ids[1])
_i = list(_lst).index(_sid(S[9]))          # after "PYNQ Board Implementation"
_lst.insert(_i + 1, _new_ids[2]); _lst.insert(_i + 2, _new_ids[3])
_lst.insert(_i + 3, _new_ids[6]); _lst.insert(_i + 4, _new_ids[7])
_i = list(_lst).index(_sid(S[3]))          # after "Literature Survey"
_lst.insert(_i + 1, _new_ids[4]); _lst.insert(_i + 2, _new_ids[5])

# ---------- renumber all ----------
for n, sl in enumerate(p.slides, start=1):
    renumber(sl, n)
# the old notes on the first results slide came from the template
notes(S[9], 'Vivado 2025.2 implementation of the full design on the XC7Z020; numbers from the routed design reports.')
notes(S[10], 'tb_trojan_all: natural trigger of each Trojan in turn, then all four forced. The same trigger sequence was run on the board.')
notes(S[12], 'The recorded live run is converted to memory files and replayed in xsim; the real RTL is driven with the same commands the board received.')

p.save(ROOT + r"\presentation\HT_Detection_PBL_Presentation.pptx")
print("saved")


