"""Document parser and Vietnamese contract clause splitter."""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

from vn_contractguard.models import Clause, ClauseCategory, ContractType

_CLAUSE_HEADER_RE = re.compile(
    r"(?im)^(?:\s*)(Điều\s+\d+[a-zA-Z]?)\s*(?:[.:–\-—]\s*(.*))?$"
)
_NUMBERED_HEADER_RE = re.compile(
    r"(?m)^(?:\s*)(\d{1,2})\.\s+([A-ZÀ-Ỹ][^\n]{3,80})$"
)

_CATEGORY_KEYWORDS: dict[ClauseCategory, tuple[str, ...]] = {
    "probation_salary": (
        "thử việc",
        "tiền lương",
        "mức lương",
        "lương",
        "phụ cấp",
        "thưởng",
        "bảo hiểm xã hội",
        "bhxh",
        "bhyt",
        "bhtn",
        "đặt cọc",
        "ký quỹ",
        "giấy tờ tùy thân",
        "văn bằng",
        "bằng đại học",
        "cccd",
        "cmnd",
        "thanh toán",
        "thù lao",
    ),
    "termination_penalty": (
        "chấm dứt",
        "đơn phương",
        "sa thải",
        "kỷ luật",
        "phạt tiền",
        "cắt lương",
        "trừ lương",
        "phạt vi phạm",
        "bồi thường",
        "báo trước",
        "thôi việc",
        "nghỉ việc",
        "đào tạo",
        "hoàn trả chi phí",
    ),
    "confidentiality_ip": (
        "bảo mật",
        "bí mật kinh doanh",
        "bí mật công nghệ",
        "nda",
        "không cạnh tranh",
        "nca",
        "sở hữu trí tuệ",
        "bản quyền",
        "quyền tác giả",
        "sáng chế",
        "tiết lộ thông tin",
    ),
    "working_time_leave": (
        "thời giờ làm việc",
        "giờ làm việc",
        "làm thêm giờ",
        "tăng ca",
        "ot",
        "nghỉ phép",
        "nghỉ hằng năm",
        "nghỉ lễ",
        "nghỉ hằng tuần",
        "nghỉ giữa giờ",
        "thai sản",
        "mang thai",
        "nuôi con nhỏ",
    ),
}

_LABOR_INDICATORS = (
    "hợp đồng lao động",
    "người lao động",
    "người sử dụng lao động",
    "thử việc",
    "bảo hiểm xã hội",
    "bhxh",
    "nội quy lao động",
    "sa thải",
    "nghỉ phép năm",
    "lương thử việc",
)

_SERVICE_INDICATORS = (
    "hợp đồng dịch vụ",
    "hợp đồng cung cấp dịch vụ",
    "bên cung ứng dịch vụ",
    "bên sử dụng dịch vụ",
    "freelancer",
    "freelance",
    "nghiệm thu",
    "bàn giao sản phẩm",
    "thù lao dịch vụ",
    "hóa đơn gtgt",
    "b2b",
)


def parse_document(source: str | Path) -> str:
    """Read text from .txt, .md, .pdf, .docx, or return raw text directly."""
    if isinstance(source, Path):
        return _read_file_path(source)

    stripped = source.strip()
    if "\n" not in stripped and len(stripped) < 512:
        candidate = Path(stripped)
        if candidate.exists() and candidate.is_file():
            return _read_file_path(candidate)

    return source


def _read_file_path(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8")
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    if suffix == ".docx":
        doc = DocxDocument(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n".join(paragraphs).strip()
    raise ValueError(f"Unsupported file format: {suffix}")


def classify_clause_category(title: str, text: str) -> ClauseCategory:
    """Classify a clause into one of the 5 standard ClauseCategory values."""
    combined = f"{title} {text}".lower()
    scores: dict[ClauseCategory, int] = {
        cat: sum(1 for kw in kws if kw in combined)
        for cat, kws in _CATEGORY_KEYWORDS.items()
    }
    best_cat, best_score = max(scores.items(), key=lambda item: item[1])
    if best_score == 0:
        return "admin_general"
    return best_cat


def detect_contract_type(text: str) -> ContractType:
    """Detect whether contract text is a labor_contract or service_contract."""
    lower = text.lower()
    labor_score = sum(1 for kw in _LABOR_INDICATORS if kw in lower)
    service_score = sum(1 for kw in _SERVICE_INDICATORS if kw in lower)

    if service_score > labor_score:
        return "service_contract"
    if labor_score > 0:
        return "labor_contract"
    return "labor_contract"


def split_clauses(text: str) -> list[Clause]:
    """Split Vietnamese contract text into structured Clause objects."""
    clean_text = text.strip()
    if not clean_text:
        return []

    matches = list(_CLAUSE_HEADER_RE.finditer(clean_text))
    if not matches:
        matches = list(_NUMBERED_HEADER_RE.finditer(clean_text))

    if not matches:
        category = classify_clause_category("", clean_text)
        return [
            Clause(
                clause_id="D1",
                title="Điều khoản chung",
                text=clean_text,
                category=category,
            )
        ]

    clauses: list[Clause] = []
    for idx, match in enumerate(matches):
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(clean_text)
        block = clean_text[start:end].strip()

        raw_id = match.group(1).strip()
        raw_title = (match.group(2) or "").strip()

        num_match = re.search(r"\d+", raw_id)
        clause_id = f"D{num_match.group(0)}" if num_match else f"D{idx + 1}"
        title = f"{raw_id}: {raw_title}" if raw_title else raw_id

        category = classify_clause_category(title, block)
        clauses.append(
            Clause(
                clause_id=clause_id,
                title=title,
                text=block,
                category=category,
            )
        )

    return clauses
