"""FastMCP server exposing Vietnamese legal tools, checklists, and audit prompts."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import httpx

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # pragma: no cover - fallback for mcp 1.x
    from mcp.server.fastmcp import FastMCP

from vn_contractguard.mcp_server.law_store import LawStore
from vn_contractguard.mcp_server.rules import check_labor_rules as _check_labor_rules
from vn_contractguard.mcp_server.rules import extract_and_check_clause

logger = logging.getLogger(__name__)
mcp = FastMCP("vn-contractguard-legal")
_LAW_STORE = LawStore()


@mcp.tool()
def search_law_db(
    query: str,
    law_name: str = "all",
    top_k: int = 4,
) -> dict[str, Any]:
    """Search Vietnamese statutory articles (BLLĐ 2019, BLDS 2015, LTM 2005, Nghị định)."""
    results = _LAW_STORE.search(query=query, law_name=law_name, top_k=top_k)
    return {"results": results, "query": query}


@mcp.tool()
def web_search_legal_update(query: str, top_k: int = 3) -> dict[str, Any]:
    """Search recent Vietnamese legal updates via Tavily API if configured, else offline legal_updates.json."""
    tavily_key = os.getenv("TAVILY_API_KEY", "").strip()
    if tavily_key:
        try:
            resp = httpx.post(
                "https://api.tavily.com/search",
                json={"api_key": tavily_key, "query": query, "max_results": top_k},
                timeout=15.0,
            )
            resp.raise_for_status()
            items = resp.json().get("results", [])
            results = [
                {
                    "law": item.get("title", "Cập nhật pháp luật"),
                    "law_short": "Web Update",
                    "article": "Thông tin trực tuyến",
                    "title": item.get("title", ""),
                    "content": item.get("content", ""),
                    "score": float(item.get("score", 0.75)),
                    "url": item.get("url", ""),
                }
                for item in items
            ]
            return {"results": results, "query": query, "source": "tavily"}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Tavily web search failed, falling back to offline store: %s", exc)

    results = _LAW_STORE.search_updates(query=query, top_k=top_k)
    return {"results": results, "query": query, "source": "offline_legal_updates"}


@mcp.tool()
def check_labor_rules(
    probation_days: int | None = None,
    job_level: str = "college_plus",
    probation_salary_percent: float | None = None,
    repeated_probation: bool = False,
    daily_hours: float | None = None,
    weekly_hours: float | None = None,
    overtime_daily_hours: float | None = None,
    overtime_monthly_hours: float | None = None,
    overtime_yearly_hours: float | None = None,
    is_special_industry: bool = False,
    has_fine_or_salary_cut: bool = False,
    holds_original_id_or_diploma: bool = False,
    requires_deposit: bool = False,
    termination_notice_days: int | None = None,
    contract_term_type: str = "unknown",
    unlawful_termination_clause: bool = False,
    commercial_penalty_percent: float | None = None,
    is_commercial_contract: bool = False,
    annual_leave_days: int | None = None,
    excludes_mandatory_insurance: bool = False,
    terminates_pregnant_or_nursing: bool = False,
    clause_text: str | None = None,
    contract_type: str = "labor_contract",
    contract_context: str = "",
) -> dict[str, Any]:
    """Check deterministic statutory thresholds under BLLĐ 2019 and LTM 2005."""
    if clause_text is not None:
        return extract_and_check_clause(
            clause_text=clause_text,
            contract_type=contract_type,
            contract_context=contract_context,
        )
    return _check_labor_rules(
        probation_days=probation_days,
        job_level=job_level,
        probation_salary_percent=probation_salary_percent,
        repeated_probation=repeated_probation,
        daily_hours=daily_hours,
        weekly_hours=weekly_hours,
        overtime_daily_hours=overtime_daily_hours,
        overtime_monthly_hours=overtime_monthly_hours,
        overtime_yearly_hours=overtime_yearly_hours,
        is_special_industry=is_special_industry,
        has_fine_or_salary_cut=has_fine_or_salary_cut,
        holds_original_id_or_diploma=holds_original_id_or_diploma,
        requires_deposit=requires_deposit,
        termination_notice_days=termination_notice_days,
        contract_term_type=contract_term_type,
        unlawful_termination_clause=unlawful_termination_clause,
        commercial_penalty_percent=commercial_penalty_percent,
        is_commercial_contract=is_commercial_contract,
        annual_leave_days=annual_leave_days,
        excludes_mandatory_insurance=excludes_mandatory_insurance,
        terminates_pregnant_or_nursing=terminates_pregnant_or_nursing,
    )


@mcp.tool()
def export_review_report(
    report_json: str,
    output_path: str,
    fmt: str = "markdown",
) -> dict[str, Any]:
    """Export an AuditReport JSON string to a .md or .json file."""
    data = json.loads(report_json)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    if fmt.lower() == "json":
        out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        lines = [
            "# Báo cáo Rà soát Rủi ro Hợp đồng — VN-ContractGuard",
            "",
            f"- **Loại hợp đồng:** `{data.get('contract_type', 'unknown')}`",
            f"- **Vai trò người dùng:** `{data.get('user_role', 'unknown')}`",
            f"- **Điểm an toàn:** **{data.get('safety_score', 0)}/100**",
            f"- **Mức rủi ro tổng thể:** `{data.get('overall_risk', 'LOW')}`",
            f"- **Vi phạm pháp luật (ILLEGAL):** {data.get('illegal_count', 0)}",
            f"- **Bất lợi thương mại (UNFAVORABLE):** {data.get('unfavorable_count', 0)}",
            f"- **An toàn (SAFE):** {data.get('safe_count', 0)}",
            "",
            "## Chi tiết điều khoản",
        ]
        for finding in data.get("findings", []):
            lines.append(
                f"### [{finding.get('violation_type')}] {finding.get('clause_id')} "
                f"({finding.get('severity')})"
            )
            lines.append(f"- **Nội dung:** {finding.get('original_text', '')}")
            cites = [
                f"{c.get('law_short') or c.get('law')} - {c.get('article')}"
                for c in finding.get("legal_citations", [])
            ]
            if cites:
                lines.append(f"- **Căn cứ pháp lý:** {', '.join(cites)}")
            if finding.get("suggested_redline"):
                lines.append(f"- **Đề xuất sửa đổi:** {finding.get('suggested_redline')}")
            lines.append("")
        out.write_text("\n".join(lines), encoding="utf-8")

    return {"status": "exported", "output_path": str(out), "format": fmt}


@mcp.resource("law://checklists/labor_contract")
def checklist_labor_contract() -> str:
    """Mandatory clauses checklist for Vietnamese labor contracts (Điều 21 BLLĐ 2019)."""
    return json.dumps(
        {
            "law": "BLLĐ 2019 - Điều 21",
            "mandatory_clauses": [
                "Thông tin người sử dụng lao động và người lao động",
                "Công việc và địa điểm làm việc",
                "Thời hạn hợp đồng lao động",
                "Mức lương, hình thức trả lương, thời hạn trả lương, phụ cấp",
                "Chế độ nâng bậc, nâng lương",
                "Thời giờ làm việc, thời giờ nghỉ ngơi",
                "Trang bị bảo hộ lao động",
                "Bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
                "Đào tạo, bồi dưỡng, nâng cao trình độ kỹ năng nghề",
            ],
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.resource("law://checklists/service_contract")
def checklist_service_contract() -> str:
    """Mandatory clauses checklist for Vietnamese service / freelance contracts (BLDS 2015)."""
    return json.dumps(
        {
            "law": "BLDS 2015 - Điều 398, 513-520 & LTM 2005",
            "mandatory_clauses": [
                "Đối tượng dịch vụ và phạm vi công việc (SOW)",
                "Tiêu chuẩn nghiệm thu và bàn giao sản phẩm",
                "Thù lao dịch vụ, phương thức và thời hạn thanh toán",
                "Quyền sở hữu trí tuệ đối với sản phẩm bàn giao",
                "Bảo mật thông tin (NDA) có thời hạn hợp lý",
                "Phạt vi phạm hợp đồng (không quá 8% nếu là hợp đồng thương mại)",
                "Điều kiện đơn phương chấm dứt hợp đồng và báo trước hợp lý",
            ],
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.resource("law://templates/redline_clauses")
def template_redline_clauses() -> str:
    """Standard compliant redline templates for common risky Vietnamese contract clauses."""
    return json.dumps(
        {
            "probation_salary": "Tiền lương trong thời gian thử việc bằng ít nhất 85% mức lương chính thức của công việc đó (Điều 26 BLLĐ 2019).",
            "id_retention": "Người sử dụng lao động chỉ đối chiếu bản sao chứng thực giấy tờ tùy thân và văn bằng, không giữ bản chính và không yêu cầu đặt cọc (Điều 17 BLLĐ 2019).",
            "disciplinary_fine": "Mọi hành vi vi phạm kỷ luật được xử lý theo các hình thức tại Điều 124 BLLĐ 2019, không áp dụng phạt tiền hoặc cắt lương.",
            "commercial_penalty": "Mức phạt vi phạm hợp đồng không vượt quá 8% giá trị phần nghĩa vụ hợp đồng bị vi phạm (Điều 301 LTM 2005).",
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.prompt()
def prompt_clause_audit(clause_text: str, user_role: str = "employee") -> str:
    """Prompt template for auditing a Vietnamese contract clause."""
    return (
        f"Bạn là chuyên gia pháp lý hợp đồng Việt Nam đang bảo vệ quyền lợi cho '{user_role}'.\n"
        f"Hãy rà soát điều khoản sau theo BLLĐ 2019, BLDS 2015, và LTM 2005:\n\n"
        f"{clause_text}\n\n"
        "Trả về đánh giá: ILLEGAL / UNFAVORABLE / SAFE, kèm điều luật cụ thể và đề xuất sửa đổi."
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
