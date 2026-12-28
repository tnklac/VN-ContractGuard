"""Unit and integration tests for Adaptive & Corrective Agentic RAG."""

from __future__ import annotations

import pytest

from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import Clause
from vn_contractguard.rag.agentic_rag import AgenticRAG


@pytest.mark.asyncio
async def test_adaptive_strategy_selection(
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    fast_llm, _ = stub_llm_providers
    rag = AgenticRAG(mcp_client=MCPClientWrapper(), fast_llm=fast_llm)

    c_admin = Clause(
        clause_id="D14",
        title="Điều 14: Hiệu lực",
        text="Hợp đồng lập thành hai bản có giá trị như nhau.",
        category="admin_general",
    )
    assert rag.select_strategy(c_admin) == "NO_RETRIEVAL"

    c_agentic = Clause(
        clause_id="D2",
        title="Điều 2: Bảo đảm",
        text="Công ty giữ bằng gốc làm tin và trừ thẳng vào lương nếu đi trễ.",
        category="termination_penalty",
    )
    assert rag.select_strategy(c_agentic) == "AGENTIC_RAG"


@pytest.mark.asyncio
async def test_agentic_rag_colloquial_rewrites_once(
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    fast_llm, _ = stub_llm_providers
    async with MCPClientWrapper() as client:
        # Force the retry path independently of the corpus ranking.
        rag = AgenticRAG(mcp_client=client, fast_llm=fast_llm, relevance_threshold=1.0)

        clause = Clause(
            clause_id="D9",
            title="Điều 9: Nghỉ việc",
            text="Nếu nhân viên tự ý nghỉ ngang không báo trước thì phải bắt đền tiền.",
            category="termination_penalty",
        )
        res = await rag.retrieve(
            clause=clause,
            contract_type="labor_contract",
            mode="agentic_rag",
        )
        assert res.strategy_used == "AGENTIC_RAG"
        assert res.retries == 1
        assert len(res.rewritten_queries) == 1
        assert len(res.citations) >= 1
        assert client.mcp_calls_total == 2


@pytest.mark.asyncio
async def test_simple_rag_single_step(
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    fast_llm, _ = stub_llm_providers
    async with MCPClientWrapper() as client:
        rag = AgenticRAG(mcp_client=client, fast_llm=fast_llm)

        clause = Clause(
            clause_id="D3",
            title="Điều 3: Thử việc",
            text="Thời gian thử việc là 60 ngày đối với trình độ đại học.",
            category="probation_salary",
        )
        res = await rag.retrieve(
            clause=clause,
            contract_type="labor_contract",
            mode="simple_rag",
        )
        assert res.retries == 0
        assert res.self_corrected is False
