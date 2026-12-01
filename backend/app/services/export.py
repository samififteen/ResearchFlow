"""Report export helpers (Markdown, JSON, PDF)."""

from __future__ import annotations

import io
import json
import re
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

INLINE_PATTERNS = [
    (re.compile(r"\*\*(.+?)\*\*"), r"<b>\1</b>"),
    (re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)"), r"<i>\1</i>"),
    (re.compile(r"`(.+?)`"), r"<font face='Courier'>\1</font>"),
    (re.compile(r"\[(.+?)\]\((https?://[^)]+)\)"), r'<link href="\2" color="#6ea8fe">\1</link>'),
]


def _inline(text: str) -> str:
    escaped = escape(text)
    for pattern, replacement in INLINE_PATTERNS:
        escaped = pattern.sub(replacement, escaped)
    return escaped


def markdown_to_pdf(markdown: str, title: str) -> bytes:
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=title[:120],
        author="ResearchFlow AI",
    )
    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=14,
        spaceAfter=6,
        textColor="#1a1a1a",
    )
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=19, leading=24, spaceAfter=10)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=13.5, leading=18, spaceBefore=12, spaceAfter=6)
    h3 = ParagraphStyle("H3", parent=styles["Heading3"], fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=4)
    bullet = ParagraphStyle("Bullet", parent=body, leftIndent=12, bulletIndent=4, spaceAfter=3)
    quote = ParagraphStyle("Quote", parent=body, leftIndent=10, textColor="#444444", fontName="Helvetica-Oblique")

    story: list[Any] = []
    for raw_line in markdown.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            story.append(Spacer(1, 3))
            continue
        if line.startswith("### "):
            story.append(Paragraph(_inline(line[4:]), h3))
        elif line.startswith("## "):
            story.append(Paragraph(_inline(line[3:]), h2))
        elif line.startswith("# "):
            story.append(Paragraph(_inline(line[2:]), h1))
        elif line.lstrip().startswith(("- ", "* ")):
            indent = len(line) - len(line.lstrip())
            style = bullet if indent < 2 else ParagraphStyle("Bullet2", parent=bullet, leftIndent=26)
            story.append(Paragraph(_inline(line.lstrip()[2:]), style, bulletText="•"))
        elif line.startswith("> "):
            story.append(Paragraph(_inline(line[2:]), quote))
        elif line.startswith("|"):
            # simple table rendering: keep as monospace-ish text row
            if set(line.replace("|", "").strip()) <= {"-", " ", ":"}:
                continue
            story.append(Paragraph(_inline(line.strip("|").replace("|", " · ")), body))
        elif re.match(r"^\d+\.\s", line):
            story.append(Paragraph(_inline(line), bullet))
        else:
            story.append(Paragraph(_inline(line), body))

    if not story:
        story.append(Paragraph("This report is empty.", body))

    document.build(story)
    return buffer.getvalue()


def report_to_json(report: dict[str, Any], session: dict[str, Any], sources: list[dict], claims: list[dict]) -> str:
    payload = {
        "generator": "ResearchFlow AI",
        "report": report,
        "session": session,
        "sources": sources,
        "claims": claims,
        "exported_at": session.get("exported_at"),
    }
    return json.dumps(payload, indent=2, default=str)
