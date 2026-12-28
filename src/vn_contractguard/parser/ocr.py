"""Local Vietnamese OCR for scanned PDF pages. Nothing is sent to an outside service."""

from __future__ import annotations

import re
from pathlib import Path

import pypdfium2
import tesserocr

_TESSDATA_DIR = Path(__file__).resolve().parents[3] / "data" / "tessdata"
_DPI = 300
# "Điêu 1:", "-_ Điền 4;" and "Điều §:" are common misreadings of the heading "Điều N:"
_HEADING_RE = re.compile(
    r"(?im)^(?:[^\w\n]|_)*[đd]i[^\W\d_]{1,2}[un][ \t]*(\d{1,2}\b|[§š$](?=[ \t]*[:;.]))(?:[ \t]*;)?"
)


def _fix_heading(match: re.Match[str]) -> str:
    number = match[1] if match[1].isdigit() else "5"
    return f"Điều {number}" + (":" if match[0].endswith(";") else "")


def ocr_pages(path: Path, page_numbers: list[int]) -> dict[int, str]:
    """Read the given pages (counted from 0) as images; return their text by page number."""
    texts: dict[int, str] = {}
    with (
        pypdfium2.PdfDocument(path) as pdf,
        tesserocr.PyTessBaseAPI(path=str(_TESSDATA_DIR), lang="vie") as api,
    ):
        for number in page_numbers:
            api.SetImage(pdf[number].render(scale=_DPI / 72, grayscale=True).to_pil())
            api.SetSourceResolution(_DPI)
            texts[number] = _HEADING_RE.sub(_fix_heading, api.GetUTF8Text())
    return texts
