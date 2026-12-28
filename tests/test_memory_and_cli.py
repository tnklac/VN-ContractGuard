"""Tests for SessionMemory, FollowUpAgent, and Typer CLI."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from vn_contractguard.cli import app as cli_app
from vn_contractguard.config import Settings
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.pipeline import ContractGuardPipeline


@pytest.mark.asyncio
async def test_session_memory_and_followup_qa(
    test_settings: Settings,
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
    sample_labor_contract_text: str,
) -> None:
    _ = stub_llm_providers
    async with ContractGuardPipeline(settings=test_settings) as pipeline:
        before = await pipeline.ask_followup("Điều khoản nào sai luật?")
        assert "Chưa có báo cáo" in before

        await pipeline.audit_text(
            sample_labor_contract_text,
            user_role="employee",
            contract_type="auto",
            mode="full",
        )
        assert pipeline.memory.report is not None

        ans = await pipeline.ask_followup("Điều 2 thử việc có vấn đề gì?")
        assert len(ans) > 10
        assert len(pipeline.memory.history) == 1


def test_cli_mcp_info_and_audit(
    tmp_path: Path,
    sample_labor_contract_text: str,
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    _ = stub_llm_providers
    runner = CliRunner()

    info_res = runner.invoke(cli_app, ["mcp-info"])
    assert info_res.exit_code == 0
    assert "search_law_db" in info_res.stdout

    contract_file = tmp_path / "sample_labor.txt"
    contract_file.write_text(sample_labor_contract_text, encoding="utf-8")
    out_md = tmp_path / "report.md"

    audit_res = runner.invoke(
        cli_app,
        [
            "audit",
            str(contract_file),
            "--role",
            "employee",
            "--contract-type",
            "auto",
            "--mode",
            "full",
            "--output",
            str(out_md),
        ],
    )
    assert audit_res.exit_code == 0
    assert out_md.exists()
    md_text = out_md.read_text(encoding="utf-8")
    assert "VN-ContractGuard" in md_text
