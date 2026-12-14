"""Small helper layer over python-pptx that reproduces the layout language of the reference deck
(dark cover, light content slides, teal top bar, white cards, kicker + title + subtitle, callout bar, footer)."""
import re
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.oxml.ns import qn
from lxml import etree

FONT, MONO = "Arial", "Courier New"
NAVY, TEAL, SAFFRON, GREEN = "10283A", "0A6C74", "FF9933", "138808"
TEXT, MUTED, BORDER, BG, CALL, WHITE, TRACK = "17313D", "52656C", "C9DAD9", "F5F8F7", "E7F2EF", "FFFFFF", "DFE7E6"
MINT, RED, AMBER, CODEBG = "A8E2D4", "C0392B", "FFB84D", "0E2233"


def rgb(h): return RGBColor.from_string(h)


class Deck:
    def __init__(self, footer_left):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(13.333), Inches(7.5)
        self.blank = self.prs.slide_layouts[6]
        self.footer_left = footer_left
        self.n = 0

    # ---------------- primitives ----------------
    def slide(self, bg=BG):
        s = self.prs.slides.add_slide(self.blank); self.n += 1
        f = s.background.fill; f.solid(); f.fore_color.rgb = rgb(bg)
        return s

    def rect(self, s, x, y, w, h, fill=WHITE, line=BORDER, shape=MSO_SHAPE.RECTANGLE, lw=0.75, radius=None):
        sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
        if fill: sh.fill.solid(); sh.fill.fore_color.rgb = rgb(fill)
        else: sh.fill.background()
        if line: sh.line.color.rgb = rgb(line); sh.line.width = Pt(lw)
        else: sh.line.fill.background()
        sh.shadow.inherit = False
        if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE: sh.adjustments[0] = radius
        return sh

    def line(self, s, x1, y1, x2, y2, color=BORDER, w=1.0, arrow=False):
        c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        c.line.color.rgb = rgb(color); c.line.width = Pt(w)
        if arrow:
            ln = c.line._get_or_add_ln()
            tail = etree.SubElement(ln, qn("a:tailEnd")); tail.set("type", "triangle"); tail.set("w", "med"); tail.set("len", "med")
        return c

    def text(self, s, x, y, w, h, txt, size=14, bold=False, color=TEXT, align="l", anchor="t", font=FONT, italic=False, spacing=None, wrap=True):
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame; tf.word_wrap = wrap
        tf.margin_left = tf.margin_right = Inches(0.04); tf.margin_top = tf.margin_bottom = Inches(0.02)
        tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
        lines = txt if isinstance(txt, list) else [txt]
        for i, ln in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
            if spacing: p.space_after = Pt(spacing)
            self._runs(p, ln, size, bold, color, font, italic)
        return tb

    def _runs(self, p, ln, size, bold, color, font, italic=False):
        """supports **bold** segments inside a string"""
        parts = re.split(r"(\*\*.+?\*\*)", ln)
        for part in parts:
            if not part: continue
            r = p.add_run(); b = bold
            if part.startswith("**") and part.endswith("**"): part, b = part[2:-2], True
            r.text = part; r.font.size = Pt(size); r.font.bold = b; r.font.italic = italic
            r.font.name = font; r.font.color.rgb = rgb(color)

    def bullets(self, s, x, y, w, h, items, size=15, color=TEXT, gap=7, bullet_color=TEAL):
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame; tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.04); tf.margin_top = Inches(0.02)
        for i, it in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(gap)
            pPr = p._p.get_or_add_pPr(); pPr.set("marL", str(int(Inches(0.24)))); pPr.set("indent", str(-int(Inches(0.24))))
            bc = etree.SubElement(pPr, qn("a:buClr")); sc = etree.SubElement(bc, qn("a:srgbClr")); sc.set("val", bullet_color)
            bu = etree.SubElement(pPr, qn("a:buChar")); bu.set("char", "•")
            self._runs(p, it, size, False, color, FONT)
        return tb

    # ---------------- reference-deck building blocks ----------------
    def header(self, s, kicker, title, subtitle, source, page=None):
        self.rect(s, 0, 0, 13.333, 0.12, fill=TEAL, line=None)
        self.rect(s, 0, 0.12, 13.333 * 0.18, 0.04, fill=SAFFRON, line=None)
        self.text(s, 0.58, 0.28, 12, 0.28, kicker, 11, True, TEAL)
        self.text(s, 0.58, 0.62, 12.2, 0.62, title, 29, True, NAVY)
        self.text(s, 0.60, 1.30, 12.1, 0.42, subtitle, 14.5, False, MUTED)
        self.line(s, 0.60, 7.06, 12.73, 7.06, BORDER, 0.75)
        self.text(s, 0.60, 7.11, 4.0, 0.22, self.footer_left, 8.5, True, MUTED)
        self.text(s, 4.2, 7.11, 7.9, 0.22, source, 8, False, MUTED)
        self.text(s, 12.15, 7.09, 0.58, 0.24, f"{page or self.n:02d}", 10, True, TEAL, align="r")

    def card(self, s, x, y, w, h, title=None, tcolor=TEAL, tsize=17, fill=WHITE):
        self.rect(s, x, y, w, h, fill=fill, line=BORDER)
        if title: self.text(s, x + 0.2, y + 0.14, w - 0.4, 0.38, title, tsize, True, tcolor)

    def callout(self, s, txt, y=6.42, h=0.48):
        self.rect(s, 0.60, y, 12.13, h, fill=CALL, line=CALL)
        self.text(s, 0.79, y + 0.02, 11.75, h - 0.04, txt, 13.5, True, TEAL, anchor="m")

    def code(self, s, x, y, w, h, lines, size=10.5, title=None):
        """lines: list of str  or (str, colorhex). $operators highlighted, "strings" mint, // comments muted"""
        self.rect(s, x, y, w, h, fill=CODEBG, line=CODEBG, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.02)
        top = y + 0.1
        if title:
            self.text(s, x + 0.15, y + 0.07, w - 0.3, 0.25, title, 9.5, True, SAFFRON, font=FONT)
            top = y + 0.36
        tb = s.shapes.add_textbox(Inches(x + 0.12), Inches(top), Inches(w - 0.24), Inches(h - (top - y) - 0.08))
        tf = tb.text_frame; tf.word_wrap = False
        tf.margin_left = tf.margin_right = Inches(0.04); tf.margin_top = tf.margin_bottom = 0
        for i, ln in enumerate(lines):
            col = None
            if isinstance(ln, tuple): ln, col = ln
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.line_spacing = 1.0
            if ln == "": ln = " "
            toks = re.split(r'(\$[A-Za-z]+|"[^"]*"|//.*$|ISODate\([^)]*\))', ln)
            for t in toks:
                if not t: continue
                r = p.add_run(); r.text = t; r.font.size = Pt(size); r.font.name = MONO
                if col: r.font.color.rgb = rgb(col)
                elif t.startswith("$") and not t.startswith("$$"): r.font.color.rgb = rgb(SAFFRON); r.font.bold = True
                elif t.startswith('"'): r.font.color.rgb = rgb(MINT)
                elif t.startswith("//"): r.font.color.rgb = rgb("7F9CAA"); r.font.italic = True
                elif t.startswith("ISODate"): r.font.color.rgb = rgb(MINT)
                else: r.font.color.rgb = rgb("E6EEF2")
        return tb

    def table(self, s, x, y, w, rows, col_w, row_h=0.36, size=12, head_fill=TEAL, zebra=True, bold_first_col=False, align=None, head_size=None, head_h=None):
        nrows, ncols = len(rows), len(rows[0])
        gs = s.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(w), Inches(row_h * nrows))
        tbl = gs.table
        # strip the default table style banding
        tblPr = tbl._tbl.tblPr; tblPr.set("firstRow", "0"); tblPr.set("bandRow", "0")
        sid = tblPr.find(qn("a:tableStyleId"))
        if sid is not None: sid.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"   # No Style, Table Grid -> we override borders
        tot = sum(col_w)
        for j, cw in enumerate(col_w): tbl.columns[j].width = Inches(w * cw / tot)
        for i in range(nrows):
            tbl.rows[i].height = Inches(head_h if (head_h and i == 0) else row_h)
            for j in range(ncols):
                c = tbl.cell(i, j); c.margin_left = c.margin_right = Inches(0.09); c.margin_top = c.margin_bottom = Inches(0.03)
                c.vertical_anchor = MSO_ANCHOR.MIDDLE
                tf = c.text_frame; tf.word_wrap = True
                p = tf.paragraphs[0]
                a = (align[j] if align else "l")
                p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[a]
                head = i == 0
                self._runs(p, str(rows[i][j]), (head_size or size) if head else size, head or (bold_first_col and j == 0),
                           WHITE if head else TEXT, FONT)
                c.fill.solid()
                c.fill.fore_color.rgb = rgb(head_fill if head else (("F1F6F5" if (i % 2 == 0 and zebra) else WHITE)))
                self._borders(c)
        return gs

    def _borders(self, cell):
        tcPr = cell._tc.get_or_add_tcPr()
        for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
            ln = etree.SubElement(tcPr, qn(tag)); ln.set("w", "6350")
            sf = etree.SubElement(ln, qn("a:solidFill")); c = etree.SubElement(sf, qn("a:srgbClr")); c.set("val", BORDER)
        # schema order: borders must precede fill -> move fill after
        fills = [e for e in tcPr if e.tag in (qn("a:solidFill"), qn("a:noFill"))]
        for f in fills: tcPr.remove(f); tcPr.append(f)

    def bar_row(self, s, x, y, label, value, vmax, label_w=1.9, bar_w=2.6, color=TEAL, vtxt=None, size=13, h=0.24, vw=1.0):
        self.text(s, x, y - 0.06, label_w, 0.34, label, size, True, TEXT, anchor="m")
        self.rect(s, x + label_w, y, bar_w, h, fill=TRACK, line=None)
        self.rect(s, x + label_w, y, max(bar_w * value / vmax, 0.04), h, fill=color, line=None)
        self.text(s, x + label_w + bar_w + 0.1, y - 0.06, vw, 0.34, vtxt if vtxt is not None else f"{value}", size, True, TEXT, anchor="m")

    def stat(self, s, x, y, w, big, small, color=TEAL, bigsize=30, fill=WHITE, h=1.25, smallcolor=MUTED):
        self.rect(s, x, y, w, h, fill=fill, line=BORDER)
        self.text(s, x + 0.12, y + 0.1, w - 0.24, 0.62, big, bigsize, True, color, align="c", anchor="m")
        self.text(s, x + 0.12, y + 0.74, w - 0.24, h - 0.78, small, 11.5, False, smallcolor, align="c")

    def notes(self, s, txt):
        import os
        if os.environ.get("NO_NOTES"): return      # Keynote import fails on python-pptx notes; used only for visual QA
        s.notes_slide.notes_text_frame.text = txt

    # ---------------- charts ----------------
    def chart(self, s, kind, x, y, w, h, cats, series, colors=None, numfmt='General', legend=False, labels=True, font=11,
              gap=60, axis_title=None, vmax=None, vmin=None, point_colors=None, smooth=False, lw=2.5, major=None):
        cd = CategoryChartData(); cd.categories = cats
        for name, vals in series.items(): cd.add_series(name, vals)
        gf = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd)
        ch = gf.chart; ch.font.size = Pt(font); ch.font.name = FONT; ch.font.color.rgb = rgb(TEXT)
        ch.has_title = False
        ch.has_legend = legend
        if legend:
            ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(font)
        va = ch.value_axis; va.has_major_gridlines = True
        va.major_gridlines.format.line.color.rgb = rgb("E3ECEA"); va.major_gridlines.format.line.width = Pt(0.5)
        va.format.line.fill.background(); va.tick_labels.font.size = Pt(font - 1); va.tick_labels.font.color.rgb = rgb(MUTED)
        va.tick_labels.number_format = numfmt; va.tick_labels.number_format_is_linked = False
        if vmax is not None: va.maximum_scale = vmax
        if vmin is not None: va.minimum_scale = vmin
        if major is not None: va.major_unit = major
        ca = ch.category_axis; ca.format.line.color.rgb = rgb(BORDER); ca.tick_labels.font.size = Pt(font)
        ca.tick_labels.font.color.rgb = rgb(TEXT); ca.has_major_gridlines = False
        plot = ch.plots[0]
        if hasattr(plot, "gap_width"): plot.gap_width = gap
        for i, ser in enumerate(plot.series):
            col = (colors or [TEAL, SAFFRON, NAVY])[i % len(colors or [1, 2, 3])]
            if kind in (XL_CHART_TYPE.LINE_MARKERS, XL_CHART_TYPE.LINE):
                ser.format.line.color.rgb = rgb(col); ser.format.line.width = Pt(lw); ser.smooth = smooth
                ser.marker.format.fill.solid(); ser.marker.format.fill.fore_color.rgb = rgb(col); ser.marker.format.line.color.rgb = rgb(col)
                ser.marker.size = 6
            else:
                ser.format.fill.solid(); ser.format.fill.fore_color.rgb = rgb(col)
                if point_colors and i == 0:
                    for k, pc in enumerate(point_colors):
                        pt = ser.points[k]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = rgb(pc)
        if labels:
            plot.has_data_labels = True; dl = plot.data_labels
            dl.number_format = numfmt; dl.number_format_is_linked = False; dl.font.size = Pt(font); dl.font.bold = True
            dl.font.color.rgb = rgb(TEXT)
            try: dl.position = XL_LABEL_POSITION.OUTSIDE_END
            except Exception: pass
        return ch
