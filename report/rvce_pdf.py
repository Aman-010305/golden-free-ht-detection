"""RVCE EL/PBL report layout engine (ReportLab).

Reproduces the RVCE ECE report template: cover page with letterhead, 1.5 pt page border,
faded RV-seal watermark, page numbers (roman front matter, arabic body), Contents,
List of Figures / List of Tables with page numbers, figures and tables numbered by
subsection (Figure 5.2.1), captions below figures and above tables.
"""
import base64, io, os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, PageBreak,
                                Table, TableStyle, Image, KeepTogether, Flowable, CondPageBreak,
                                ListFlowable, ListItem, Preformatted)
from PIL import Image as PILImage

F = r"C:\Windows\Fonts"
pdfmetrics.registerFont(TTFont("TNR", os.path.join(F, "times.ttf")))
pdfmetrics.registerFont(TTFont("TNR-B", os.path.join(F, "timesbd.ttf")))
pdfmetrics.registerFont(TTFont("TNR-I", os.path.join(F, "timesi.ttf")))
pdfmetrics.registerFont(TTFont("TNR-BI", os.path.join(F, "timesbi.ttf")))
pdfmetrics.registerFont(TTFont("ARIAL", os.path.join(F, "arial.ttf")))
pdfmetrics.registerFont(TTFont("ARIAL-B", os.path.join(F, "arialbd.ttf")))
pdfmetrics.registerFont(TTFont("MONO", os.path.join(F, "consola.ttf")))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")

PAGE_W, PAGE_H = A4
M = inch

ST = {
    "body": ParagraphStyle("body", fontName="TNR", fontSize=12, leading=18, alignment=TA_JUSTIFY, spaceAfter=7),
    "bullet": ParagraphStyle("bullet", fontName="TNR", fontSize=12, leading=17, alignment=TA_JUSTIFY,
                             leftIndent=22, bulletIndent=8, bulletFontName="TNR", spaceAfter=4),
    "h1": ParagraphStyle("h1", fontName="TNR-B", fontSize=17, leading=22, spaceBefore=6, spaceAfter=10, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="TNR-B", fontSize=14, leading=19, spaceBefore=10, spaceAfter=6, keepWithNext=1),
    "h3": ParagraphStyle("h3", fontName="TNR-B", fontSize=12.5, leading=17, spaceBefore=8, spaceAfter=4, keepWithNext=1),
    "cap": ParagraphStyle("cap", fontName="TNR", fontSize=11.5, leading=15, alignment=TA_CENTER, spaceBefore=3, spaceAfter=10),
    "cell": ParagraphStyle("cell", fontName="TNR", fontSize=10, leading=12.5),
    "cellh": ParagraphStyle("cellh", fontName="TNR-B", fontSize=10, leading=12.5),
    "toc1": ParagraphStyle("toc1", fontName="TNR-B", fontSize=12, leading=18),
    "toc2": ParagraphStyle("toc2", fontName="TNR", fontSize=12, leading=17, leftIndent=22),
    "toc3": ParagraphStyle("toc3", fontName="TNR", fontSize=11, leading=15, leftIndent=44),
    "code": ParagraphStyle("code", fontName="MONO", fontSize=8.6, leading=10.8, leftIndent=8, backColor=colors.HexColor("#f4f4f4"),
                           borderPadding=5, spaceBefore=4, spaceAfter=10),
    "quote": ParagraphStyle("quote", fontName="TNR-I", fontSize=12, leading=18, alignment=TA_JUSTIFY, leftIndent=24, rightIndent=24, spaceAfter=8),
}


import re
def sup(t):
    """2^16 -> 2<super>16</super> in paragraph text."""
    return re.sub(r"2\^(\d+|W)", r"2<super>\1</super>", t)


def roman(n):
    out = ""
    for v, s in ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out += s
            n -= v
    return out


class Marker(Flowable):
    """Zero-size flowable that tells the doc where the arabic-numbered body starts."""
    def __init__(self, kind):
        super().__init__()
        self.kind = kind
    def wrap(self, *a):
        return 0, 0
    def draw(self):
        if self.kind == "body":
            self.canv._doctemplate_ref.body_start = self.canv.getPageNumber()


class Heading(Paragraph):
    def __init__(self, text, level, number):
        self.level, self.number, self.plain = level, number, text
        label = f"{number}&nbsp;&nbsp;&nbsp;{text}" if number else text
        super().__init__(label, ST["h%d" % level])


