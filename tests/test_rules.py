"""Unit tests for deterministic statutory rules and tricky lawful edge cases."""

from __future__ import annotations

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
