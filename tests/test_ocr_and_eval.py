"""Tests for scanned PDFs and for scoring whole contracts."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from eval.metrics import compute_classification_metrics
from eval.run_eval import load_labels, merge_by_article
from vn_contractguard.parser.document_parser import parse_document
from vn_contractguard.parser.ocr import _HEADING_RE, _fix_heading


def test_scanned_pdf_is_read_with_ocr(tmp_path: Path) -> None:
    page = Image.new("L", (1240, 600), 255)
    font = ImageFont.load_default(size=48)
    ImageDraw.Draw(page).text((100, 200), "HOP DONG 2026", font=font, fill=0)
    scan = tmp_path / "scan.pdf"
    page.save(scan, resolution=150)

    text = parse_document(scan)
    assert "2026" in text


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Điêu 1: Thời hạn", "Điều 1: Thời hạn"),
        ("-_ Điền 4: Nghĩa vụ", "Điều 4: Nghĩa vụ"),
        ("Điều 2; Chế độ làm việc", "Điều 2: Chế độ làm việc"),
        ("Điêu §; Điều khoản thi hành", "Điều 5: Điều khoản thi hành"),
        ("Điều hành người lao động", "Điều hành người lao động"),
        ("theo Điêu 4 của hợp đồng", "theo Điêu 4 của hợp đồng"),
    ],
)
def test_misread_article_headings_are_repaired(line: str, expected: str) -> None:
    assert _HEADING_RE.sub(_fix_heading, line) == expected


def test_worst_label_of_an_article_wins() -> None:
    merged = merge_by_article(
        [(3, "UNFAVORABLE", []), (3, "ILLEGAL", ["BLLĐ 2019 - Điều 26"]), (4, "SAFE", [])]
    )
    assert merged == {3: ("ILLEGAL", {"BLLĐ 2019 - Điều 26"}), 4: ("SAFE", set())}


def test_labels_cover_all_contracts() -> None:
    labels = load_labels()
    assert len(labels) == 20
    assert labels["HD05"][1] == ("ILLEGAL", {"BLLĐ 2019 - Điều 20"})


def test_classification_metrics() -> None:
    scores = compute_classification_metrics(
        ["ILLEGAL", "ILLEGAL", "SAFE", "SAFE"], ["ILLEGAL", "SAFE", "SAFE", "UNFAVORABLE"]
    )
    assert scores["illegal_precision"] == 1.0
    assert scores["illegal_recall"] == 0.5
    assert scores["safe_fpr"] == 0.5
