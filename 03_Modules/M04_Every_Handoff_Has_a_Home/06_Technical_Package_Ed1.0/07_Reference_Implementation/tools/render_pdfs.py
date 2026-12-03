"""Render the approved Markdown and its text version from one source.

Requires ReportLab and the Montserrat and Open Sans TrueType font files.
The reference implementation and its tests are independent of this tool.
"""

from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

from build_all import ROOT, Canon

W, H = A4
L, R = 22 * mm, W - 22 * mm
WIDTH = R - L
BODY = 132 * mm
TOP, BOTTOM = H - 28 * mm, H - 272 * mm
NAVY, BLUE, SKY, ICE, INK, SLATE, MUTED, LINE, MIST = map(HexColor, (
    "#183650", "#007DBA", "#75CEF5", "#DFEEFF", "#15222E", "#56677A",
    "#8794A1", "#D3DCE5", "#F2F6FA",
))
PAGE_MARK = "<!-- page -->"
TAG = re.compile(r"^<!-- (kicker|deck|aside|links|panel|figure): (.*?) -->$")
MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")


def fonts(path: Path, open_sans: Path) -> None:
    files = {
        "Title": path / "montserrat-700.ttf",
        "Label": path / "montserrat-600.ttf",
        "Body": open_sans / "OpenSans-Regular.ttf",
        "BodyBold": open_sans / "OpenSans-Bold.ttf",
        "BodyMedium": open_sans / "OpenSans-Semibold.ttf",
        "BodyItalic": open_sans / "OpenSans-Italic.ttf",
    }
    for name, filename in files.items():
        pdfmetrics.registerFont(TTFont(name, str(filename)))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="BodyBold", italic="BodyItalic", boldItalic="BodyBold")
    pdfmetrics.registerFontFamily("BodyMedium", normal="BodyMedium", bold="BodyBold", italic="BodyItalic", boldItalic="BodyBold")
    pdfmetrics.registerFontFamily("BodyBold", normal="BodyBold", bold="BodyBold", italic="BodyItalic", boldItalic="BodyBold")


def inline(raw: str) -> str:
    value = html.escape(raw, quote=False)
    value = MD_LINK.sub(r'<link href="\2" color="#007DBA">\1</link>', value)
    value = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)
    value = re.sub(r"(?<!\*)\*([^*]+)\*", r"<i>\1</i>", value)
    value = re.sub(r"`([^`]+)`", r'<font color="#183650">\1</font>', value)
    return value


def paragraph(text: str, size: float, lead: float, font: str = "Body",
              color=INK, right: bool = False, markup: bool = True) -> Paragraph:
    style = ParagraphStyle("series", fontName=font, fontSize=size, leading=lead, textColor=color,
                           alignment=TA_RIGHT if right else 0, splitLongWords=True)
    return Paragraph(inline(text) if markup else html.escape(text), style)


def cells(line: str) -> list[str]:
    return [part.strip() for part in line.strip().strip("|").split("|")]


def table_rows(block: list[str]) -> list[list[str]]:
    return [cells(block[0]), *map(cells, block[2:])]


def flow_table(rows: list[list[str]], widths: list[float], *, size=9, lead=13,
               pad=5.5, figures: set[int] | None = None, groups=False) -> Table:
    figures = figures or set()
    contents = []
    styles = [
        ("BACKGROUND", (0, 0), (-1, 0), MIST),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, -1), (-1, -1), .9, NAVY),
        ("LINEBELOW", (0, 0), (-1, -2), .42, LINE),
    ]
    if widths[0] <= 34:
        styles.extend([("LEFTPADDING", (0, 0), (0, -1), 5),
                       ("RIGHTPADDING", (0, 0), (0, -1), 5)])
    for column in figures:
        styles.extend([("LEFTPADDING", (column, 0), (column, -1), 1),
                       ("RIGHTPADDING", (column, 0), (column, -1), 3)])
    for r, row in enumerate(rows):
        group = groups and not row[0] and row[1].startswith("**Phase")
        if group:
            styles.extend([("SPAN", (1, r), (-1, r)), ("BACKGROUND", (0, r), (-1, r), MIST)])
        contents.append([
            paragraph(value, size, lead, "BodyMedium" if r == 0 or group else "Body",
                      NAVY if r == 0 or group else INK, col in figures)
            for col, value in enumerate(row)
        ])
    t = Table(contents, colWidths=widths)
    t.setStyle(TableStyle(styles))
    return t


