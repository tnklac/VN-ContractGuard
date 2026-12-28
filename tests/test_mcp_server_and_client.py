"""Integration tests for FastMCP server & MCPClientWrapper."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from mcp.types import CONNECTION_CLOSED

from vn_contractguard.mcp_client import MCPClientWrapper, MCPError


@pytest.mark.asyncio
async def test_mcp_tools_resources_prompts(tmp_path: Path) -> None:
    async with MCPClientWrapper() as client:
        tools = await client.list_tools()
        tool_names = {t["name"] for t in tools}
        assert {
            "search_law_db",
            "web_search_legal_update",
            "check_labor_rules",
            "export_review_report",
        }.issubset(tool_names)

        resources = await client.list_resources()
        resource_uris = {r["uri"] for r in resources}
        assert {
            "law://checklists/labor_contract",
            "law://checklists/service_contract",
            "law://templates/redline_clauses",
        }.issubset(resource_uris)

        prompts = await client.list_prompts()
        assert any(p["name"] == "prompt_clause_audit" for p in prompts)

        # Tool 1: search_law_db
        law_res = await client.call_tool("search_law_db", {"query": "thời gian thử việc 60 ngày", "top_k": 3})
        assert "results" in law_res and len(law_res["results"]) >= 1

        # Tool 2: web_search_legal_update (offline fallback to legal_updates.json)
        upd_res = await client.call_tool("web_search_legal_update", {"query": "lương tối thiểu vùng"})
        assert "results" in upd_res

        # Tool 3: check_labor_rules
        rule_res = await client.call_tool("check_labor_rules", {"probation_days": 90, "job_level": "college_plus"})
        assert rule_res["is_compliant"] is False
        salary_res = await client.call_tool("check_labor_rules", {"probation_salary_percent": 70.0})
        assert salary_res["violations"][0]["citation_key"] == "BLLĐ 2019 - Điều 26"

        # Tool 4: export_review_report
        out_file = tmp_path / "out_report.json"
        exp_res = await client.call_tool(
            "export_review_report",
            {"report_json": json.dumps({"safety_score": 80}), "output_path": str(out_file), "fmt": "json"},
        )
        assert out_file.exists()
        assert exp_res.get("status") == "exported" or str(out_file) in str(exp_res)

        # Resource & Prompt
        checklist = await client.read_resource("law://checklists/labor_contract")
        assert "Điều 21" in checklist or len(checklist) > 20

        rendered = await client.get_prompt(
            "prompt_clause_audit",
            {"clause_text": "Thử việc 90 ngày", "user_role": "employee"},
        )
        assert "Thử việc 90 ngày" in rendered

        assert client.mcp_calls_total == 6
        assert client.mcp_calls_success == 6


@pytest.mark.asyncio
async def test_dead_mcp_server_raises_instead_of_returning_an_empty_result() -> None:
    class DeadSession:
        async def call_tool(self, name: str, arguments: dict) -> None:
            raise MCPError(code=CONNECTION_CLOSED, message="Connection closed")

    client = MCPClientWrapper(session=DeadSession())  # type: ignore[arg-type]
    with pytest.raises(MCPError):
        await client.call_tool("search_law_db", {"query": "thử việc"})
