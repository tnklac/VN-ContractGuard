"""Unit tests for document parsing, clause splitting, and PII masking."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document as DocxDocument
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from pypdf import PdfWriter

from vn_contractguard.parser.document_parser import (
    classify_clause_category,
    detect_contract_type,
    normalize_text,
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


def test_classify_ignores_keywords_inside_other_words() -> None:
    # "ot" (tăng ca) must not match English words such as "other" or "not"
    assert classify_clause_category("", "Do not hand over to other people.") == "admin_general"
    assert classify_clause_category("", "Lương OT trả theo giờ làm việc.") == "working_time_leave"


def test_classify_natural_vietnamese_contract_phrases() -> None:
    assert classify_clause_category("Điều 2", "Thời gian làm việc: 8h/ngày") == "working_time_leave"
    assert (
        classify_clause_category("Điều 2: Chế độ làm việc", "Nghỉ hàng tuần vào Chủ nhật.")
        == "working_time_leave"
    )
    assert (
        classify_clause_category(
            "Điều 3", "Tiền công, chế độ nâng lương, bảo hiểm y tế và bảo hiểm thất nghiệp."
        )
        == "probation_salary"
    )
    assert (
        classify_clause_category(
            "Điều 5", "Điều chuyển công tác, tạm ngừng việc và trách nhiệm vật chất."
        )
        == "termination_penalty"
    )
    assert (
        classify_clause_category(
            "Điều 6: Hiệu lực hợp đồng", "Hợp đồng lập thành 02 bản có giá trị như nhau."
        )
        == "admin_general"
    )


def test_parse_docx_reads_tables_in_place(tmp_path: Path) -> None:
    doc = DocxDocument()
    doc.add_paragraph("Điều 3: Tiền lương")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Lương cơ bản"
    table.cell(0, 1).text = "10.000.000 đồng"
    doc.add_paragraph("Điều 4: Bảo mật")
    path = tmp_path / "table.docx"
    doc.save(str(path))
    assert parse_document(path) == (
        "Điều 3: Tiền lương\nLương cơ bản | 10.000.000 đồng\nĐiều 4: Bảo mật"
    )


_LONG = "Người lao động thực hiện đúng quy định của công ty. " * 10


def test_long_clause_is_split_by_numbered_sections() -> None:
    text = (
        "Điều 3: Quyền và nghĩa vụ\n"
        f"1. Tiền lương\n{_LONG}\n"
        "2. Cam kết bảo mật\n"
        f"2.1 Sử dụng máy tính\n2.1 Using laptop\n{_LONG}\n"
        f"2.2 Chế tài\n2.2 Liability\n{_LONG}\n"
        "Điều 4: Hiệu lực\nHợp đồng gồm 02 bản."
    )
    clauses = split_clauses(text)
    assert [c.title for c in clauses] == [
        "Điều 3 › 1. Tiền lương",
        "Điều 3 › 2.1 Sử dụng máy tính",
        "Điều 3 › 2.2 Chế tài",
        "Điều 4: Hiệu lực",
    ]
    assert [c.clause_id for c in clauses] == ["D3-1", "D3-2", "D3-3", "D4"]
    # Each part shows its own heading first, then only its own content
    assert clauses[2].text.startswith("Điều 3 › 2.2 Chế tài\n")
    assert "Sử dụng máy tính" not in clauses[2].text
    # A section heading that only introduces sub-sections is kept with the first one
    assert "2. Cam kết bảo mật" in clauses[1].text


def test_long_clause_without_numbers_is_split_between_items() -> None:
    items = [f"- Khoản {i}: {'nội dung thỏa thuận ' * 10}" for i in range(12)]
    english = "  Item in English that belongs to the line above."
    text = "Điều 5: Thi hành\n" + "\n".join(f"{i}\n{english}" for i in items)
    clauses = split_clauses(text)
    assert len(clauses) > 1
    assert clauses[0].title == f"Điều 5: Thi hành (phần 1/{len(clauses)})"
    joined = "\n".join(c.text for c in clauses)
    assert all(joined.count(item.strip()) == 1 for item in items)
    # A translation never gets separated from the Vietnamese line it follows
    assert all(c.text.split("\n")[1].startswith("- Khoản") for c in clauses)


def test_short_clause_keeps_its_sections_together() -> None:
    text = "Điều 2: Thời giờ\n2.1 Làm 8 giờ mỗi ngày.\n2.2 Nghỉ Chủ nhật."
    clauses = split_clauses(text)
    assert len(clauses) == 1
    assert clauses[0].text == text


def test_signature_block_and_appendix() -> None:
    text = (
        "Điều 1: Hiệu lực\nHợp đồng gồm 02 bản.\n"
        "Người lao động\n(Ký, ghi rõ họ tên)\nNguyễn Văn A"
    )
    clauses = split_clauses(text)
    assert "Nguyễn Văn A" not in clauses[0].text
    assert "02 bản" in clauses[0].text

    ids = [c.clause_id for c in split_clauses("Điều 1: A\nx\nĐiều 2: B\ny\nĐiều 1: C\nz\nĐiều 2: D")]
    assert len(set(ids)) == 4


def test_split_list_repeats_its_lead_in() -> None:
    acts = "\n".join(f"Hành vi số {i}: {'sao chép dữ liệu ' * 8}" for i in range(12))
    text = (
        "Điều 3: Bảo mật\n- Giữ bí mật. Người lao động không được thực hiện các hành vi sau:\n"
        f"{acts}\n- Thông báo ngay khi có sự cố. {'Hợp tác xử lý. ' * 60}"
    )
    clauses = split_clauses(text)
    lead_in = "Người lao động không được thực hiện các hành vi sau:"
    # Without the lead-in, a list of banned acts would read like a list of permissions
    for clause in clauses:
        if "Hành vi số" in clause.text:
            assert lead_in in clause.text
    # The next "-" item closes the list
    assert "Thông báo ngay" in clauses[-1].text
    assert lead_in not in clauses[-1].text


# One case per way of writing headings; each must give the same three clauses
@pytest.mark.parametrize(
    "headings",
    [
        ("Điều 1. Công việc", "Điều 2. Tiền lương", "Điều 3. Bảo mật"),
        ("ĐIỀU 1: CÔNG VIỆC", "ĐIỀU 2: TIỀN LƯƠNG", "ĐIỀU 3: BẢO MẬT"),
        ("Điều 1 Công việc", "Điều 2 Tiền lương", "Điều 3 Bảo mật"),
        ("**Điều 1.** Công việc", "**Điều 2.** Tiền lương", "**Điều 3.** Bảo mật"),
        ("## Điều 1 - Công việc", "## Điều 2 - Tiền lương", "## Điều 3 - Bảo mật"),
        ("Điều 1/ Article 1: Công việc", "Điều 2/ Article 2: Lương", "Điều 3/ Article 3: Mật"),
        ("I. CÔNG VIỆC", "II. TIỀN LƯƠNG", "III. BẢO MẬT"),
        ("1. Công việc", "2. Tiền lương", "3. Bảo mật"),
        ("1/ Công việc", "2/ Tiền lương", "3/ Bảo mật"),
    ],
)
def test_heading_styles(headings: tuple[str, str, str]) -> None:
    body = "Hai bên thực hiện đúng thỏa thuận.\n1.1 Chi tiết một.\n1.2 Chi tiết hai."
    preamble = "HỢP ĐỒNG\nCăn cứ Bộ luật Lao động\nBên A: Công ty X\nBên B: Ông Y\n"
    clauses = split_clauses(preamble + "\n".join(f"{h}\n{body}" for h in headings))
    assert [c.clause_id for c in clauses] == ["D1", "D2", "D3"]
    assert [c.text.split("\n")[0] for c in clauses] == list(headings)


def test_reference_to_an_article_is_not_a_heading() -> None:
    text = (
        "Điều 1. Phạm vi\nThực hiện theo\nĐiều 3 của Hợp đồng này và theo\n"
        "Điều 2 Bộ luật Lao động.\nĐiều 2. Lương\nTrả lương theo\nĐiều 1.\n"
        "Điều 3. Hiệu lực\nTừ ngày ký."
    )
    titles = [c.title for c in split_clauses(text)]
    assert titles == ["Điều 1: Phạm vi", "Điều 2: Lương", "Điều 3: Hiệu lực"]


def test_party_list_is_not_the_contract_structure() -> None:
    text = (
        "1. Bên A: Công ty X\n2. Bên B: Ông Y\nHai bên thỏa thuận:\n"
        "1. Công việc\nThiết kế.\n2. Thù lao\nTrả một lần.\n3. Bảo mật\nGiữ kín."
    )
    assert [c.title for c in split_clauses(text)] == ["1. Công việc", "2. Thù lao", "3. Bảo mật"]


def test_unrecognized_beginning_is_reviewed_not_dropped() -> None:
    clauses = split_clauses("Phạt tiền khi đi muộn.\nĐiều 7. Khác\nKhông có.")
    assert [c.clause_id for c in clauses] == ["D0", "D7"]
    assert "Phạt tiền" in clauses[0].text


def test_normalize_text_unifies_vietnamese_accents() -> None:
    decomposed = "\u0110i\u00ea\u0300u 1:\u00a0L\u01b0\u01a1ng"
    assert normalize_text(decomposed) == "Điều 1: Lương"
    assert normalize_text("\u00d0iều 2") == "Điều 2"


def test_docx_auto_numbering_is_restored(tmp_path: Path) -> None:
    doc = DocxDocument()
    abstract = parse_xml(
        f"""<w:abstractNum {nsdecls("w")} w:abstractNumId="90">
        <w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/>
          <w:lvlText w:val="Điều %1."/></w:lvl>
        <w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="decimal"/>
          <w:lvlText w:val="%1.%2"/></w:lvl>
        <w:lvl w:ilvl="2"><w:start w:val="1"/><w:numFmt w:val="lowerRoman"/>
          <w:lvlText w:val="(%3)"/></w:lvl></w:abstractNum>"""
    )
    numbering = doc.part.numbering_part.element
    numbering.insert(0, abstract)
    numbering.append(
        parse_xml(f'<w:num {nsdecls("w")} w:numId="90"><w:abstractNumId w:val="90"/></w:num>')
    )
    for level, text in [(0, "Lương"), (1, "Mức"), (2, "a"), (2, "b"), (0, "Phép"), (1, "Năm")]:
        num_pr = doc.add_paragraph(text)._p.get_or_add_pPr().get_or_add_numPr()
        num_pr.get_or_add_numId().val = 90
        num_pr.get_or_add_ilvl().val = level
    path = tmp_path / "auto.docx"
    doc.save(str(path))
    assert parse_document(path).split("\n") == [
        "Điều 1. Lương", "1.1 Mức", "(i) a", "(ii) b", "Điều 2. Phép", "2.1 Năm",
    ]


def test_long_intro_before_short_sections_does_not_loop() -> None:
    text = f"Điều 1. Chung\n{_LONG}{_LONG}\n1.1 Ngắn thôi.\n1.2 Cũng ngắn thôi."
    joined = "\n".join(c.text for c in split_clauses(text))
    assert joined.count("1.1 Ngắn") == joined.count("1.2 Cũng") == 1


def test_clauses_know_the_contract_name_and_job_title() -> None:
    clauses = split_clauses(
        "CÔNG TY ABC\nHỢP ĐỒNG THỬ VIỆC\nSố: 01/HĐTV\n"
        "- Căn cứ Bộ luật Lao động 2019;\nĐại diện: Ông B, chức vụ: Giám đốc\n"
        "Điều 1. Công việc\n1.1. Chức danh chuyên môn: Kỹ sư phần mềm\n"
        "Điều 2. Tiền lương\nMức lương: 70% mức lương chính thức.\n"
    )
    expected = "HỢP ĐỒNG THỬ VIỆC\n1.1. Chức danh chuyên môn: Kỹ sư phần mềm"
    assert [c.context for c in clauses] == [expected, expected]