class Layout:
    def __init__(self, target: Path, title: str, subject: str, edition: str, footer: str):
        self.pdf = Canvas(str(target), pagesize=A4, pageCompression=1, invariant=1, lang="en-US")
        self.pdf.setTitle(title)
        self.pdf.setAuthor("Gandolfi Insight")
        self.pdf.setSubject(subject + " | " + edition)
        self.pdf.setKeywords("Kinward Freight; Gandolfi Insight; " + edition)
        self.title = title
        self.edition = edition
        self.footer = footer
        self.n = 0
        self.y = TOP

    def string(self, text: str, x: float, y: float, *, font="Body", size=9, color=INK, right=False):
        self.pdf.setFont(font, size)
        self.pdf.setFillColor(color)
        draw = self.pdf.drawRightString if right else self.pdf.drawString
        draw(x, y, text)

    def label(self, text: str, x: float, y: float, *, color=BLUE, size=8, char_space=0.8):
        self.pdf.saveState()
        obj = self.pdf.beginText(x, y)
        obj.setFont("Label", size)
        obj.setCharSpace(char_space)
        obj.setFillColor(color)
        obj.textLine(text.upper())
        self.pdf.drawText(obj)
        self.pdf.restoreState()

    def rect(self, x, top, width, height, *, fill=None, stroke=None, dash=False):
        self.pdf.saveState()
        self.pdf.setLineWidth(.75)
        if fill:
            self.pdf.setFillColor(fill)
        if stroke:
            self.pdf.setStrokeColor(stroke)
        if dash:
            self.pdf.setDash(2, 2)
        self.pdf.rect(x, top - height, width, height, fill=bool(fill), stroke=bool(stroke))
        self.pdf.restoreState()

    def line(self, x1, y1, x2, y2, color=LINE, width=.75):
        self.pdf.setStrokeColor(color)
        self.pdf.setLineWidth(width)
        self.pdf.line(x1, y1, x2, y2)

    def arrow(self, x1, y1, x2, y2):
        from math import atan2, cos, sin
        self.line(x1, y1, x2, y2, MUTED, 1)
        angle = atan2(y2 - y1, x2 - x1)
        p = self.pdf.beginPath()
        p.moveTo(x2, y2)
        p.lineTo(x2 - 5 * cos(angle - .48), y2 - 5 * sin(angle - .48))
        p.lineTo(x2 - 5 * cos(angle + .48), y2 - 5 * sin(angle + .48))
        p.close()
        self.pdf.setFillColor(MUTED)
        self.pdf.drawPath(p, stroke=0, fill=1)

    def page(self):
        self.n += 1
        self.y = TOP
        self.aside_bottom = TOP
        self.label("Gandolfi Insight", L, H - 13 * mm, color=NAVY, size=7.5)
        self.string(self.footer.upper(), R, H - 13 * mm, font="Label", size=7.5, color=SLATE, right=True)
        self.string(f"Gandolfi Insight  |  {self.edition}", L, H - 286 * mm, size=7.5, color=SLATE)
        self.string(str(self.n), R, H - 286 * mm, size=7.5, color=NAVY, right=True)
        self.pdf.bookmarkPage(f"page-{self.n}")

    def end(self):
        if self.y < BOTTOM:
            raise ValueError(f"{self.title} page {self.n} overflows by {BOTTOM - self.y:.1f} pt")
        self.pdf.showPage()

    def place(self, value, x, top, width):
        _, height = value.wrapOn(self.pdf, width, H)
        value.drawOn(self.pdf, x, top - height)
        return top - height

    def text(self, text, *, x=L, width=BODY, size=10.5, lead=15.5, font="Body", color=INK, after=6):
        self.y = self.place(paragraph(text, size, lead, font, color), x, self.y, width) - after

    def table(self, t, *, after=15):
        self.clear_aside()
        self.y = self.place(t, L, self.y, WIDTH) - after

    def clear_aside(self):
        self.y = min(self.y, self.aside_bottom)

    def panel(self, label, text):
        self.clear_aside()
        p = paragraph(text, 10.5, 15.5)
        _, ph = p.wrap(WIDTH - 38, H)
        total = ph + 44
        self.rect(L, self.y, WIDTH, total, fill=ICE)
        self.rect(L, self.y, 3, total, fill=BLUE)
        self.label(label, L + 19, self.y - 17, color=NAVY)
        self.place(p, L + 19, self.y - 25, WIDTH - 38)
        self.y -= total + 15

    def title_block(self, title, tags, *, cover=False, first_part=False):
        if "kicker" in tags:
            self.label(tags["kicker"], L, self.y)
            self.y -= 13
            self.line(L, self.y, L + 24 * mm, self.y, SKY, 1.8)
            self.y -= 14
        if cover:
            self.text("Every Handoff", width=WIDTH, size=40, lead=46, font="Title", color=NAVY, after=0)
            self.text("Has a Home", width=WIDTH, size=40, lead=46, font="Title", color=BLUE, after=12)
        elif first_part:
            self.text(title, width=WIDTH, size=32, lead=37, font="Title", color=NAVY, after=12)
        else:
            self.text(title, width=WIDTH, size=24, lead=30, font="Title", color=NAVY, after=12)
        if "deck" in tags:
            self.text(tags["deck"], width=BODY, size=15, lead=20, font="BodyMedium", color=NAVY, after=15)
        self.pdf.addOutlineEntry(title, f"page-{self.n}", level=0)
        if "aside" in tags:
            self.aside_bottom = self.aside(tags["aside"]) - 10
        if "links" in tags:
            top = self.y
            for page_link in tags["links"].split("; "):
                name, target = page_link.split("|", 1)
                text = f"{name} · p. {target}"
                self.string(text, L, top - 7, size=8.5, color=BLUE, font="BodyMedium")
                length = pdfmetrics.stringWidth(text, "BodyMedium", 8.5)
                self.pdf.linkRect("", f"page-{target}", (L, top - 10, L + length, top), relative=0, thickness=0)
                top -= 13
            self.y = top - 8

    def aside(self, raw: str):
        label, value, note = map(str.strip, raw.split("|", 2))
        x, width, y = L + 140 * mm, 26 * mm, self.y
        self.label(label, x, y - 6, color=NAVY, size=7, char_space=.5)
        self.line(x, y - 12, x + width, y - 12, SKY, .7)
        y = self.place(paragraph(value, 10, 13, "BodyBold", NAVY), x, y - 18, width)
        y = self.place(paragraph(note, 8, 11.5, "Body", SLATE), x, y - 5, width)
        return y

    def boxed_text(self, label: str, value: str, x, top, width, h, *, fill=MIST, active=True, size=9):
        border = NAVY if active else SLATE
        self.rect(x, top, width, h, fill=fill, stroke=border, dash=not active)
        y = self.place(paragraph(label, 9, 11.5, "BodyBold", NAVY), x + 8, top - 7, width - 16)
        y = self.place(paragraph(value, size, size + 3.2, "Body", INK if active else SLATE),
                       x + 8, y - 4, width - 16)
        if y < top - h + 3:
            raise ValueError(f"Figure box overflow on page {self.n}: {label}")

    def route(self, rows, reference: str, compact=False):
        saved = rows[1]
        stations = rows[2:]
        self.y -= 3
        self.label(f"Your purchase order {reference}", L, self.y, color=NAVY, size=7.4)
        self.y -= 12
        dy = 148 if compact else 162
        cw = (WIDTH - 4 * 8) / len(stations)
        y = self.y
        self.rect(L, y, WIDTH, 45, fill=ICE)
        self.label("SAVED", L + 9, y - 13, color=BLUE)
        self.place(paragraph(saved[4], 9, 12, "BodyBold", NAVY), L + 9, y - 19, 179)
        self.place(paragraph(saved[5], 9, 12), L + 203, y - 19, WIDTH - 214)
        y -= 64
        for i, (_, place, role, status, when, evidence) in enumerate(stations):
            x = L + i * (cw + 8)
            self.rect(x, y, cw, dy, fill=white if i == 0 else MIST, stroke=BLUE if i == 0 else LINE)
            self.place(paragraph(place, 10, 12, "BodyBold", NAVY if i == 0 else SLATE), x + 6, y - 7, cw - 12)
            self.place(paragraph(role, 8, 10, "Body", SLATE), x + 6, y - 36, cw - 12)
        line_y = y - 68
        self.line(L, line_y, R, line_y, NAVY, 1.6)
        for i, (_, place, role, status, when, evidence) in enumerate(stations):
            x = L + i * (cw + 8)
            self.pdf.setFillColor(white)
            self.pdf.setStrokeColor(NAVY)
            self.pdf.circle(x + cw / 2, line_y, 3.3, stroke=1, fill=1)
            if i == 0:
                self.label(status.upper(), x + 6, y - 84, size=7, char_space=.35)
                self.place(paragraph(when, 7.6, 10.2), x + 6, y - 89, cw - 12)
                identity = evidence.split(" from ", 1)[0]
                self.place(paragraph(identity, 7.4, 10.0, "BodyMedium"), x + 6, y - 123, cw - 12)
            else:
                self.place(paragraph("Route context", 8.5, 11, "BodyMedium", SLATE), x + 6, y - 82, cw - 12)
                self.place(paragraph("Later proof", 8, 10.5, "Body", SLATE), x + 6, y - 110, cw - 12)
        self.y = y - dy - 8

    def shipping_card(self, lines, callouts):
        x, top, width = L, self.y - 3, 252
        merged = [line for line in lines if line.strip()]
        p = []
        for line in merged:
            if line in ("MODEL EXAMPLE", "SAVED", "PICKED UP"):
                p.append((line, 8.2, 11, "BodyBold", white if line == "MODEL EXAMPLE" else BLUE, 5))
            elif "Shipping contact" in line or line.startswith("Your purchase order"):
                p.append((line, 10.2, 13, "BodyBold", NAVY, 4))
            else:
                p.append((line, 8.5, 11.6, "Body", INK, 5))
        box = [paragraph(line, size, lead, font, color) for line, size, lead, font, color, _ in p]
        heights = [v.wrap(width - 28, H)[1] + p[i][-1] for i, v in enumerate(box)]
        h = 23 + sum(heights) + 11
        self.rect(x, top, width, h, fill=white, stroke=LINE)
        self.rect(x, top, width, 26, fill=NAVY)
        y = top - 8
        for i, element in enumerate(box):
            if i == 1:
                y -= 11
            if merged[i] in ("SAVED", "PICKED UP") or merged[i].startswith("As of "):
                self.line(x + 14, y - 1, x + width - 14, y - 1, LINE, .6)
                y -= 7
            y = self.place(element, x + 14, y, width - 28) - p[i][-1]
        h = max(h, top - y + 7)
        self.rect(x, top, width, h, stroke=LINE)
        if y < top - h:
            raise ValueError("Card rendering failed")
        cy = top - 12
        for count, line in enumerate(callouts, 1):
            dot = x + width + 15
            self.pdf.setFillColor(BLUE)
            self.pdf.circle(dot + 5, cy - 6, 6.2, stroke=0, fill=1)
            self.string(str(count), dot + 2.8, cy - 8.7, size=7, font="BodyBold", color=white)
            cy = self.place(paragraph(re.sub(r"^\d+\. ", "", line), 9, 13), dot + 16, cy, R - dot - 16) - 15
        self.y = min(top - h, cy) - 10

    def agreement(self, rows):
        cw = (WIDTH - 18) / 2
        bottom = self.y
        for i, head in enumerate(rows[0]):
            x, y = L + i * (cw + 18), self.y
            self.rect(x, y, cw, 26, fill=ICE)
            self.label(head, x + 9, y - 17, color=NAVY, size=8)
            y -= 36
            for row in rows[1:]:
                self.rect(x + 9, y - 3, 4, 4, fill=BLUE)
                y = self.place(paragraph(row[i], 9.4, 13, "Body", INK), x + 20, y, cw - 29) - 11
            bottom = min(bottom, y)
        self.y = bottom - 5

    def boundary(self, rows):
        v = {r[0]: r[1:] for r in rows[1:]}
        cw, gap = (WIDTH - 35) / 2, 35
        x2, y = L + cw + gap, self.y
        for i, (x, head) in enumerate(((L, "Customer channels"), (x2, "Partner paths"))):
            self.boxed_text(head + " · OPEN", v["Attachments · OPEN"][i], x, y, cw, 55, active=False)
            self.arrow(x + cw/2, y - 55, x + cw/2, y - 69)
            self.boxed_text("Transport receipt" if i == 0 else "Observation", v["Transport identity"][i],
                            x, y - 70, cw, 56)
            self.arrow(x + cw/2, y - 126, x + cw/2, y - 139)
            self.boxed_text("Authorized readback" if i == 0 else "Booking binds evidence", v["Binding"][i],
                            x, y - 140, cw, 53)
            self.arrow(x + cw/2, y - 193, L + WIDTH/2, y - 216)
        middle_w = 254
        self.boxed_text("One evidence rule", "Verified, held or rejected", L + (WIDTH - middle_w)/2,
                        y - 216, middle_w, 43, fill=ICE)
        for i, x in enumerate((L, x2)):
            self.arrow(L + WIDTH/2, y - 259, x + cw/2, y - 276)
            self.boxed_text("Store the fact" if i == 0 else "Route the exception", v["Transaction"][i],
                            x, y - 277, cw, 43)
            self.arrow(x + cw/2, y - 320, x + cw/2, y - 335)
            self.boxed_text("Authorized views" if i == 0 else "Work queue", v["Views and work"][i],
                            x, y - 336, cw, 48)
        self.y = y - 393

    def parity(self, rows, canon: Canon):
        y = self.y
        cw = (WIDTH - 20) / 3
        for i, (path, field, raw) in enumerate(rows[1:]):
            x = L + i * (cw + 10)
            self.boxed_text(path, f"`{field}`<br/>{raw}".replace("<br/>", " · "), x, y, cw, 69, size=8.5)
            self.arrow(x + cw/2, y - 69, L + WIDTH/2, y - 95)
        event = canon.timeline_event("T09")
        ww = 244
        xx = L + (WIDTH - ww)/2
        self.boxed_text("One verified evidence record", f"{event['evidence_id']} · {event['at']}",
                        xx, y - 95, ww, 50, fill=ICE)
        self.arrow(L + WIDTH/2, y - 145, L + WIDTH/2, y - 160)
        self.boxed_text("One pending notice", "After Saved. One stable retry token.", xx, y - 161, ww, 41)
        self.y = y - 212

    def ladder(self, rows, canon: Canon):
        y = self.y
        for i, (stage, measure) in enumerate(rows[1:]):
            h = 84 if i == 1 else 54
            self.boxed_text(stage, measure, L, y, WIDTH, h, fill=ICE if i == 1 else MIST, active=i != 1)
            if i == 1:
                x = L + 11
                for j, case in enumerate(canon["cases"]["cases"]):
                    self.rect(x + j * 12, y - 55, 8.4, 8.4,
                              fill=BLUE if case["type"] == "success" else white, stroke=SLATE)
                self.label("OPEN", x + len(canon["cases"]["cases"]) * 12 + 8,
                           y - 62, size=7, char_space=.5, color=SLATE)
            y -= h
            if i < len(rows) - 2:
                self.arrow(L + 20, y, L + 20, y - 13)
                y -= 14
        self.y = y - 9


