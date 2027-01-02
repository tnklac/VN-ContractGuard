"""Deterministic statutory rule-based checker for Vietnamese contracts."""

from __future__ import annotations

import re
from typing import Any


def _make_violation(
    rule_id: str,
    law: str,
    law_short: str,
    article: str,
    message: str,
    severity: str = "HIGH",
) -> dict[str, Any]:
    return {
        "rule_id": rule_id,
        "law": law,
        "law_short": law_short,
        "article": article,
        "citation_key": f"{law_short} - {article}",
        "violation_type": "ILLEGAL",
        "severity": severity,
        "message": message,
    }


_JOB_LEVEL_LABELS = {
    "enterprise_manager": "người quản lý doanh nghiệp",
    "college_plus": "công việc cần trình độ cao đẳng trở lên",
    "vocational_tech": "công việc cần trình độ trung cấp, công nhân kỹ thuật",
    "other": "công việc khác",
}
_TERM_TYPE_LABELS = {
    "indefinite": "không xác định thời hạn",
    "12_to_36_months": "xác định thời hạn từ 12 đến 36 tháng",
    "under_12_months": "xác định thời hạn dưới 12 tháng",
}


def check_labor_rules(
    probation_days: int | None = None,
    job_level: str = "college_plus",
    probation_salary_percent: float | None = None,
    repeated_probation: bool = False,
    daily_hours: float | None = None,
    weekly_hours: float | None = None,
    works_all_seven_days: bool = False,
    overtime_daily_hours: float | None = None,
    overtime_monthly_hours: float | None = None,
    overtime_yearly_hours: float | None = None,
    is_special_industry: bool = False,
    has_fine_or_salary_cut: bool = False,
    holds_original_id_or_diploma: bool = False,
    requires_deposit: bool = False,
    termination_notice_days: int | None = None,
    contract_term_type: str = "unknown",
    contract_term_months: int | None = None,
    unlawful_termination_clause: bool = False,
    commercial_penalty_percent: float | None = None,
    is_commercial_contract: bool = False,
    annual_leave_days: int | None = None,
    excludes_mandatory_insurance: bool = False,
    terminates_pregnant_or_nursing: bool = False,
) -> dict[str, Any]:
    """Run deterministic statutory checks against BLLĐ 2019 and LTM 2005."""
    violations: list[dict[str, Any]] = []
    checked_rules: list[str] = []

    if probation_days is not None or repeated_probation:
        checked_rules.append("probation_duration")
        limits = {
            "enterprise_manager": 180,
            "college_plus": 60,
            "vocational_tech": 30,
            "other": 6,
        }
        max_days = limits.get(job_level, 60)
        if probation_days is not None and probation_days > max_days:
            violations.append(
                _make_violation(
                    rule_id="PROBATION_DURATION_EXCEEDED",
                    law="Bộ luật Lao động 2019",
                    law_short="BLLĐ 2019",
                    article="Điều 25",
                    message=(
                        f"Thời gian thử việc {probation_days} ngày vượt mức tối đa "
                        f"{max_days} ngày đối với {_JOB_LEVEL_LABELS.get(job_level, job_level)}."
                    ),
                )
            )
        elif repeated_probation:
            violations.append(
                _make_violation(
                    rule_id="REPEATED_PROBATION_PROHIBITED",
                    law="Bộ luật Lao động 2019",
                    law_short="BLLĐ 2019",
                    article="Điều 25",
                    message="Chỉ được thử việc một lần đối với một công việc, không được gia hạn hoặc thử việc lại.",
                )
            )

    if probation_salary_percent is not None:
        checked_rules.append("probation_salary")
        if probation_salary_percent < 85.0:
            violations.append(
                _make_violation(
                    rule_id="PROBATION_SALARY_BELOW_85",
                    law="Bộ luật Lao động 2019",
                    law_short="BLLĐ 2019",
                    article="Điều 26",
                    message=(
                        f"Lương thử việc {probation_salary_percent}% thấp hơn mức tối thiểu "
                        "85% lương chính thức."
                    ),
                )
            )

    if daily_hours is not None or weekly_hours is not None:
        checked_rules.append("normal_working_hours")
        if (daily_hours is not None and daily_hours > 8.0) or (
            weekly_hours is not None and weekly_hours > 48.0
        ):
            violations.append(
                _make_violation(
                    rule_id="WORKING_HOURS_EXCEEDED",
                    law="Bộ luật Lao động 2019",
                    law_short="BLLĐ 2019",
                    article="Điều 105",
                    message=(
                        f"Giờ làm việc bình thường ({daily_hours}h/ngày, {weekly_hours}h/tuần) "
                        "vượt giới hạn 8 giờ/ngày hoặc 48 giờ/tuần."
                    ),
                )
            )

    if works_all_seven_days:
        checked_rules.append("weekly_rest_day")
        violations.append(
            _make_violation(
                rule_id="NO_WEEKLY_REST",
                law="Bộ luật Lao động 2019",
                law_short="BLLĐ 2019",
                article="Điều 111",
                message=(
                    "Lịch làm việc cả 7 ngày/tuần (từ thứ 2 đến chủ nhật) không bảo đảm "
                    "nghỉ hằng tuần ít nhất 24 giờ liên tục theo Điều 111 BLLĐ 2019."
                ),
            )
        )

    if contract_term_months is not None:
        checked_rules.append("fixed_term_duration")
        if contract_term_months > 36:
            violations.append(
                _make_violation(
                    rule_id="FIXED_TERM_EXCEEDS_36_MONTHS",
                    law="Bộ luật Lao động 2019",
                    law_short="BLLĐ 2019",
                    article="Điều 20",
                    message=(
                        f"Hợp đồng lao động xác định thời hạn {contract_term_months} tháng vượt "
                        "thời hạn tối đa 36 tháng theo Điều 20 BLLĐ 2019."
                    ),
                )
            )

    if (
        overtime_daily_hours is not None
        or overtime_monthly_hours is not None
        or overtime_yearly_hours is not None
    ):
        checked_rules.append("overtime_hours")
        yearly_cap = 300.0 if is_special_industry else 200.0
        if (
            (overtime_daily_hours is not None and overtime_daily_hours > 4.0)
            or (overtime_monthly_hours is not None and overtime_monthly_hours > 40.0)
            or (overtime_yearly_hours is not None and overtime_yearly_hours > yearly_cap)
        ):
            violations.append(
                _make_violation(
                    rule_id="OVERTIME_LIMIT_EXCEEDED",
                    law="Bộ luật Lao động 2019",
                    law_short="BLLĐ 2019",
                    article="Điều 107",
                    message=(
                        f"Số giờ làm thêm vượt giới hạn luật định "
                        f"(tối đa 4h/ngày, 40h/tháng, {int(yearly_cap)}h/năm)."
                    ),
                )
            )

    if has_fine_or_salary_cut:
        checked_rules.append("disciplinary_fine_or_salary_cut")
        violations.append(
            _make_violation(
                rule_id="PROHIBITED_FINE_OR_SALARY_CUT",
                law="Bộ luật Lao động 2019",
                law_short="BLLĐ 2019",
                article="Điều 127",
                message="Cấm phạt tiền, cắt lương thay cho việc xử lý kỷ luật lao động.",
            )
        )

    if holds_original_id_or_diploma or requires_deposit:
        checked_rules.append("prohibited_guarantee_or_id_retention")
        violations.append(
            _make_violation(
                rule_id="PROHIBITED_ID_RETENTION_OR_DEPOSIT",
                law="Bộ luật Lao động 2019",
                law_short="BLLĐ 2019",
                article="Điều 17",
                message=(
                    "Cấm giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ hoặc "
                    "yêu cầu đặt cọc tiền/tài sản khi giao kết, thực hiện HĐLĐ."
                ),
            )
        )

    if termination_notice_days is not None and contract_term_type != "unknown":
        checked_rules.append("termination_notice")
        statutory_notice = {
            "indefinite": 45,
            "12_to_36_months": 30,
            "under_12_months": 3,
        }.get(contract_term_type)
        if statutory_notice is not None and termination_notice_days < statutory_notice:
            violations.append(
                _make_violation(
                    rule_id="INSUFFICIENT_TERMINATION_NOTICE",
                    law="Bộ luật Lao động 2019",
                    law_short="BLLĐ 2019",
                    article="Điều 35",
                    message=(
                        f"Thời hạn báo trước {termination_notice_days} ngày ngắn hơn mức tối thiểu "
                        f"{statutory_notice} ngày đối với hợp đồng {_TERM_TYPE_LABELS[contract_term_type]}."
                    ),
                )
            )
        elif statutory_notice is not None and termination_notice_days > statutory_notice:
            violations.append(
                _make_violation(
                    rule_id="EXCESSIVE_TERMINATION_NOTICE",
                    law="Bộ luật Lao động 2019",
                    law_short="BLLĐ 2019",
                    article="Điều 35",
                    message=(
                        f"Yêu cầu báo trước {termination_notice_days} ngày vượt quá thời hạn luật định "
                        f"{statutory_notice} ngày đối với hợp đồng {_TERM_TYPE_LABELS[contract_term_type]}."
                    ),
                )
            )

    if unlawful_termination_clause:
        checked_rules.append("unlawful_termination")
        violations.append(
            _make_violation(
                rule_id="UNLAWFUL_UNILATERAL_TERMINATION",
                law="Bộ luật Lao động 2019",
                law_short="BLLĐ 2019",
                article="Điều 36",
                message="Người sử dụng lao động không được đơn phương chấm dứt HĐLĐ trái căn cứ hoặc không báo trước theo luật định.",
            )
        )

    if is_commercial_contract and commercial_penalty_percent is not None:
        checked_rules.append("commercial_penalty_cap")
        if commercial_penalty_percent > 8.0:
            violations.append(
                _make_violation(
                    rule_id="COMMERCIAL_PENALTY_EXCEEDS_8_PERCENT",
                    law="Luật Thương mại 2005",
                    law_short="LTM 2005",
                    article="Điều 301",
                    message=(
                        f"Mức phạt vi phạm hợp đồng thương mại {commercial_penalty_percent}% "
                        "vượt trần tối đa 8% giá trị phần nghĩa vụ bị vi phạm."
                    ),
                )
            )

    if annual_leave_days is not None:
        checked_rules.append("annual_leave")
        if annual_leave_days < 12:
            violations.append(
                _make_violation(
                    rule_id="ANNUAL_LEAVE_BELOW_12_DAYS",
                    law="Bộ luật Lao động 2019",
                    law_short="BLLĐ 2019",
                    article="Điều 113",
                    message=(
                        f"Số ngày nghỉ phép năm {annual_leave_days} ngày thấp hơn mức tối thiểu "
                        "12 ngày/năm đối với điều kiện làm việc bình thường."
                    ),
                )
            )

    if excludes_mandatory_insurance:
        checked_rules.append("mandatory_social_insurance")
        violations.append(
            _make_violation(
                rule_id="EXCLUDES_MANDATORY_INSURANCE",
                law="Bộ luật Lao động 2019",
                law_short="BLLĐ 2019",
                article="Điều 168",
                message="Không được thỏa thuận không tham gia BHXH, BHYT, BHTN bắt buộc cho HĐLĐ từ đủ 1 tháng trở lên.",
            )
        )

    if terminates_pregnant_or_nursing:
        checked_rules.append("maternity_protection")
        violations.append(
            _make_violation(
                rule_id="PROHIBITED_MATERNITY_TERMINATION",
                law="Bộ luật Lao động 2019",
                law_short="BLLĐ 2019",
                article="Điều 137",
                message=(
                    "Cấm sa thải hoặc đơn phương chấm dứt HĐLĐ với lao động nữ vì lý do "
                    "kết hôn, mang thai, nghỉ thai sản hoặc nuôi con dưới 12 tháng tuổi."
                ),
            )
        )

    return {
        "violations": violations,
        "checked_rules": checked_rules,
        "is_compliant": len(violations) == 0,
    }


