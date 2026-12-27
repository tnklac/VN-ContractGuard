"""Tests for Multi-Agent Debate, Citation Guardrail, and LangGraph StateGraph."""

from __future__ import annotations

import pytest

from vn_contractguard.agents.debate import MultiAgentDebate
from vn_contractguard.agents.graph import ContractAuditGraph
from vn_contractguard.config import Settings
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import ClauseFinding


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
    client = MCPClientWrapper("in_process")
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