def take_block(lines, at, predicate):
    end = at
    while end < len(lines) and predicate(lines[end]):
        end += 1
    return lines[at:end], end


def widths_for(rows: list[list[str]], page: int) -> list[float]:
    count = len(rows[0])
    if count == 2:
        return [WIDTH * .31, WIDTH * .69]
    if count == 3:
        return [WIDTH * .32, WIDTH * .47, WIDTH * .21] if page == 8 else [WIDTH * .32, WIDTH * .41, WIDTH * .27]
    return [WIDTH / count] * count


def render_publication(layout: Layout, source: str, canon: Canon, *, companion=False) -> None:
    for number, page in enumerate(source.strip().split(PAGE_MARK), 1):
        lines = page.strip().splitlines()
        assert lines[0].startswith("# "), lines[0]
        title = lines[0][2:]
        tags: dict[str, str] = {}
        body_at = 1
        while body_at < len(lines):
            line = lines[body_at]
            if line.strip():
                match = TAG.match(line)
                if match is None or match[1] in ("figure", "panel"):
                    break
                tags[match[1]] = match[2]
            body_at += 1
        layout.page()
        layout.title_block(title, tags, cover=number == 1 and not companion, first_part=number == 1 and companion)
        lead = True
        at = body_at
        while at < len(lines):
            s = lines[at]
            at += 1
            if not s.strip():
                continue
            if s.startswith("<!-- panel: "):
                panel_lines, at = take_block(lines, at, lambda t: t != "<!-- /panel -->")
                layout.panel(TAG.match(s)[2], " ".join(panel_lines))
                at += 1
            elif s.startswith("<!-- figure: "):
                fig = TAG.match(s)[2]
                layout.clear_aside()
                if fig == "card":
                    assert lines[at].startswith("```")
                    block, end = take_block(lines, at + 1, lambda t: t != "```")
                    while not lines[end + 1].strip():
                        end += 1
                    notes, at = take_block(lines, end + 1, lambda t: bool(re.match(r"\d+\. ", t)))
                    layout.shipping_card(block, notes)
                    continue
                block, at = take_block(lines, at, lambda t: t.startswith("|"))
                rows = table_rows(block)
                if fig in ("route", "compact-route"):
                    layout.route(rows, canon["case"]["order"]["customer_order_id"], compact=fig.startswith("compact"))
                elif fig in ("parity", "ladder"):
                    getattr(layout, fig)(rows, canon)
                else:
                    getattr(layout, fig)(rows)
            elif s.startswith("### "):
                layout.y -= 9
                layout.text(s[4:], width=WIDTH, size=14.5, lead=19, font="Label", color=NAVY, after=5)
            elif s.startswith("|"):
                extra, at = take_block(lines, at, lambda t: t.startswith("|"))
                rows = table_rows([s, *extra])
                layout.table(flow_table(rows, widths_for(rows, number)))
            elif s.startswith("```"):
                layout.clear_aside()
                code, at = take_block(lines, at, lambda t: t != "```")
                layout.rect(L, layout.y, WIDTH, 30, fill=MIST)
                layout.place(paragraph(" ".join(code), 9, 13, "BodyMedium", NAVY), L + 10, layout.y - 8, WIDTH - 20)
                layout.y -= 40
                at += 1
            elif s.startswith("> "):
                layout.y -= 6
                layout.text(s[2:], width=WIDTH, size=16, lead=22, font="Title", color=NAVY, after=15)
            elif s.startswith("- ") or re.match(r"\d+\. ", s):
                list_width = BODY if layout.y > layout.aside_bottom and "aside" in tags else WIDTH
                layout.text(s if not s.startswith("- ") else "• " + s[2:], width=list_width,
                            size=10, lead=14, after=7)
            elif s.startswith(("*Figure ", "*MODEL EXAMPLE.", "*Gandolfi Insight")):
                layout.text(s, width=WIDTH, size=8, lead=11.5, font="Body", color=SLATE, after=12)
            else:
                use_width = BODY if "aside" in tags or lead else WIDTH
                layout.text(s, width=use_width, size=12.5 if lead else 10.5, lead=18 if lead else 15.5,
                            font="BodyMedium" if lead else "Body",
                            after=12 if lead else 8)
                lead = False
        layout.end()
    layout.pdf.save()