_PROBATION_CONTRACT_RE = re.compile(r"(?:hợp đồng|th[oỏ][aả] thuận)\s+(?:lao động\s+)?\(?thử việc")
_PERCENT_OF_SALARY_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*%\s*(?:của\s*)?(?:mức\s*)?(?:tiền\s*)?lương"
)
_OTHER_PAY_RE = re.compile(
    r"bảo hiểm|bhxh|bhyt|bhtn|thưởng|phụ cấp|trợ cấp|làm thêm|tăng ca|ngoài giờ|ngừng việc"
    r"|phạt|trừ|tạm ứng|ứng trước|đợt|công đoàn|bồi thường"
)
_JOB_LEVEL_KEYWORDS = (
    (
        "enterprise_manager",
        ("giám đốc", "quản lý doanh nghiệp", "người quản lý", "chủ tịch hđqt", "thành viên hđqt",
         "luật doanh nghiệp", "ldn 2020"),
    ),
    ("vocational_tech", ("trung cấp", "công nhân kỹ thuật", "nhân viên nghiệp vụ")),
    ("other", ("đối với công việc khác", "lao động phổ thông", "tạp vụ", "bảo vệ", "giản đơn")),
)
# A keyword counts only in a sentence stating the signer's job, not anywhere in the clause
_JOB_SENTENCE_RE = re.compile(r"thử việc|chức danh|chức vụ|vị trí|công việc\s*:")
# Managers who are not the signer: "sự quản lý của Ban Giám đốc", "do Giám đốc đánh giá"
_OTHER_MANAGER_RE = re.compile(
    r"(?<!thành viên )ban (?:tổng )?giám đốc"
    r"|(?:\b(?:do|bởi|báo cáo|trợ lý|thư ký)|(?:quyết định|đánh giá|chỉ đạo|điều hành|quản lý|giám sát"
    r"|phân công|yêu cầu|phê duyệt|đồng ý|ý kiến|chấp thuận)[^,;\n]{0,20}? của)"
    r"\s+(?:\w+\s+){0,4}?(?:giám đốc|người quản lý)"
)


