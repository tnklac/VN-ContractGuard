"""Read .docx text in document order, with tables and Word's automatic numbering."""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

_ROMAN = ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"))


def _format_number(value: int, num_format: str) -> str:
    if num_format in ("lowerRoman", "upperRoman"):
        text = ""
        for amount, symbol in _ROMAN:
            while value >= amount:
                text += symbol
                value -= amount
    elif num_format in ("lowerLetter", "upperLetter"):
        text = chr(ord("a") + (value - 1) % 26)
    else:
        return str(value)
    return text.upper() if num_format.startswith("upper") else text


class _AutoNumbering:
    """Rebuild labels such as "Điều 1." or "2.3" that Word draws but does not store as text."""

    def __init__(self, document) -> None:
        self._levels: dict[str, dict[int, tuple[str, str, int]]] = {}
        self._abstract_ids: dict[str, str] = {}
        self._counters: dict[str, dict[int, int]] = {}
        try:
            root = document.part.numbering_part.element
        except (KeyError, NotImplementedError):
            return  # the document has no automatic numbering
        for abstract in root.findall(qn("w:abstractNum")):
            levels = {}
            for level in abstract.findall(qn("w:lvl")):
                levels[int(level.get(qn("w:ilvl")))] = (
                    self._value(level, "w:numFmt", "decimal"),
                    self._value(level, "w:lvlText", ""),
                    int(self._value(level, "w:start", "1")),
                )
            self._levels[abstract.get(qn("w:abstractNumId"))] = levels
        for num in root.findall(qn("w:num")):
            self._abstract_ids[num.get(qn("w:numId"))] = self._value(num, "w:abstractNumId", "")

    @staticmethod
    def _value(element, tag: str, default: str) -> str:
        child = element.find(qn(tag)) if element is not None else None
        return default if child is None else child.get(qn("w:val"), default)

    def label(self, paragraph: Paragraph) -> str:
        """Return the label Word shows before this paragraph, or an empty string."""
        num_pr = None
        style = paragraph.style
        properties = paragraph._p.pPr
        while num_pr is None:
            num_pr = properties.find(qn("w:numPr")) if properties is not None else None
            if num_pr is None:
                if style is None:
                    return ""
                properties, style = style.element.find(qn("w:pPr")), style.base_style

        abstract_id = self._abstract_ids.get(self._value(num_pr, "w:numId", "0"), "")
        levels = self._levels.get(abstract_id, {})
        level = int(self._value(num_pr, "w:ilvl", "0"))
        if level not in levels:
            return ""
        num_format, template, start = levels[level]
        if num_format == "bullet":
            return "-"

        counters = self._counters.setdefault(abstract_id, {})
        counters[level] = counters.get(level, start - 1) + 1
        for deeper in [lv for lv in counters if lv > level]:
            del counters[deeper]

        def fill(match: re.Match[str]) -> str:
            index = int(match.group(1)) - 1
            fmt, _, first = levels.get(index, ("decimal", "", 1))
            return _format_number(counters.get(index, first), fmt)

        return re.sub(r"%(\d)", fill, template).strip()


def _read_blocks(container, numbering: _AutoNumbering) -> list[str]:
    lines: list[str] = []
    for block in container.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                # A merged cell is returned once per column it spans: read it once
                cells = {id(cell._tc): cell for cell in row.cells}.values()
                texts = ["\n".join(_read_blocks(cell, numbering)).strip() for cell in cells]
                lines.append(" | ".join(text for text in texts if text))
        elif block.text.strip():
            lines.append(f"{numbering.label(block)} {block.text}".strip())
    return [line for line in lines if line]


def read_docx(path: Path) -> str:
    """Return the full text of a .docx file."""
    document = Document(str(path))
    return "\n".join(_read_blocks(document, _AutoNumbering(document)))
