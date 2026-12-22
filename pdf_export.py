"""Renders a Markdown plan to a PDF (headings, lists, tables, bold text)."""
import os
import re

from fpdf import FPDF
from fpdf.fonts import FontFace

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
INK, ACCENT, SHADE = (58, 46, 37), (194, 65, 12), (241, 227, 200)
HEADING_SIZES = {1: 18, 2: 14, 3: 12}
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}")


def _inline(text: str, supported) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"(?<!\*)\*(?!\*)([^*]+)(?<!\*)\*(?!\*)", r"\1", text)
    text = text.replace("__", "").replace("~~", "").replace("--", "–").replace("`", "")
    text = "".join(ch for ch in text if ord(ch) in supported)
    return re.sub(r" {2,}", " ", text).strip()


def _cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def plan_to_pdf(markdown: str) -> bytes:
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 18)
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_font("DejaVu", "", os.path.join(FONT_DIR, "DejaVuSans.ttf"))
    pdf.add_font("DejaVu", "B", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf"))
    supported = pdf.fonts["dejavu"].cmap
    pdf.add_page()

    def write(text: str, size: float, color=INK, bold=False, indent=0.0, gap=1.5):
        text = _inline(text, supported)
        if not text:
            return
        pdf.set_font("DejaVu", "B" if bold else "", size)
        pdf.set_text_color(*color)
        pdf.set_x(pdf.l_margin + indent)
        pdf.multi_cell(0, size * 0.52, text.replace("**", "") if bold else text,
                       markdown=not bold, align="L", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(gap)

    lines = markdown.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        heading = re.match(r"^(#{1,6})\s+(.*)", line)
        bullet = re.match(r"^(\s*)(?:[*+-]|\d+\.)\s+(.*)", line)
        if line.lstrip().startswith("|") and i + 1 < len(lines) and TABLE_RULE.match(lines[i + 1]):
            rows = [_cells(line)]
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(_cells(lines[i]))
                i += 1
            width = len(rows[0])
            pdf.set_font("DejaVu", "", 9)
            pdf.set_text_color(*INK)
            with pdf.table(markdown=True, text_align="LEFT", line_height=6, padding=1,
                           headings_style=FontFace(emphasis="BOLD", color=INK, fill_color=SHADE)) as table:
                for row in rows:
                    table.row([_inline(cell, supported) for cell in (row + [""] * width)[:width]])
            pdf.ln(3)
            continue
        if heading:
            level = min(len(heading[1]), 3)
            pdf.ln(2)
            write(heading[2], HEADING_SIZES[level], ACCENT if level > 1 else INK, bold=True, gap=2)
        elif re.match(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$", line):
            pdf.ln(1)
        elif bullet:
            write("• " + bullet[2], 10, indent=3 + min(len(bullet[1]), 6))
        else:
            write(re.sub(r"^\s*>\s?", "", line), 10)
        i += 1
    return bytes(pdf.output())
