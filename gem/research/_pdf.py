"""Render local A4 reports without a browser, network access or HTML inputs."""

from __future__ import annotations

from functools import lru_cache
from io import BytesIO
import os
from pathlib import Path
import re
from threading import RLock
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont, TTFError
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

# Shared ReportLab TrueType objects cannot serve two simultaneous documents.
_LOCK = RLock()
_CJK = re.compile(r"[\u3000-\u9fff\uff00-\uffef]")


@lru_cache(maxsize=1)
def _typeface():
    candidates = [
        os.environ.get("GEM_PDF_FONT", ""),
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simsun.ttc",
    ]
    for path in candidates:
        if not path or not Path(path).is_file():
            continue
        try:
            font = TTFont("GemBody", path)
            if all(ord(c) in font.face.charWidths for c in "研究ABC"):
                pdfmetrics.registerFont(font)
                return "GemBody"
        except (OSError, ValueError, TTFError):
            continue
    # Reader-supplied CID font if no embeddable CJK font was installed.
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light"


def pdf(text):
    with _LOCK:
        return _render(text)


def _render(text):
    buf = BytesIO()
    title = next((line[2:] for line in text.splitlines() if line.startswith("# ")), "Gem Research")
    width, height = A4
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        title=title,
        author="Gem Research",
        topMargin=70,
        bottomMargin=64,
        leftMargin=59,
        rightMargin=59,
    )
    font = _typeface()

    def chrome(canvas, _doc):
        canvas.saveState()
        canvas.setFillColor(HexColor("#0C635E"))
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(65, height - 43, "GEM    /    RESEARCH")
        canvas.setFont("Helvetica", 8.5)
        canvas.drawRightString(width - 65, height - 43, "LITERATURE REVIEW")
        canvas.setStrokeColor(HexColor("#B2C9C6"))
        canvas.setLineWidth(0.6)
        canvas.line(65, height - 53, width - 65, height - 53)
        canvas.line(65, 47, width - 65, 47)
        canvas.setFillColor(HexColor("#436261"))
        canvas.drawString(65, 31, "OPENALEX     /     RESEARCH SNAPSHOT")
        canvas.drawRightString(width - 65, 31, str(canvas.getPageNumber()))
        canvas.restoreState()

    styles = {
        "title": dict(
            fontSize=20, leading=29, textColor=HexColor("#123D3B"), spaceAfter=12, keepWithNext=True
        ),
        "section": dict(
            fontSize=14,
            leading=21,
            textColor=HexColor("#00675F"),
            spaceBefore=12,
            spaceAfter=7,
            keepWithNext=True,
        ),
        "heading": dict(
            fontSize=12,
            leading=18,
            textColor=HexColor("#155752"),
            spaceBefore=8,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "body": dict(fontSize=10.5, leading=17.5, spaceAfter=7, textColor=HexColor("#243536")),
        "list": dict(
            fontSize=10,
            leading=16.5,
            spaceAfter=5,
            leftIndent=12,
            firstLineIndent=-12,
            textColor=HexColor("#243536"),
        ),
        "reference": dict(
            fontSize=9.5,
            leading=15,
            spaceAfter=7,
            leftIndent=18,
            firstLineIndent=-18,
            textColor=HexColor("#293A3B"),
        ),
    }
    story = []
    refs = False
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        match = re.match(r"^(#{1,3}) (.+)$", line)
        if match:
            line = match[2]
            style_name = {1: "title", 2: "section", 3: "heading"}[len(match[1])]
            refs = line in ("参考文献", "References")
        elif line.startswith("- "):
            style_name = "list"
            line = "•  " + line[2:]
        else:
            style_name = "reference" if refs else "body"
        cjk = bool(_CJK.search(line))
        latin = "Helvetica-Bold" if match else "Helvetica"
        face = font if cjk or any(ord(c) > 255 for c in line) and font != "STSong-Light" else latin
        style = ParagraphStyle(
            style_name,
            fontName=face,
            wordWrap="CJK" if cjk else None,
            splitLongWords=True,
            allowOrphans=0,
            allowWidows=0,
            **styles[style_name],
        )
        # Only escaped plain text reaches the ReportLab mini-XML parser.
        story.append(Paragraph(escape(line.replace("**", "")), style))
    if not story:
        story.append(Spacer(1, 1))
    doc.build(story, onFirstPage=chrome, onLaterPages=chrome)
    return buf.getvalue()
