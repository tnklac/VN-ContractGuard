"""Tests for SessionMemory, FollowUpAgent, and Typer CLI."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from vn_contractguard.cli import app as cli_app
from vn_contractguard.config import Settings
from vn_contractguard.pipeline import ContractGuardPipeline


@pytest.mark.asyncio
async def test_session_memory_and_followup_qa(
    offline_settings: Settings,
    sample_labor_contract_text: str,
) -> None:
    async with ContractGuardPipeline(settings=offline_settings) as pipeline:
        # Before audit, followup handles empty state gracefully
        empty_ans = await pipeline.ask_followup("Hợp đồng này có hợp lệ không?")
        assert len(empty_ans) > 5

        report = await pipeline.audit_text(
            sample_labor_contract_text,
            user_role="employee",
            contract_type="auto",
            mode="full",
        )
        assert report.illegal_count >= 1

        ans = await pipeline.ask_followup("Điều khoản nào vi phạm pháp luật?")
        assert len(ans) > 10
        assert len(pipeline.memory.history) == 1


def test_cli_mcp_info_and_audit(
    tmp_path: Path,
    sample_labor_contract_text: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "heuristic")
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