def _find_job_level(lower: str) -> str | None:
    sentences = re.split(r"[;\n]|\.(?!\d)", lower)
    jobs = "\n".join(s for s in sentences if _JOB_SENTENCE_RE.search(s))
    jobs = _OTHER_MANAGER_RE.sub(" ", jobs)
    for level, keywords in _JOB_LEVEL_KEYWORDS:
        if any(kw in jobs for kw in keywords):
            return level
    return None


def _find_days(prefix: str, lower: str) -> int | None:
    """Duration after prefix, in days. "ngày 04 tháng 01" is a date, not a duration."""
    for unit, factor in (("ngày", 1), ("tháng", 30)):
        match = re.search(rf"{prefix}(?<!\d)(?<!ngày )(\d+)\s*{unit}", lower)
        if match:
            return int(match.group(1)) * factor
    return None


def extract_and_check_clause(
    clause_text: str,
    contract_type: str = "labor_contract",
    contract_context: str = "",
) -> dict[str, Any]:
    """Extract numeric and legal facts from Vietnamese clause text and run check_labor_rules.

    contract_context is the contract's name and job title line (see extract_contract_context).
    """
    lower = clause_text.lower()

    explicit_civil = any(
        kw in lower
        for kw in ("bộ luật dân sự", "blds", "hợp đồng dân sự", "điều 418", "dân sự")
    )
    explicit_commercial = any(
        kw in lower
        for kw in (
            "thương mại",
            "b2b",
            "ltm 2005",
            "điều 301",
            "gia công",
            "mua bán hàng hóa",
        )
    )
    is_service_context = contract_type == "service_contract" or explicit_commercial or any(
        kw in lower for kw in ("hợp đồng dịch vụ", "cung ứng dịch vụ", "freelance")
    )
    is_commercial_contract = (
        not explicit_civil
        and (explicit_commercial or contract_type == "service_contract")
    )

    # 1. Probation duration, job level, repeated probation, and probation salary
    probation_days: int | None = None
    job_level = "college_plus"
    repeated_probation = False
    probation_salary_percent: float | None = None

    probation_contract = bool(_PROBATION_CONTRACT_RE.match(contract_context.lower()))
    if "thử việc" in lower or probation_contract:
        job_level = (
            _find_job_level(lower) or _find_job_level(contract_context.lower()) or "college_plus"
        )

        if re.search(
            r"(?:gia hạn(?:\s*thời gian)?\s*thử việc|thử việc\s*lần\s*(?:2|hai|thứ\s*hai)|thử việc\s*lại|kéo dài\s*thời gian\s*thử việc)",
            lower,
        ):
            repeated_probation = True

        probation_days = _find_days(r"thử việc[^.\n]{0,120}?", lower)
        if probation_days is None and probation_contract:
            probation_days = _find_days(r"thời hạn (?:của )?hợp đồng[^.\n]{0,60}?", lower)

        if "thử việc" in lower:
            m_sal = re.search(
                r"(?:lương|hưởng|bằng|trả|nhận)[^.\n]{0,120}?(\d+(?:[.,]\d+)?)\s*%",
                lower,
            ) or _PERCENT_OF_SALARY_RE.search(lower)
        else:
            # The clause does not say "thử việc" itself, so skip lines about bonus, insurance...
            pay_lines = [ln for ln in lower.split("\n") if not _OTHER_PAY_RE.search(ln)]
            m_sal = _PERCENT_OF_SALARY_RE.search("\n".join(pay_lines))
        if m_sal:
            probation_salary_percent = float(m_sal.group(1).replace(",", "."))

    # 2. Normal working hours & Overtime
    is_special_industry = any(
        kw in lower
        for kw in (
            "dệt may",
            "da giày",
            "điện tử",
            "thủy sản",
            "nông lâm thủy sản",
            "ngành nghề đặc thù",
            "đặc thù",
            "viễn thông",
            "cấp thoát nước",
            "sản xuất điện",
        )
    )

    daily_hours: float | None = None
    weekly_hours: float | None = None
    works_all_seven_days = False
    has_ot_kw = any(kw in lower for kw in ("làm thêm", "tăng ca", "ot"))

    if not has_ot_kw:
        m_daily = re.search(
            r"(?:làm việc(?:\s*bình thường)?|thời giờ làm việc|thời gian làm việc)[^.\n]{0,80}?(\d+(?:[.,]\d+)?)\s*(?:giờ|tiếng|h)\s*(?:/|mỗi\s*|trong\s*0?1\s*)ngày",
            lower,
        )
        if m_daily:
            daily_hours = float(m_daily.group(1).replace(",", "."))
        m_weekly = re.search(
            r"(\d+(?:[.,]\d+)?)\s*(?:giờ|tiếng|h)\s*(?:/|mỗi\s*|trong\s*0?1\s*)tuần",
            lower,
        )
        if m_weekly:
            weekly_hours = float(m_weekly.group(1).replace(",", "."))

    # Continuous 7-day working schedule without a weekly rest day (Điều 111 & Điều 105)
    has_weekly_rest_exception = any(
        ok in lower
        for ok in (
            "nghỉ luân phiên",
            "nghỉ bù",
            "nghỉ 1 ngày",
            "nghỉ 01 ngày",
            "nghỉ một ngày",
            "nghỉ hằng tuần",
            "nghỉ hàng tuần",
            "nghỉ chủ nhật",
            "trừ chủ nhật",
        )
    )
    if (
        not is_service_context
        and not has_weekly_rest_exception
        and (
            re.search(r"(?:thứ\s*(?:2|hai)|t2)\s*(?:đến|tới|\-|–|—)\s*(?:chủ nhật|cn)\b", lower)
            or (
                re.search(r"(?:thứ\s*(?:2|hai)|t2)\s*(?:đến|tới|\-|–|—)\s*(?:thứ\s*(?:7|bảy)|t7)\b", lower)
                and re.search(r"chủ nhật\s*[:\-–—]?\s*(?:sáng|chiều|từ|\d{1,2}\s*[hg:])", lower)
            )
        )
    ):
        works_all_seven_days = True
        if weekly_hours is None and daily_hours is not None and daily_hours >= 7.0:
            # Even if Sunday is a half-day (4h), 6*8 + 4 = 52h > 48h
            weekly_hours = round(daily_hours * 6.0 + min(daily_hours, 4.0), 1)

    # Fixed-term contract duration exceeding 36 months (Điều 20 BLLĐ 2019)
    contract_term_months: int | None = None
    if not is_service_context and "xác định thời hạn" in lower and "không xác định thời hạn" not in lower:
        m_term_m = re.search(r"(?:thời hạn|hợp đồng)[^.\n]{0,60}?(\d+)\s*tháng", lower)
        m_term_y = re.search(r"(?:thời hạn|hợp đồng)[^.\n]{0,60}?(\d+)\s*năm", lower)
        if m_term_m:
            contract_term_months = int(m_term_m.group(1))
        elif m_term_y:
            contract_term_months = int(m_term_y.group(1)) * 12
        else:
            # Compute span from explicit "từ ngày DD/MM/YYYY đến ngày DD/MM/YYYY"
            m_span = re.search(
                r"từ\s*ngày\s*(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})\s*đến\s*(?:hết\s*)?ngày\s*(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})",
                lower,
            )
            if m_span:
                _, m1, y1, _, m2, y2 = (int(g) for g in m_span.groups())
                span_months = (y2 - y1) * 12 + (m2 - m1)
                if span_months > 0:
                    contract_term_months = span_months

    overtime_daily_hours: float | None = None
    overtime_monthly_hours: float | None = None
    overtime_yearly_hours: float | None = None
    if has_ot_kw:
        m_ot_d = re.search(
            r"(?:làm thêm|tăng ca|ot)[^.\n]{0,100}?(\d+(?:[.,]\d+)?)\s*(?:giờ|tiếng|h)\s*(?:/|mỗi\s*|trong\s*0?1\s*)ngày",
            lower,
        )
        m_ot_m = re.search(
            r"(?:làm thêm|tăng ca|ot)[^.\n]{0,100}?(\d+(?:[.,]\d+)?)\s*(?:giờ|tiếng|h)\s*(?:/|mỗi\s*|trong\s*0?1\s*)tháng",
            lower,
        )
        m_ot_y = re.search(
            r"(?:làm thêm|tăng ca|ot)[^.\n]{0,100}?(\d+(?:[.,]\d+)?)\s*(?:giờ|tiếng|h)\s*(?:/|mỗi\s*|trong\s*(?:0?1\s*)?)năm",
            lower,
        )
        if m_ot_d:
            overtime_daily_hours = float(m_ot_d.group(1).replace(",", "."))
        if m_ot_m:
            overtime_monthly_hours = float(m_ot_m.group(1).replace(",", "."))
        if m_ot_y:
            overtime_yearly_hours = float(m_ot_y.group(1).replace(",", "."))

    # 3. Prohibited disciplinary fines / salary cuts (Điều 127)
    lawful_deduction_context = any(
        ok in lower
        for ok in (
            "không phạt tiền",
            "cấm phạt tiền",
            "bồi thường thiệt hại",
            "làm hư hỏng",
            "điều 129",
            "điều 102",
        )
    )
    has_fine_or_salary_cut = bool(
        not is_service_context
        and not lawful_deduction_context
        and re.search(
            r"(?:phạt tiền|cắt lương|cắt giảm(?:\s*\d+%?)?\s*(?:tiền\s*)?lương|trừ(?:\s*thẳng)?(?:\s*vào)?\s*(?:\d+%?)?\s*(?:tiền\s*)?lương|phạt\s*\d[\d.,]*\s*(?:đồng|vnđ|vnd|%[^.\n]{0,15}lương)|khấu trừ\s*(?:tiền\s*)?lương)",
            lower,
        )
    )

    # 4. Prohibited ID/diploma retention & deposit (Điều 17)
    negated_id_retention = any(
        ok in lower
        for ok in (
            "không giữ bản chính",
            "không giữ bản gốc",
            "không giữ giấy tờ",
            "chỉ yêu cầu bản sao",
            "chỉ nộp bản sao",
            "bản sao có chứng thực",
            "bản sao công chứng",
            "cấm giữ",
        )
    )
    holds_original_id_or_diploma = bool(
        not negated_id_retention
        and re.search(
            r"(?:giữ\s*(?:lại\s*)?(?:bản chính|bản gốc)?\s*(?:cccd|cmnd|hộ chiếu|giấy tờ tùy thân|bằng đại học|bằng tốt nghiệp|văn bằng|chứng chỉ)|nộp\s*(?:bản gốc|bản chính)\s*(?:bằng|cccd|cmnd|giấy tờ))",
            lower,
        )
    )

    negated_deposit = any(
        ok in lower
        for ok in (
            "không yêu cầu đặt cọc",
            "không thu tiền đặt cọc",
            "không đặt cọc",
            "không ký quỹ",
            "chỉ ký biên bản bàn giao",
        )
    )
    requires_deposit = bool(
        not is_service_context
        and not negated_deposit
        and re.search(
            r"(?:đặt cọc|ký quỹ|nộp tiền cọc|nộp tiền bảo đảm|thế chân)",
            lower,
        )
    )

    # 5. Termination notice & unlawful termination (Điều 35, 36)
    termination_notice_days: int | None = None
    contract_term_type = "unknown"
    notice_scope = f"{lower}\n{contract_context.lower()}"
    if (
        any(kw in lower for kw in ("báo trước", "thông báo trước", "thông báo cho nhau biết"))
        and not is_service_context
    ):
        m_notice = re.search(
            r"(?:báo trước|thông báo trước|thông báo cho nhau biết)[^.\n]{0,50}?(\d+)\s*ngày",
            lower,
        )
        if m_notice:
            termination_notice_days = int(m_notice.group(1))
        if "không xác định thời hạn" in notice_scope:
            contract_term_type = "indefinite"
        elif "dưới 12 tháng" in notice_scope or re.search(
            r"\b(?:[1-9]|10|11)\s*tháng\b", notice_scope
        ):
            contract_term_type = "under_12_months"
        elif "xác định thời hạn" in notice_scope or re.search(
            r"\b(?:12|18|24|36)\s*tháng\b", notice_scope
        ):
            contract_term_type = "12_to_36_months"

    unlawful_termination_clause = bool(
        not is_service_context
        and "thử việc" not in lower
        and re.search(
            r"(?:đơn phương chấm dứt|cho nghỉ việc|sa thải)[^.\n]{0,60}?(?:bất kỳ lúc nào|không cần lý do|không cần báo trước|ngay lập tức)",
            lower,
        )
    )

    # 6. Commercial penalty > 8% (LTM 2005 - Điều 301)
    commercial_penalty_percent: float | None = None
    if is_commercial_contract and ("phạt" in lower or "vi phạm" in lower):
        m_pen = re.search(r"phạt[^.\n]{0,60}?(\d+(?:[.,]\d+)?)\s*%", lower)
        if m_pen:
            commercial_penalty_percent = float(m_pen.group(1).replace(",", "."))

    # 7. Annual leave < 12 days (Điều 113)
    annual_leave_days: int | None = None
    if "nghỉ phép" in lower or "nghỉ hằng năm" in lower or "phép năm" in lower:
        m_leave = re.search(
            r"(?:nghỉ phép|nghỉ hằng năm|phép năm)[^.\n]{0,80}?(\d+)\s*ngày",
            lower,
        )
        if not m_leave:
            m_leave = re.search(r"(\d+)\s*ngày\s*(?:nghỉ\s*)?(?:phép|hằng năm)", lower)
        if m_leave:
            annual_leave_days = int(m_leave.group(1))

    # 8. Mandatory social insurance exclusion (Điều 168)
    excludes_mandatory_insurance = bool(
        not is_service_context
        and re.search(
            r"(?:không\s*(?:đóng|tham gia)\s*(?:bhxh|bảo hiểm xã hội|bảo hiểm bắt buộc|bảo hiểm)|tự\s*(?:lo|đóng)\s*(?:bhxh|bảo hiểm)|miễn\s*đóng\s*bhxh|(?:gộp|quy đổi)\s*(?:tiền\s*)?(?:bhxh|bảo hiểm)\s*vào\s*lương)",
            lower,
        )
    )

    # 9. Pregnant / maternity termination (Điều 137)
    terminates_pregnant_or_nursing = bool(
        not is_service_context
        and (
            re.search(
                r"(?:sa thải|chấm dứt|buộc thôi việc|cho nghỉ việc)[^.\n]{0,80}?(?:mang thai|thai sản|bầu bí|có thai|nuôi con dưới 12 tháng|kết hôn)",
                lower,
            )
            or re.search(
                r"(?:mang thai|thai sản|bầu bí|có thai|nuôi con dưới 12 tháng)[^.\n]{0,80}?(?:sa thải|chấm dứt|cho nghỉ việc)",
                lower,
            )
        )
        and not any(ok in lower for ok in ("không được sa thải", "không được đơn phương chấm dứt"))
    )

    return check_labor_rules(
        probation_days=probation_days,
        job_level=job_level,
        probation_salary_percent=probation_salary_percent,
        repeated_probation=repeated_probation,
        daily_hours=daily_hours,
        weekly_hours=weekly_hours,
        works_all_seven_days=works_all_seven_days,
        overtime_daily_hours=overtime_daily_hours,
        overtime_monthly_hours=overtime_monthly_hours,
        overtime_yearly_hours=overtime_yearly_hours,
        is_special_industry=is_special_industry,
        has_fine_or_salary_cut=has_fine_or_salary_cut,
        holds_original_id_or_diploma=holds_original_id_or_diploma,
        requires_deposit=requires_deposit,
        termination_notice_days=termination_notice_days,
        contract_term_type=contract_term_type,
        contract_term_months=contract_term_months,
        unlawful_termination_clause=unlawful_termination_clause,
        commercial_penalty_percent=commercial_penalty_percent,
        is_commercial_contract=is_commercial_contract,
        annual_leave_days=annual_leave_days,
        excludes_mandatory_insurance=excludes_mandatory_insurance,
        terminates_pregnant_or_nursing=terminates_pregnant_or_nursing,
    )
