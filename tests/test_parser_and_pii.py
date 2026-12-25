"""Unit tests for document parsing, clause splitting, and PII masking."""

from __future__ import annotations

from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfWriter

from vn_contractguard.parser.document_parser import (
    classify_clause_category,
    detect_contract_type,
    parse_document,
    split_clauses,
)
from vn_contractguard.parser.pii_masker import PIIMasker


def test_pii_masker_masks_and_unmasks_all_types() -> None:
    masker = PIIMasker()
    text = (
        "Họ tên: Lê Văn C, CCCD 079098001122, SĐT +84 912 345 678, "
        "Email levanc@company.vn, tài khoản ngân hàng 19034567890123. "
        "Mức lương 200000000 đồng."
    )
    masked, count, mapping = masker.mask(text)

    assert count == 4
    assert "079098001122" not in masked
    assert "912 345 678" not in masked
    assert "levanc@company.vn" not in masked
    assert "19034567890123" not in masked
    # Currency amounts should NOT be masked as CCCD
    assert "200000000 đồng" in masked

    restored = masker.unmask(masked, mapping)
    assert restored == text


def test_pii_masker_empty_text() -> None:
    masker = PIIMasker()
    masked, count, mapping = masker.mask("")
    assert masked == ""
    assert count == 0
    assert mapping == {}


def test_parse_document_txt_md_docx_pdf(tmp_path: Path) -> None:
    content = "Điều 1: Phạm vi công việc\nThiết kế phần mềm quản lý."

    txt_file = tmp_path / "contract.txt"
    txt_file.write_text(content, encoding="utf-8")
    assert parse_document(txt_file) == content

    md_file = tmp_path / "contract.md"
    md_file.write_text(content, encoding="utf-8")
    assert parse_document(str(md_file)) == content

    docx_file = tmp_path / "contract.docx"
    doc = DocxDocument()
    doc.add_paragraph("Điều 1: Phạm vi công việc")
    doc.add_paragraph("Thiết kế phần mềm quản lý.")
    doc.save(str(docx_file))
    parsed_docx = parse_document(docx_file)
    assert "Điều 1: Phạm vi công việc" in parsed_docx
    assert "Thiết kế phần mềm quản lý." in parsed_docx

    pdf_file = tmp_path / "empty_page.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with pdf_file.open("wb") as f:
        writer.write(f)
    # Blank PDF returns empty string cleanly without crashing
    assert parse_document(pdf_file) == ""


def test_split_clauses_and_categories(sample_labor_contract_text: str) -> None:
    clauses = split_clauses(sample_labor_contract_text)
    assert len(clauses) == 3
    assert clauses[0].clause_id == "D1"
    assert clauses[1].clause_id == "D2"
    assert clauses[1].category == "probation_salary"
    assert clauses[2].clause_id == "D3"
    assert clauses[2].category == "termination_penalty"


def test_split_clauses_numbered_sections() -> None:
    text = (
        "1. Thời giờ làm việc\nLàm việc 8 giờ mỗi ngày.\n\n"
        "2. Bảo mật thông tin\nGiữ bí mật kinh doanh trong 12 tháng."
    )
    clauses = split_clauses(text)
    assert len(clauses) == 2
    assert clauses[0].category == "working_time_leave"
    assert clauses[1].category == "confidentiality_ip"


def test_detect_contract_type(
    sample_labor_contract_text: str,
    sample_service_contract_text: str,
) -> None:
    assert detect_contract_type(sample_labor_contract_text) == "labor_contract"
    assert detect_contract_type(sample_service_contract_text) == "service_contract"


def test_classify_clause_category_fallback() -> None:
    assert classify_clause_category("Điều 14", "Hiệu lực hợp đồng gồm 2 bản.") == "admin_general"