class Report:
    def __init__(self, logo_png_b64, cover):
        self.cover = cover
        self.logo = io.BytesIO(base64.b64decode(logo_png_b64))
        im = PILImage.open(self.logo).convert("L")
        self.logo_path = os.path.join(os.path.dirname(__file__), "_logo.png")
        im.save(self.logo_path)
        # faded watermark: 8 % ink
        wm = im.point(lambda p: 255 - int((255 - p) * 0.08))
        self.wm_path = os.path.join(os.path.dirname(__file__), "_logo_wm.png")
        wm.save(self.wm_path)
        self.story = []
        self.sec = self.sub = self.subsub = 0
        self.fig = self.tab = 0
        self.figs, self.tabs = [], []   # (number, title, key)
        self.keys_pages = {}            # key -> page label (from previous pass)
        self.toc = []                   # (level, number, text, key)

    # ---------- content API ----------
    def h1(self, text, numbered=True):
        if numbered:
            self.sec += 1; self.sub = 0; self.subsub = 0; self.fig = self.tab = 0
            num = str(self.sec)
        else:
            num = ""
        if self.story and not isinstance(self.story[-1], PageBreak):
            self.story.append(PageBreak())
        self._heading(text, 1, num)

    def h2(self, text):
        self.sub += 1; self.subsub = 0; self.fig = self.tab = 0
        self.story.append(CondPageBreak(1.4 * inch))
        self._heading(text, 2, f"{self.sec}.{self.sub}")

    def h3(self, text):
        self.subsub += 1
        self.story.append(CondPageBreak(1.1 * inch))
        self._heading(text, 3, f"{self.sec}.{self.sub}.{self.subsub}")

    def _heading(self, text, level, num):
        key = f"h{len(self.toc)}"
        h = Heading(text, level, num)
        h._key = key
        self.toc.append((level, num, text, key))
        self.story.append(h)

    def p(self, text, style="body"):
        self.story.append(Paragraph(sup(text), ST[style]))

    def quote(self, text):
        self.story.append(Paragraph(text, ST["quote"]))

    def bullets(self, items):
        for t in items:
            self.story.append(Paragraph(sup(t), ST["bullet"], bulletText="\u2022"))
        self.story.append(Spacer(1, 4))

    def code(self, text):
        self.story.append(Preformatted(text, ST["code"]))

    def _num(self, kind):
        if kind == "fig":
            self.fig += 1
            return f"{self.sec}.{self.sub}.{self.fig}" if self.sub else f"{self.sec}.{self.fig}"
        self.tab += 1
        return f"{self.sec}.{self.sub}.{self.tab}" if self.sub else f"{self.sec}.{self.tab}"

    def figure(self, path, caption, width=1.0, max_h=7.6 * inch, rotate=False):
        num = self._num("fig")
        key = f"f{num}"
        w_avail = PAGE_W - 2 * M
        if rotate:
            # landscape figure on its own page: image turned 90 degrees, as large as the frame allows
            rot = os.path.join(os.path.dirname(__file__), "figures", "_rot_" + os.path.basename(path).rsplit(".", 1)[0] + ".png")
            os.makedirs(os.path.dirname(rot), exist_ok=True)
            with PILImage.open(path) as im:
                im.convert("RGB").rotate(90, expand=True).save(rot)
            path = rot
            width, max_h = 1.0, PAGE_H - 2 * M - 1.3 * inch
            if self.story and not isinstance(self.story[-1], PageBreak):
                self.story.append(PageBreak())
        with PILImage.open(path) as im:
            iw, ih = im.size
        w = w_avail * width
        h = w * ih / iw
        if h > max_h:
            h = max_h; w = h * iw / ih
        img = Image(path, width=w, height=h)
        cap = Paragraph(f"<b>Figure {num}:</b> {caption}", ST["cap"])
        cap._key = key
        self.figs.append((num, caption, key))
        self.story.append(KeepTogether([Spacer(1, 4), img, cap]))
        if rotate:
            self.story.append(PageBreak())

    def table(self, caption, rows, widths=None, font=10, header=True, zebra=False, align=None):
        num = self._num("tab")
        key = f"t{num}"
        cap = Paragraph(f"<b>Table {num}:</b> {caption}", ST["cap"])
        cap._key = key
        self.tabs.append((num, caption, key))
        cs = ParagraphStyle("c", parent=ST["cell"], fontSize=font, leading=font * 1.25)
        ch = ParagraphStyle("ch", parent=ST["cellh"], fontSize=font, leading=font * 1.25)
        data = []
        for r_i, row in enumerate(rows):
            data.append([Paragraph(sup(str(c)), ch if (header and r_i == 0) else cs) for c in row])
        w_avail = PAGE_W - 2 * M
        if widths:
            tot = sum(widths)
            widths = [w_avail * x / tot for x in widths]
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#555555")),
                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                 ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                 ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dfe9ee")))
        t.setStyle(TableStyle(style))
        if len(rows) <= 14:
            self.story.append(KeepTogether([cap, t, Spacer(1, 12)]))
        else:
            self.story += [CondPageBreak(2 * inch), cap, t, Spacer(1, 12)]

    def pagebreak(self):
        self.story.append(PageBreak())

    # ---------- page drawing ----------
    def _cover(self, c, doc):
        c.saveState()
        L, top = 0.6 * inch, PAGE_H - 0.6 * inch
        c.drawImage(self.logo_path, L, top - 0.97 * inch, 0.97 * inch, 0.97 * inch, mask="auto")
        x = L + 1.07 * inch
        c.setFont("ARIAL-B", 14); c.drawString(x, top - 0.38 * inch, "RV College of Engineering")
        tw = pdfmetrics.stringWidth("RV College of Engineering", "ARIAL-B", 14)
        c.setFont("ARIAL", 6); c.drawString(x + tw + 1, top - 0.30 * inch, "\u00ae")
        c.setFont("ARIAL", 7.5)
        c.drawString(x, top - 0.56 * inch, "Mysore Road, RV Vidyaniketan Post,")
        c.drawString(x, top - 0.68 * inch, "Bengaluru - 560059, Karnataka, India")
        xr = x + 2.75 * inch
        c.setLineWidth(0.6); c.line(xr, top - 0.14 * inch, xr, top - 0.78 * inch)
        c.setFont("ARIAL", 7); c.drawString(xr + 8, top - 0.22 * inch, "NBA Accredited (UG - 6 Years)")
        y = top - 1.08 * inch
        c.setLineWidth(0.9); c.line(L + 1.0 * inch, y, PAGE_W - 0.65 * inch, y)
        c.setFont("ARIAL-B", 10)
        c.drawCentredString(PAGE_W / 2, y - 0.2 * inch, "Department of " + self.cover["dept"])
        c.setLineWidth(1.1); c.line(L, y - 0.3 * inch, PAGE_W - 0.65 * inch, y - 0.3 * inch)
        cx = PAGE_W / 2
        yy = y - 0.85 * inch
        c.setFont("TNR-B", 15)
        for ln in self.cover["dept_caps"]:
            c.drawCentredString(cx, yy, ln); yy -= 19
        yy -= 20
        c.setFont("TNR-B", 14)
        c.drawCentredString(cx, yy, "Experiential Learning / Project Based Learning"); yy -= 26
        c.drawCentredString(cx, yy, self.cover["course"]); yy -= 24
        c.drawCentredString(cx, yy, "ACY " + self.cover["acy"]); yy -= 40
        c.setFont("TNR-B", 17)
        for ln in self.cover["title"]:
            c.drawCentredString(cx, yy, ln); yy -= 22
        yy -= 26
        c.setFont("TNR-B", 14); c.drawCentredString(cx, yy, "TEAM DETAILS"); yy -= 14
        cw = 1.75 * inch; tx = cx - 1.5 * cw; rh = 22
        rows = [("SL NO", "USN", "STUDENT NAME")] + self.cover["team"]
        c.setFont("TNR-B", 13); c.setLineWidth(0.8)
        for r in rows:
            c.rect(tx, yy - rh, 3 * cw, rh)
            for k in (1, 2):
                c.line(tx + k * cw, yy, tx + k * cw, yy - rh)
            for k, v in enumerate(r):
                c.drawCentredString(tx + cw * (k + 0.5), yy - rh + 7, v)
            yy -= rh
        yy -= 46
        c.setFont("TNR-B", 14); c.drawCentredString(cx, yy, "MENTOR DETAILS"); yy -= 26
        c.setFont("TNR-B", 13)
        for ln in self.cover["mentor"]:
            c.drawCentredString(cx, yy, ln); yy -= 20
        c.restoreState()

    def _bg(self, c, doc):
        c._doctemplate_ref = doc
        if c.getPageNumber() == 1:
            self._cover(c, doc)
            return
        c.saveState()
        c.setLineWidth(1.5)
        c.rect(0.5 * inch, 0.5 * inch, PAGE_W - inch, PAGE_H - inch)
        s = 3.75 * inch
        c.drawImage(self.wm_path, (PAGE_W - s) / 2, (PAGE_H - s) / 2, s, s, mask="auto")
        c.restoreState()

    def _fg(self, c, doc):
        n = c.getPageNumber()
        if n == 1:
            return
        c.setFont("TNR", 12)
        c.drawCentredString(PAGE_W / 2, 0.5 * inch + 16, self.page_label(doc, n))

    def page_label(self, doc, n):
        bs = getattr(doc, "body_start", None)
        if bs is None or n < bs:
            return roman(n - 1)
        return str(n - bs + 1)

    # ---------- front matter from last pass ----------
    def _front(self):
        out = [PageBreak()]
        pg = lambda k: self.keys_pages.get(k, "00")
        out.append(Paragraph("Contents", ST["h1"]))
        rows = []
        for level, num, text, key in self.toc:
            st = ST["toc%d" % min(level, 3)]
            if level > 2:
                continue
            label = f"{num}&nbsp;&nbsp;{text}" if num else text
            rows.append([Paragraph(label, st), Paragraph(pg(key), ParagraphStyle("r", parent=st, alignment=2, leftIndent=0))])
        t = Table(rows, colWidths=[PAGE_W - 2 * M - 0.6 * inch, 0.6 * inch])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("TOPPADDING", (0, 0), (-1, -1), 0),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
        out += [t, PageBreak()]
        for title, items, word in (("List of Figures", self.figs, "Figure No."), ("List of Tables", self.tabs, "Table No.")):
            out.append(Paragraph(title, ST["h1"]))
            rows = [[Paragraph(f"<b>{word}</b>", ST["cell"]), Paragraph("<b>Title</b>", ST["cell"]),
                     Paragraph("<b>Page No.</b>", ParagraphStyle("c", parent=ST["cell"], alignment=TA_CENTER))]]
            for num, cap, key in items:
                short = cap.split(". ")[0].split(": ")[0]
                rows.append([Paragraph(num, ParagraphStyle("c", parent=ST["cell"], alignment=TA_CENTER, fontSize=10.5)),
                             Paragraph(short, ParagraphStyle("c2", parent=ST["cell"], fontSize=10.5)),
                             Paragraph(pg(key), ParagraphStyle("c", parent=ST["cell"], alignment=TA_CENTER, fontSize=10.5))])
            t = Table(rows, colWidths=[0.95 * inch, PAGE_W - 2 * M - 1.85 * inch, 0.9 * inch], repeatRows=1)
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
                                   ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
            out += [t, PageBreak()]
        out.append(Marker("body"))
        return out

    def reset(self):
        self.story = []
        self.sec = self.sub = self.subsub = 0
        self.fig = self.tab = 0
        self.figs, self.tabs, self.toc = [], [], []

    def build(self, path, make_body, passes=4):
        for _ in range(passes):
            self.reset()
            make_body(self)
            body = self.story
            report = self
            found = {}

            class Doc(BaseDocTemplate):
                def afterFlowable(self, fl):
                    key = getattr(fl, "_key", None)
                    if key:
                        found[key] = report.page_label(self, self.canv.getPageNumber())
                    if isinstance(fl, Heading) and fl.level <= 2:
                        k = fl._key
                        self.canv.bookmarkPage(k)
                        self.canv.addOutlineEntry(fl.plain if not fl.number else f"{fl.number} {fl.plain}", k,
                                                  level=fl.level - 1, closed=fl.level > 1)

            doc = Doc(path, pagesize=A4, leftMargin=M, rightMargin=M, topMargin=M, bottomMargin=M,
                      title=" ".join(self.cover["title"]), author="RVCE ECE PBL team")
            doc.body_start = None
            frame = Frame(M, M, PAGE_W - 2 * M, PAGE_H - 2 * M, id="f", leftPadding=0, rightPadding=0,
                          topPadding=0, bottomPadding=0)
            doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=self._bg, onPageEnd=self._fg)])

            story = [Spacer(1, 1)] + self._front() + body
            doc.build(story)
            stable = found == self.keys_pages
            self.keys_pages = found
            if stable:
                break
        return doc