def publication_text(source: str, title: str, edition: str) -> str:
    blocks = [f"# {title}\n\n*{edition} | Gandolfi Insight*\n"]
    for number, page in enumerate(source.strip().split(PAGE_MARK), 1):
        lines = [f"*Page {number}*"]
        for line in page.strip().splitlines():
            if line == "<!-- /panel -->" or line.startswith(("<!-- figure:", "<!-- links:")):
                continue
            if match := TAG.match(line):
                kind, text = match.groups()
                if kind == "aside":
                    text = " · ".join(part.strip() for part in text.split("|"))
                lines.extend(["", f"**{text}**" if kind == "panel" else f"*{text}*", ""])
            else:
                lines.append(line if not line.startswith("# ") else "## " + line[2:])
        blocks.append("\n".join(lines).rstrip())
    return "\n\n---\n\n".join(blocks) + "\n"


def invoice_table(layout: Layout, block: list[str], *, annex=False):
    rows = table_rows(block)
    count = len(rows[0])
    if annex:
        spans = [34, WIDTH - 182, 28, 31, 31, 58]
        result = flow_table(rows, spans, size=8.0, lead=10.1, pad=2.2, figures={2, 3, 4, 5}, groups=True)
    else:
        spans = {
            2: [WIDTH / 2] * 2,
            4: [WIDTH * .25] * 4,
            5: [30, WIDTH - 188, 27, 57, 74],
        }[count]
        if count == 4 and not rows[0][0]:
            spans = [70, 137, 71, WIDTH - 278]
        result = flow_table(rows, spans, size=8.6, lead=11.2, pad=3.25,
                            figures={2, 3, 4} if count == 5 else None)
    layout.table(result, after=5 if annex else 7)


