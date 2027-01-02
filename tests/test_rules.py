"""Unit tests for deterministic statutory rules and tricky lawful edge cases."""

from __future__ import annotations

import pytest

from vn_contractguard.mcp_server.rules import check_labor_rules, extract_and_check_clause


def test_check_labor_rules_direct_violations() -> None:
    res = check_labor_rules(
        probation_days=90,
        job_level="college_plus",
        probation_salary_percent=75.0,
        daily_hours=10.0,
        overtime_daily_hours=6.0,
        has_fine_or_salary_cut=True,
        holds_original_id_or_diploma=True,
        annual_leave_days=8,
        excludes_mandatory_insurance=True,
        terminates_pregnant_or_nursing=True,
    )
    assert res["is_compliant"] is False
    articles = {v["citation_key"] for v in res["violations"]}
    assert "BLLĐ 2019 - Điều 25" in articles
    assert "BLLĐ 2019 - Điều 26" in articles
    assert "BLLĐ 2019 - Điều 105" in articles
    assert "BLLĐ 2019 - Điều 107" in articles
    assert "BLLĐ 2019 - Điều 127" in articles
    assert "BLLĐ 2019 - Điều 17" in articles
    assert "BLLĐ 2019 - Điều 113" in articles
    assert "BLLĐ 2019 - Điều 168" in articles
    assert "BLLĐ 2019 - Điều 137" in articles


def test_check_labor_rules_tricky_lawful_edge_cases() -> None:
    # 180-day probation for enterprise manager + 85% salary + 8h/48h + 12d leave + 45d notice
    res = check_labor_rules(
        probation_days=180,
        job_level="enterprise_manager",
        probation_salary_percent=85.0,
        daily_hours=8.0,
        weekly_hours=48.0,
        overtime_daily_hours=4.0,
        overtime_monthly_hours=40.0,
        overtime_yearly_hours=200.0,
        termination_notice_days=45,
        contract_term_type="indefinite",
        annual_leave_days=12,
    )
    assert res["is_compliant"] is True
    assert res["violations"] == []


def test_check_labor_rules_commercial_penalty_8_percent_vs_over() -> None:
    ok = check_labor_rules(commercial_penalty_percent=8.0, is_commercial_contract=True)
    assert ok["is_compliant"] is True

    bad = check_labor_rules(commercial_penalty_percent=15.0, is_commercial_contract=True)
    assert bad["is_compliant"] is False
    assert bad["violations"][0]["citation_key"] == "LTM 2005 - Điều 301"


def test_extract_and_check_clause_illegal_cases() -> None:
    r1 = extract_and_check_clause(
        "Thời gian thử việc vị trí kỹ sư (đại học) là 90 ngày, lương 70% lương chính thức.",
        contract_type="labor_contract",
    )
    assert r1["is_compliant"] is False
    keys = {v["citation_key"] for v in r1["violations"]}
    assert "BLLĐ 2019 - Điều 25" in keys
    assert "BLLĐ 2019 - Điều 26" in keys

    r2 = extract_and_check_clause(
        "Công ty giữ bản chính bằng đại học và phạt tiền 200.000 đồng nếu đi trễ.",
        contract_type="labor_contract",
    )
    assert r2["is_compliant"] is False
    keys2 = {v["citation_key"] for v in r2["violations"]}
    assert "BLLĐ 2019 - Điều 17" in keys2
    assert "BLLĐ 2019 - Điều 127" in keys2


def test_extract_and_check_clause_tricky_safe_cases() -> None:
    # 180d probation for Giám đốc
    s1 = extract_and_check_clause(
        "Thời gian thử việc đối với chức danh Giám đốc Điều hành (Người quản lý doanh nghiệp) là 180 ngày.",
        contract_type="labor_contract",
    )
    assert s1["is_compliant"] is True

    # 85% probation salary
    s2 = extract_and_check_clause(
        "Trong 60 ngày thử việc, Người lao động hưởng đúng 85% mức lương chính thức.",
        contract_type="labor_contract",
    )
    assert s2["is_compliant"] is True

    # 8% commercial penalty
    s3 = extract_and_check_clause(
        "Trong hợp đồng dịch vụ thương mại B2B, mức phạt vi phạm đúng bằng 8% giá trị phần nghĩa vụ bị vi phạm.",
        contract_type="service_contract",
    )
    assert s3["is_compliant"] is True

    # Certified copy (bản sao) should NOT trigger holding original ID
    s4 = extract_and_check_clause(
        "Người lao động nộp 01 bản sao có chứng thực CCCD và bằng đại học (không giữ bản chính).",
        contract_type="labor_contract",
    )
    assert s4["is_compliant"] is True


def test_messages_do_not_expose_internal_codes() -> None:
    res = check_labor_rules(
        probation_days=90,
        job_level="college_plus",
        termination_notice_days=5,
        contract_term_type="12_to_36_months",
    )
    assert len(res["violations"]) == 2
    assert not any("_" in v["message"] for v in res["violations"])


