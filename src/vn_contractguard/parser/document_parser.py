"""Document parser and Vietnamese contract clause splitter."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from vn_contractguard.models import Clause, ClauseCategory, ContractType
from vn_contractguard.parser.docx_reader import read_docx
from vn_contractguard.parser.ocr import ocr_pages

# Clauses with more Vietnamese text than this are split into smaller parts
_MAX_CLAUSE_CHARS = 800
_MAX_HEADING_CHARS = 80
_MAX_SIGNATURE_CHARS = 500

# Look-alike and invisible characters found in Word and PDF files
_CHAR_FIXES = str.maketrans(
    {"\u00a0": " ", "\u00d0": "Đ", "\u00f0": "đ", "\uf0b7": "-", "\r": None}
    | dict.fromkeys("\u200b\ufeff\u00ad")
)
_VIETNAMESE_CHAR_RE = re.compile(r"[À-ỹ]")
_SIGNATURE_RE = re.compile(r"(?im)^[ \t]*\([ \t]*ký\b")

# "Điều 1. Tiền lương", "ĐIỀU 1: ...", "**Điều 1** - ...", "Điều 1 Tiền lương"
_ARTICLE_RE = re.compile(
    r"(?im)^[ \t#*_>]*(điều[ \t]+(\d{1,3})[a-z]?)\b[ \t*_]*([.:–—/|(-]?)[ \t]*(.*)$"
)
_LAW_REFERENCE_RE = re.compile(r"(?i)^(?:bộ luật|luật|nghị định|thông tư|hợp đồng này)")
# Numbered sections, outer level first: "I. ...", "1. ...", "1.1 ...", "1.1.1 ..."
_SECTION_RES = (
    re.compile(r"(?m)^[ \t#*_]*([IVX]{1,5})[.)/:][ \t]*(?=\S).*$"),
    re.compile(r"(?m)^[ \t#*_]*(\d{1,2})[.)/](?!\d)[ \t]*(?=\S).*$"),
    re.compile(r"(?m)^[ \t#*_]*(\d{1,2}\.\d{1,2})(?:[.)/:]|(?=[ \t]))(?!\d)[ \t]*(?=\S).*$"),
    re.compile(r"(?m)^[ \t#*_]*(\d{1,2}\.\d{1,2}\.\d{1,2})[.)/:]?[ \t]+(?=\S).*$"),
)
_ROMAN_NUMBERS = [
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
]
_ITEM_START_RE = re.compile(
    r"^\s*(?:[-–•·*+]|\(?(?:[a-zđ]|[ivx]{1,4}|\d{1,2}(?:\.\d{1,2})*)[.)/]\s|\d{1,2}(?:\.\d{1,2})+\s)"
)

_CATEGORY_KEYWORDS: dict[ClauseCategory, tuple[str, ...]] = {
    "probation_salary": (
        "thử việc",
        "tiền lương",
        "tiền công",
        "mức lương",
        "chế độ nâng lương",
        "lương",
        "phụ cấp",
        "thưởng",
        "bảo hiểm xã hội",
        "bảo hiểm y tế",
        "bảo hiểm thất nghiệp",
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
        "điều chuyển",
        "tạm ngừng việc",
        "trách nhiệm vật chất",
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
        "thời gian làm việc",
        "chế độ làm việc",
        "ca làm việc",
        "giờ làm việc",
        "giờ/ngày",
        "h/ngày",
        "làm thêm giờ",
        "tăng ca",
        "ot",
        "ngày nghỉ",
        "nghỉ phép",
        "nghỉ hằng năm",
        "nghỉ lễ",
        "nghỉ hằng tuần",
        "nghỉ hàng tuần",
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
        pages = [page.extract_text() or "" for page in PdfReader(str(path)).pages]
        scanned = [i for i, text in enumerate(pages) if not text.strip()]
        if scanned:
            for i, text in ocr_pages(path, scanned).items():
                pages[i] = text
        return "\n".join(pages).strip()
    if suffix == ".docx":
        return read_docx(path)
    raise ValueError(f"Unsupported file format: {suffix}")


def normalize_text(text: str) -> str:
    """Give identical-looking Vietnamese text identical characters ("ê" + accent -> "ề")."""
    return unicodedata.normalize("NFC", text).translate(_CHAR_FIXES)


def classify_clause_category(title: str, text: str) -> ClauseCategory:
    """Classify a clause into one of the 5 standard ClauseCategory values."""
    combined = f"{title} {text}".lower()
    scores: dict[ClauseCategory, int] = {
        cat: sum(
            1
            for kw in kws
            if re.search(rf"(?<![^\W\d_]){re.escape(kw)}(?![^\W\d_])", combined)
        )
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


def _vietnamese_length(text: str) -> int:
    """Length of the Vietnamese lines only, so a bilingual copy does not count twice."""
    return sum(len(line) for line in text.split("\n") if _VIETNAMESE_CHAR_RE.search(line))


def _section_number(label: str) -> tuple[str, int]:
    """Split a label into (prefix, counter): "3.2" -> ("3", 2), "IV" -> ("", 4)."""
    prefix, _, counter = label.rpartition(".")
    if counter in _ROMAN_NUMBERS:
        return prefix, _ROMAN_NUMBERS.index(counter) + 1
    return prefix, int(counter) if counter.isdigit() else 0


def _find_sections(text: str) -> list[re.Match[str]]:
    """Find the outermost numbered sections that start at 1 and run in order."""
    found: list[list[re.Match[str]]] = []
    for pattern in _SECTION_RES:
        matches = [(m, *_section_number(m.group(1))) for m in pattern.finditer(text)]
        longest: list[re.Match[str]] = []
        for start, (_, prefix, first) in enumerate(matches):
            if first != 1:
                continue
            chain: list[re.Match[str]] = []
            for match, other_prefix, number in matches[start:]:
                if other_prefix == prefix and number == len(chain) + 1:
                    chain.append(match)
            # On a tie, a chain that restarts after "2." wins: "1. Bên A", "2. Bên B" come before
            # the real sections. One that restarts sooner is only the translation of "1."
            restarts = longest and chain[0].start() > longest[1].start()
            minimum = max(2, len(longest) if restarts else len(longest) + 1)
            if len(chain) >= minimum:
                longest = chain
        if longest:
            found.append(longest)
    return min(found, key=lambda chain: chain[0].start(), default=[])


def _starts_new_item(line: str) -> bool:
    """True if a line opens a new Vietnamese item, not a translation or a wrapped line."""
    if not _VIETNAMESE_CHAR_RE.search(line):
        return False
    return bool(_ITEM_START_RE.match(line)) or line.lstrip()[0].isupper()


def _item_marker(item: str) -> str:
    """Bullet symbol of an item, "a" or "1" for lettered or numbered ones, "" for plain text."""
    match = _ITEM_START_RE.match(item)
    if not match:
        return ""
    symbol = match.group(0).strip(" \t(")[0]
    if symbol.isdigit():
        return "1"
    return "a" if symbol.isalpha() else symbol


def _lead_in_of(line: str) -> str:
    """Last sentence of a line that introduces a list ("... các việc sau:"), else ""."""
    line = line.strip()
    return re.split(r"(?<=[.;])\s+", line)[-1] if line.endswith(":") else ""


def _pack_items(text: str) -> list[str]:
    """Group whole items into blocks of at most _MAX_CLAUSE_CHARS Vietnamese characters."""
    items: list[str] = []
    for line in text.split("\n"):
        if items and not _starts_new_item(line):
            items[-1] += f"\n{line}"
        else:
            items.append(line)

    blocks: list[str] = []
    lead_in = lead_marker = ""
    for item in items:
        marker = _item_marker(item)
        if marker == lead_marker:
            lead_in = ""  # an item at the same level as the lead-in ends its list
        if blocks and _vietnamese_length(f"{blocks[-1]}\n{item}") <= _MAX_CLAUSE_CHARS:
            blocks[-1] += f"\n{item}"
        else:
            # "không được làm các việc sau:" must follow its list into every block
            blocks.append(f"{lead_in}\n{item}" if lead_in else item)
        new_lead_in = _lead_in_of(item.split("\n")[0])
        if new_lead_in:
            lead_in, lead_marker = new_lead_in, marker
    return blocks


def _group_sections(
    sections: list[re.Match[str]], body: str
) -> list[tuple[re.Match[str], re.Match[str], int]]:
    """Join short neighbouring sections; return (first, last, end offset) of each group."""
    groups: list[tuple[re.Match[str], re.Match[str], int]] = []
    for idx, section in enumerate(sections):
        end = sections[idx + 1].start() if idx + 1 < len(sections) else len(body)
        if groups:
            first = groups[-1][0]
            if _vietnamese_length(body[first.start() : end]) <= _MAX_CLAUSE_CHARS:
                groups[-1] = (first, section, end)
                continue
        groups.append((section, section, end))
    return groups


def _split_long_body(
    article: str, title: str, heading: str, body: str
) -> list[tuple[str, str]]:
    """Split a long clause into (title, body) parts: numbered sections first, then items."""
    if _vietnamese_length(body) <= _MAX_CLAUSE_CHARS:
        return [(title, body)]

    groups = _group_sections(_find_sections(body), body)
    if len(groups) > 1:
        parts: list[tuple[str, str]] = []
        # The heading and any lead-in stay with the first section, so no text is lost
        before = body[: groups[0][0].start()].strip()
        intro = f"{heading}\n{before}".strip()
        lead_in = _lead_in_of(before.split("\n")[-1])
        for idx, (match, last, end) in enumerate(groups):
            sub_heading = match.group(0).strip(" \t#*_")
            sub_body = body[match.end() : end].strip()
            sub_title = f"{article} › {sub_heading}"
            if last is not match:
                sub_title = f"{article} › mục {match.group(1)} đến {last.group(1)}"
                sub_body, sub_heading = f"{sub_heading}\n{sub_body}", ""
            elif len(sub_heading) > _MAX_HEADING_CHARS:
                # The section has no heading, only a long first line: keep it in the body
                sub_title = f"{sub_title[:_MAX_HEADING_CHARS].rsplit(' ', 1)[0]}…"
                sub_body, sub_heading = f"{sub_heading}\n{sub_body}".strip(), ""
            sub_body = f"{lead_in if idx else intro}\n{sub_body}".strip()
            parts.extend(_split_long_body(article, sub_title, sub_heading, sub_body))
        return parts

    blocks = _pack_items(body)
    if len(blocks) == 1:
        return [(title, body)]
    return [(f"{title} (phần {i}/{len(blocks)})", b) for i, b in enumerate(blocks, start=1)]


def _build_clauses(
    clause_id: str, article: str, title: str, heading: str, body: str
) -> list[Clause]:
    """Build one Clause, or several ("D3-1", "D3-2"...) when the body is long."""
    parts = _split_long_body(article, title, heading, body)
    if len(parts) == 1:
        texts = [(clause_id, title, f"{heading}\n{body}".strip())]
    else:
        texts = [(f"{clause_id}-{i}", t, f"{t}\n{b}") for i, (t, b) in enumerate(parts, start=1)]
    return [
        Clause(clause_id=i, title=t, text=x, category=classify_clause_category(t, x))
        for i, t, x in texts
    ]


_CONTRACT_NAME_RE = re.compile(r"(?im)^[^\w\n]*((?:hợp đồng|th[oỏ][aả] thuận)\s+[^\n]{2,80})")
_JOB_TITLE_RE = re.compile(r"(?im)^.*(?:chức danh|vị trí|chức vụ).*$")
_CONTRACT_TERM_RE = re.compile(r"(?im)^.*(?:loại hợp đồng|thời hạn hợp đồng).*$")


def _extract_contract_context(intro: str, body: str) -> str:
    """Contract name, term type, and job title: facts every clause depends on but only one place states."""
    name = _CONTRACT_NAME_RE.search(intro)
    term = _CONTRACT_TERM_RE.search(body)
    job = _JOB_TITLE_RE.search(body)
    parts = [
        name.group(1) if name else "",
        term.group(0)[:200] if term else "",
        job.group(0)[:200] if job else "",
    ]
    return "\n".join(" ".join(p.split()) for p in parts if p)


@dataclass
class _Header:
    """Start of a top-level clause: "Điều 3. Tiền lương" or "3. Tiền lương"."""

    start: int
    number: int
    label: str
    title: str


def _find_articles(text: str) -> list[_Header]:
    """Find "Điều N" headings, skipping references such as "theo Điều 4 của Hợp đồng này"."""
    candidates: list[_Header] = []
    for match in _ARTICLE_RE.finditer(text):
        label, number, separator, title = match.groups()
        title = title.strip(" \t*_#")
        is_name = title[:1].isupper() and not _LAW_REFERENCE_RE.match(title)
        if title and not separator and not is_name:
            continue
        full_title = f"{label}: {title}" if title else label
        candidates.append(_Header(match.start(), int(number), label, full_title))

    first = next((i for i, c in enumerate(candidates) if c.number == 1), 0)
    headers: list[_Header] = []
    last = candidates[first].number - 1 if candidates else 0
    for idx in range(first, len(candidates)):
        header = candidates[idx]
        following = candidates[idx + 1].number if idx + 1 < len(candidates) else 0
        restarts = header.number == 1 and last > 1 and following == 2  # an appendix
        if restarts or last < header.number <= last + 2:
            headers.append(header)
            last = header.number
    return headers


def _find_headers(text: str) -> list[_Header]:
    """Find top-level clauses: "Điều N" headings, or numbered sections if there are none."""
    headers = _find_articles(text)
    if headers:
        return headers
    sections = _find_sections(text)
    # Sections that start late are a list inside the contract, not its main structure
    if not sections or _vietnamese_length(text[: sections[0].start()]) * 2 > _vietnamese_length(text):
        return []
    return [
        _Header(m.start(), i, f"Mục {m.group(1)}", m.group(0).strip(" \t#*_"))
        for i, m in enumerate(sections, start=1)
    ]


def split_clauses(text: str) -> list[Clause]:
    """Split Vietnamese contract text into structured Clause objects."""
    clean_text = text.strip()
    signature = _SIGNATURE_RE.search(clean_text)
    if signature and len(clean_text) - signature.start() <= _MAX_SIGNATURE_CHARS:
        clean_text = clean_text[: signature.start()].strip()
    if not clean_text:
        return []

    headers = _find_headers(clean_text)
    if not headers:
        return _build_clauses("D1", "Hợp đồng", "Điều khoản chung", "", clean_text)

    clauses: list[Clause] = []
    before = clean_text[: headers[0].start].strip()
    if headers[0].number > 1 and before:
        # Earlier clauses were not recognized: review their text instead of dropping it
        title = f"Phần trước {headers[0].label}"
        clauses += _build_clauses("D0", title, title, "", before)
    ends = [header.start for header in headers[1:]] + [len(clean_text)]
    used_ids: set[str] = set()
    for idx, (header, end) in enumerate(zip(headers, ends, strict=True), start=1):
        clause_id = f"D{header.number}"
        if clause_id in used_ids:
            clause_id = f"{clause_id}.{idx}"  # an appendix restarts at "Điều 1"
        used_ids.add(clause_id)
        heading, _, body = clean_text[header.start : end].strip().partition("\n")
        clauses += _build_clauses(clause_id, header.label, header.title, heading, body)

    first = headers[0].start
    context = _extract_contract_context(clean_text[:first], clean_text[first:])
    return [clause.model_copy(update={"context": context}) for clause in clauses]