def invoice_sections(layout: Layout, lines: list[str]):
    at = 0
    while at < len(lines):
        t = lines[at].strip()
        at += 1
        if not t:
            continue
        if t.startswith("## "):
            layout.y -= 4
            layout.text(t[3:], width=WIDTH, font="Label", color=BLUE, size=11, lead=14, after=4)
        elif t.startswith("|"):
            extra, at = take_block(lines, at, lambda s: s.startswith("|"))
            invoice_table(layout, [t, *extra])
        elif t.startswith("> "):
            extra, at = take_block(lines, at, lambda s: s.startswith("> "))
            y = layout.y
            layout.text(t[2:], x=L + 9, width=WIDTH - 14, size=9.4, lead=13, after=4)
            layout.text(" ".join(s[2:] for s in extra), x=L + 9, width=WIDTH - 14, size=9.4, lead=13, after=6)
            layout.rect(L, y, 2.2, y - layout.y - 4, fill=BLUE)
        elif t.startswith("Accepted for "):
            caption = t.split("☐", 1)[0].strip()
            layout.text(caption, width=WIDTH, size=9, lead=12, font="BodyBold", after=1)
            next_x = L + 1
            for label in t.split("☐")[1:]:
                word = label.strip()
                layout.rect(next_x, layout.y - 5, 8, 8, stroke=NAVY)
                layout.string(word, next_x + 14, layout.y - 12, size=8.6)
                next_x += 22 + pdfmetrics.stringWidth(word, "Body", 8.6)
            layout.y -= 19
        else:
            layout.text(t, width=WIDTH, size=9.4, lead=13.3, after=6)


