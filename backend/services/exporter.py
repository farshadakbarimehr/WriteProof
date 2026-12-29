from __future__ import annotations

from io import BytesIO
import sys
from pathlib import Path
import textwrap

import arabic_reshaper
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.shared import Pt
from bidi.algorithm import get_display
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


def build_docx(corrected_text: str) -> bytes:
    document = Document()
    normal = document.styles["Normal"]
    normal.font.name = "Vazirmatn"
    normal.font.size = Pt(11)
    paragraph = document.add_paragraph(corrected_text)
    paragraph.style = normal
    if contains_persian(corrected_text):
        paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        paragraph_properties = paragraph._p.get_or_add_pPr()
        paragraph_properties.append(OxmlElement("w:bidi"))
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def contains_persian(value: str) -> bool:
    return any(
        "\u0600" <= character <= "\u06ff"
        or "\u0750" <= character <= "\u077f"
        or "\u08a0" <= character <= "\u08ff"
        for character in value
    )


def build_pdf(corrected_text: str) -> bytes:
    font_path = (
        Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        / "frontend"
        / "fonts"
        / "Vazirmatn-Regular.ttf"
    )
    font_name = "Vazirmatn"
    if font_name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(font_name, str(font_path)))

    output = BytesIO()
    document = canvas.Canvas(output, pagesize=A4)
    width, height = A4
    margin = 52
    y = height - margin
    document.setFont(font_name, 11)
    for paragraph in corrected_text.splitlines() or [""]:
        rtl = contains_persian(paragraph)
        wrapped = textwrap.wrap(paragraph, width=78, replace_whitespace=False) or [""]
        for raw_line in wrapped:
            if y < margin:
                document.showPage()
                document.setFont(font_name, 11)
                y = height - margin
            line = raw_line
            if rtl:
                line = get_display(arabic_reshaper.reshape(raw_line))
                document.drawRightString(width - margin, y, line)
            else:
                document.drawString(margin, y, raw_line)
            y -= 19
        y -= 8
    document.save()
    return output.getvalue()

