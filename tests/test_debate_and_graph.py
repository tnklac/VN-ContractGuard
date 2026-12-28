"""Tests for Multi-Agent Debate, Citation Guardrail, and LangGraph StateGraph."""

from __future__ import annotations

import pytest

from vn_contractguard.agents.debate import MultiAgentDebate
from vn_contractguard.agents.graph import ContractAuditGraph
from vn_contractguard.config import Settings
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import ClauseFinding
from vn_contractguard.pipeline import ContractGuardPipeline


@pytest.mark.asyncio
async def test_debate_should_trigger_and_overturn_tricky_safe(
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    fast_llm, reasoning_llm = stub_llm_providers
    debate = MultiAgentDebate(fast_llm=fast_llm, reasoning_llm=reasoning_llm, max_rounds=2)

    safe_high = ClauseFinding(
        clause_id="D1",
        original_text="Lương 20 triệu/tháng.",
        category="probation_salary",
        severity="LOW",
        violation_type="SAFE",
        confidence_score=0.95,
        rag_strategy_used="SIMPLE_RAG",
    )
    assert debate.should_trigger(safe_high) is False

    tricky_fp = ClauseFinding(
        clause_id="D3",
        original_text="Giám đốc Điều hành (Người quản lý doanh nghiệp theo Luật Doanh nghiệp 2020) áp dụng thời gian thử việc là 180 ngày.",
        category="probation_salary",
        severity="HIGH",
        violation_type="ILLEGAL",
        confidence_score=0.75,
        rag_strategy_used="AGENTIC_RAG",
    )
    assert debate.should_trigger(tricky_fp) is True

    updated, trace = await debate.run(
        finding=tricky_fp,
        user_role="employee",
        contract_type="labor_contract",
        rule_violations=[],
    )
    assert updated.violation_type == "SAFE"
    assert updated.debate_summary is not None
    assert len(trace) >= 1


@pytest.mark.asyncio
async def test_debate_citation_guardrail_downgrades_ungrounded_illegal(
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    fast_llm, reasoning_llm = stub_llm_providers
    debate = MultiAgentDebate(fast_llm=fast_llm, reasoning_llm=reasoning_llm, max_rounds=1)

    ungrounded = ClauseFinding(
        clause_id="D9",
        original_text="Điều khoản bất lợi nhưng không có trích dẫn luật.",
        category="termination_penalty",
        severity="HIGH",
        violation_type="ILLEGAL",
        legal_citations=[],
        confidence_score=0.80,
        rag_strategy_used="SIMPLE_RAG",
    )
    updated, _ = await debate.run(
        finding=ungrounded,
        user_role="employee",
        contract_type="labor_contract",
        rule_violations=[],
    )
    assert updated.violation_type != "ILLEGAL"


@pytest.mark.asyncio
async def test_langgraph_full_run(
    test_settings: Settings,
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
    sample_labor_contract_text: str,
) -> None:
    _ = stub_llm_providers
    async with MCPClientWrapper() as client:
        graph = ContractAuditGraph(mcp_client=client, settings=test_settings)

        report, masked_text = await graph.run(
            raw_text=sample_labor_contract_text,
            user_role="employee",
            contract_type="auto",
            mode="full",
        )
        assert report.contract_type == "labor_contract"
        assert report.pii_masked_count >= 3
        assert "[EMAIL_" in masked_text or "[PHONE_" in masked_text
        assert report.illegal_count >= 2
        assert len(report.findings) == 3
        assert len(report.reasoning_trace) >= 3
        assert report.metrics.mcp_calls_total >= 1
        assert 0 <= report.safety_score <= 100


async def test_score_deducts_once_per_article(
    test_settings: Settings,
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    _ = stub_llm_providers
    bad = "Công ty giữ bản chính bằng đại học của người lao động."
    filler = "Người lao động thực hiện đúng quy định chung của công ty. " * 10
    text = f"Điều 1: Quy định\n1.1 Hồ sơ\n{bad}\n{filler}\n1.2 Giấy tờ\n{bad}\n{filler}"
    async with ContractGuardPipeline(settings=test_settings) as pipeline:
        report = await pipeline.audit_text(text, contract_type="labor_contract")
    assert report.illegal_count == 2
    missing = min(len(report.missing_mandatory_clauses), 3) * 3
    assert report.safety_score == 100 - 25 - missing