def render_invoice(layout: Layout, source: str) -> None:
    head, annex = source.split("\n# Estimated Effort", 1)
    head_lines = head.splitlines()
    split_terms = next(i for i, line in enumerate(head_lines) if line.startswith("The hours are estimated"))
    title = head_lines[0][2:]
    layout.page()
    layout.y += 7
    layout.text(title, width=WIDTH, size=23, lead=27, font="Title", color=NAVY, after=14)
    invoice_sections(layout, [line for line in head_lines[1:split_terms] if line != f"*{layout.edition}*"])
    layout.end()

    layout.page()
    layout.text(title, width=WIDTH, size=19, lead=23, font="Title", color=NAVY, after=9)
    layout.label("Terms and acceptance", L, layout.y)
    layout.y -= 16
    invoice_sections(layout, [line for line in head_lines[split_terms:] if line != "---"])
    layout.end()
    intro, table_a, table_b = re.split(r"(?m)^## 03 Part [AB]", "Estimated Effort" + annex)
    intro_title, intro_text = intro.strip().split("\n\n", 1)

    layout.page()
    layout.text(intro_title, width=WIDTH, size=19, lead=23, font="Title", color=NAVY, after=9)
    layout.text(intro_text.strip(), width=WIDTH, size=8.4, lead=10.6, after=11)
    a_title, a_body = table_a.strip().split("\n\n", 1)
    b_title, b_body = table_b.strip().split("\n\n", 1)
    a_lines = a_body.strip().splitlines()
    split = next(i for i, row in enumerate(a_lines) if "**Phase D" in row)
    layout.text("Part A" + a_title, width=WIDTH, size=11, lead=14, color=BLUE, font="Label", after=7)
    invoice_table(layout, a_lines[:split], annex=True)
    layout.end()

    layout.page()
    layout.text(intro_title, width=WIDTH, size=19, lead=23, font="Title", color=NAVY, after=10)
    layout.text("Part A · Continued", width=WIDTH, size=11, lead=14, color=BLUE, font="Label", after=6)
    invoice_table(layout, [*a_lines[:2], *a_lines[split:]], annex=True)
    layout.y -= 4
    b_lines = b_body.strip().splitlines()
    layout.text("Part B" + b_title, width=WIDTH, size=11, lead=14, color=BLUE, font="Label", after=6)
    invoice_table(layout, [line for line in b_lines if line.startswith("|")], annex=True)
    for line in b_lines:
        if line.startswith("Gandolfi Insight"):
            layout.text(line, width=WIDTH, size=8.6, lead=11.5, color=SLATE, after=4)
    layout.end()
    layout.pdf.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fonts", type=Path, required=True)
    parser.add_argument("--open-sans", type=Path, required=True)
    parser.add_argument("--invoice", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    fonts(options.fonts, options.open_sans)
    canon = Canon()
    meta = canon["package"]
    edition = meta["edition"]
    stamp = f"{edition.replace(' ', '_')}_{meta['release_month']}"
    output = options.output
    brief = (ROOT / "copy/leadership_decision_pages.md").read_text(encoding="utf-8")
    part_a = (ROOT / "copy/part_a_customer_prospectus.md").read_text(encoding="utf-8")
    part_b = (ROOT / "copy/part_b_it_and_developers.md").read_text(encoding="utf-8")
    prospectus = part_a.rstrip() + "\n\n" + PAGE_MARK + "\n" + part_b
    prefix = "Gandolfi_Insight_Every_Handoff_Has_a_Home"
    for kind, title, source, pcount, companion in [
        ("Leadership_Brief", "Every Handoff Has a Home", brief, meta["brief_pages"], False),
        ("Prospectus", "Shipment Data Exchange with Kinward Freight", prospectus, meta["prospectus_pages"], True),
    ]:
        assert source.count(PAGE_MARK) + 1 == pcount
        stem = output / f"{prefix}_{kind}_{stamp}"
        layout = Layout(stem.with_suffix(stem.suffix + ".pdf"), title,
                        "The authorized order view and one verified pickup", edition,
                        "Customer and IT prospectus" if companion else "Every Handoff Has a Home")
        render_publication(layout, source, canon, companion=companion)
        Path(str(stem) + "_Text.md").write_text(publication_text(source, title, edition), encoding="utf-8")
        print(f"{kind}: {layout.n} pages")
    invoice_base = options.invoice.name.removesuffix("_Text.md")
    layout = Layout(output / (invoice_base + ".pdf"), f"Pro Forma Invoice {meta['pro_forma']}",
                    "Package and conditional Stage 1 offer", edition, "Pro Forma Invoice")
    render_invoice(layout, options.invoice.read_text(encoding="utf-8"))
    print(f"Pro forma: {layout.n} pages")


if __name__ == "__main__":
    main()