def _rule_ids(text: str, context: str = "") -> set[str]:
    result = extract_and_check_clause(text, contract_context=context)
    return {v["rule_id"] for v in result["violations"]}


@pytest.mark.parametrize(
    "extra",
    [
        "Làm việc dưới sự quản lý, điều hành của Ban Giám đốc.",
        "Kết quả thử việc do Giám đốc quyết định.",
        "Nhân viên thử việc theo đánh giá của người quản lý trực tiếp.",
        "Vị trí này báo cáo trực tiếp cho Tổng Giám đốc.",
    ],
)
def test_manager_who_is_not_the_signer_does_not_raise_the_limit(extra: str) -> None:
    text = f"Thời gian thử việc: 90 ngày.\nChức danh: Kỹ sư phần mềm.\n{extra}"
    assert _rule_ids(text) == {"PROBATION_DURATION_EXCEEDED"}


def test_signer_who_is_a_manager_keeps_the_180_day_limit() -> None:
    assert not _rule_ids("Chức danh: Giám đốc Tài chính.\nThời gian thử việc: 180 ngày.")
    assert not _rule_ids("Thời gian thử việc của Giám đốc Kinh doanh là 180 ngày.")
    assert _rule_ids("Vị trí Trợ lý Giám đốc, thời gian thử việc 90 ngày.")


def test_generic_duties_do_not_lower_the_limit() -> None:
    text = "Thử việc: 60 ngày.\nChức danh: Kế toán.\nHoàn thành các công việc khác được giao."
    assert not _rule_ids(text)


def test_calendar_date_is_not_a_probation_duration() -> None:
    assert not _rule_ids("Thử việc từ ngày 04 tháng 01 năm 2027 đến ngày 03 tháng 03 năm 2027.")
    assert _rule_ids("Thời gian thử việc 04 tháng, từ ngày 04 tháng 01 năm 2027.")


def test_probation_contract_name_applies_to_every_clause() -> None:
    context = "HỢP ĐỒNG THỬ VIỆC"
    salary = "Mức lương: 10.500.000 VND/tháng (70% mức lương theo hợp đồng lao động dự kiến)."
    assert _rule_ids(salary, context) == {"PROBATION_SALARY_BELOW_85"}
    assert _rule_ids("Thời hạn hợp đồng: 03 tháng.", context) == {"PROBATION_DURATION_EXCEEDED"}
    assert not _rule_ids(salary)
    assert not _rule_ids(salary.replace("70%", "85%"), context)
    assert not _rule_ids(salary, "HỢP ĐỒNG LAO ĐỘNG")


@pytest.mark.parametrize(
    "line",
    [
        "Bảo hiểm xã hội: người lao động đóng 8% tiền lương.",
        "Thưởng hiệu quả tối đa 20% lương tháng.",
        "Tạm ứng không quá 50% lương.",
    ],
)
def test_other_percentages_are_not_the_probation_salary(line: str) -> None:
    assert not _rule_ids(line, "HỢP ĐỒNG THỬ VIỆC")


def test_job_title_from_the_context_sets_the_limit() -> None:
    clause = "Thời gian thử việc là 90 ngày."
    assert _rule_ids(clause, "HỢP ĐỒNG LAO ĐỘNG\nChức danh: Kỹ sư phần mềm")
    assert not _rule_ids(clause, "HỢP ĐỒNG LAO ĐỘNG\nChức danh: Giám đốc Tài chính")


def test_seven_day_schedule_and_abbreviated_daily_hours() -> None:
    clause = "Thời giờ làm việc: 8h/ngày. Thứ 2 đến thứ 7: 7h00-17h00; Chủ nhật: sáng 7h00-11h00."
    ids = _rule_ids(clause)
    assert "NO_WEEKLY_REST" in ids
    assert "WORKING_HOURS_EXCEEDED" in ids

    safe_rotation = "Làm việc từ thứ 2 đến chủ nhật, mỗi tuần được nghỉ luân phiên 01 ngày."
    assert not _rule_ids(safe_rotation)


def test_fixed_term_exceeds_36_months() -> None:
    assert "FIXED_TERM_EXCEEDS_36_MONTHS" in _rule_ids(
        "Loại hợp đồng: Hợp đồng lao động xác định thời hạn 48 tháng."
    )
    assert not _rule_ids("Loại hợp đồng: Hợp đồng lao động xác định thời hạn 24 tháng.")


def test_excessive_termination_notice_uses_contract_context() -> None:
    clause = "Nếu một trong hai bên muốn chấm dứt hợp đồng trước thời hạn phải báo trước 60 ngày."
    context = "HỢP ĐỒNG LAO ĐỘNG\nLoại hợp đồng: Hợp đồng lao động xác định thời hạn 12 tháng"
    assert "EXCESSIVE_TERMINATION_NOTICE" in _rule_ids(clause, context)
    assert not _rule_ids(
        "Nếu một trong hai bên muốn chấm dứt hợp đồng trước thời hạn phải báo trước 30 ngày.",
        context,
    )
