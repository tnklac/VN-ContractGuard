"""End-to-end tests for ContractGuardPipeline across file formats and ablation modes."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document as DocxDocument

from vn_contractguard.config import Settings
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.pipeline import ContractGuardPipeline


@pytest.mark.asyncio
async def test_e2e_audit_docx_file(
    tmp_path: Path,
    test_settings: Settings,
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
    sample_service_contract_text: str,
) -> None:
    _ = stub_llm_providers
    docx_path = tmp_path / "service_contract.docx"
    doc = DocxDocument()
    for line in sample_service_contract_text.splitlines():
        if line.strip():
            doc.add_paragraph(line)
    doc.save(str(docx_path))

    async with ContractGuardPipeline(settings=test_settings) as pipeline:
        report = await pipeline.audit_file(
            docx_path,
            user_role="freelancer",
            contract_type="auto",
            mode="full",
        )
        assert report.contract_type == "service_contract"
        assert report.illegal_count >= 1
        assert report.unfavorable_count >= 1
        assert report.overall_risk == "HIGH"


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["zero_shot", "simple_rag", "agentic_rag", "full"])
async def test_e2e_audit_clause_all_4_modes(
    test_settings: Settings,
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
    mode: str,
) -> None:
    _ = stub_llm_providers
    async with ContractGuardPipeline(settings=test_settings) as pipeline:
        finding = await pipeline.audit_clause(
            clause_text="Công ty giữ bằng gốc đại học làm tin trong năm đầu tiên.",
            clause_id="Điều 2",
            user_role="employee",
            contract_type="labor_contract",
            mode=mode,  # type: ignore[arg-type]
        )
        assert finding.violation_type in {"ILLEGAL", "UNFAVORABLE", "SAFE"}
        if mode == "full":
            assert finding.violation_type == "ILLEGAL"
            assert any(c.citation_key == "BLLĐ 2019 - Điều 17" for c in finding.legal_citations)
