"""Unit and integration tests for Adaptive & Corrective Agentic RAG."""

from __future__ import annotations

import pytest

from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import Clause
from vn_contractguard.rag.agentic_rag import AgenticRAG, _strip_clause_heading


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


def test_strip_clause_heading_preserves_statutory_citations() -> None:
    assert (
        _strip_clause_heading("Điều 2: Thời gian làm việc 52 giờ/tuần.")
        == "Thời gian làm việc 52 giờ/tuần."
    )
    assert (
        _strip_clause_heading("Điều 3 › 1. Quyền lợi: Điều 3: Trả lương tháng.")
        == "1. Quyền lợi: Trả lương tháng."
    )
    assert (
        _strip_clause_heading("Điều 3 › 1. Quyền lợi\nĐiều 3: Nghĩa vụ và quyền lợi")
        == "1. Quyền lợi\nNghĩa vụ và quyền lợi"
    )
    with_body_citation = _strip_clause_heading(
        "Điều 3: Thử việc\nThời gian thử việc thực hiện theo Điều 25 BLLĐ 2019."
    )
    assert "Điều 3" not in with_body_citation
    assert "Điều 25 BLLĐ 2019" in with_body_citation

    with_line2_statute = _strip_clause_heading(
        "Điều 3: Thử việc\nĐiều 25 Bộ luật Lao động 2019 quy định thời gian thử việc."
    )
    assert "Điều 25 Bộ luật Lao động 2019" in with_line2_statute

    with_line2_abbrev = _strip_clause_heading(
        "Điều 3: Thử việc\nĐiều 25 BLLĐ 2019 quy định thời gian thử việc."
    )
    assert "Điều 25 BLLĐ 2019" in with_line2_abbrev

    assert (
        _strip_clause_heading("Điều 25 BLLĐ 2019 quy định thời gian thử việc.")
        == "Điều 25 BLLĐ 2019 quy định thời gian thử việc."
    )
    assert (
        _strip_clause_heading("Điều 25 Bộ luật Lao động 2019 quy định thời gian thử việc.")
        == "Điều 25 Bộ luật Lao động 2019 quy định thời gian thử việc."
    )


@pytest.mark.asyncio
async def test_clause_heading_does_not_hijack_law_search(
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    fast_llm, _ = stub_llm_providers
    async with MCPClientWrapper() as client:
        rag = AgenticRAG(mcp_client=client, fast_llm=fast_llm)
        clause = Clause(
            clause_id="D2",
            title="Điều 2: Chế độ làm việc",
            text="Điều 2: Thời gian làm việc 52 giờ/tuần, làm việc từ thứ 2 đến chủ nhật.",
            category="working_time_leave",
        )
        res = await rag.retrieve(
            clause=clause,
            contract_type="labor_contract",
            mode="simple_rag",
        )
        assert len(res.citations) >= 1
        assert all(c.article != "Điều 2" for c in res.citations)
