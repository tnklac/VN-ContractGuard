"""Tests for behaviour specific to real (non-heuristic) LLM providers."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from vn_contractguard.agents.debate import MultiAgentDebate
from vn_contractguard.agents.specialists import LABEL_GUIDE, SpecialistDispatcher
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import Clause, ClauseFinding, LegalCitation
from vn_contractguard.rag.agentic_rag import AgenticRAG

ROOT = Path(__file__).resolve().parents[1]


class FakeLLM(BaseLLMProvider):
    """Records prompts and returns a fixed verdict in JSON mode, numbered text otherwise."""

    def __init__(self, violation_type: str, redline: str = "Câu thay thế.") -> None:
        self.verdict = {
            "violation_type": violation_type,
            "severity": "LOW",
            "confidence_score": 0.9,
            "suggested_redline": redline,
        }
        self.calls: list[tuple[str, str]] = []

    async def generate(self, prompt: str, system_prompt: str = "", json_mode: bool = False) -> str:
        self.calls.append((system_prompt, prompt))
        return json.dumps(self.verdict) if json_mode else f"Ý kiến số {len(self.calls)}"


def _dispatcher(llm: FakeLLM) -> SpecialistDispatcher:
    client = MCPClientWrapper("in_process")
    return SpecialistDispatcher(fast_llm=llm, rag=AgenticRAG(client, llm), mcp_client=client)


def _clause(text: str) -> Clause:
    return Clause(clause_id="D1", title="Điều 1", text=text, category="probation_salary")


def _finding(text: str, violation_type: str) -> ClauseFinding:
    return ClauseFinding(
        clause_id="D1",
        original_text=text,
        category="probation_salary",
        severity="MEDIUM",
        violation_type=violation_type,  # type: ignore[arg-type]
        confidence_score=0.7,
        rag_strategy_used="AGENTIC_RAG",
    )


ART_25 = LegalCitation(
    law="Bộ luật Lao động 2019",
    article="Điều 25",
    summary="Thời gian thử việc",
    content="Không quá 60 ngày đối với trình độ cao đẳng trở lên.",
)


@pytest.mark.asyncio
async def test_specialist_prompt_contains_statutory_text() -> None:
    llm = FakeLLM("SAFE")
    await _dispatcher(llm).analyze_clause(
        _clause("Thời gian thử việc là 45 ngày đối với kỹ sư trình độ đại học."),
        "employee",
        "labor_contract",
        "simple_rag",
    )
    assert "Không quá 60 ngày" in llm.calls[-1][1]


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["zero_shot", "simple_rag", "agentic_rag", "full"])
async def test_modes_share_label_guide_and_skip_regex_signals(mode: str) -> None:
    llm = FakeLLM("SAFE")
    out = await _dispatcher(llm).analyze_clause(
        _clause("Bên A tự động gia hạn hợp đồng mặc nhiên, không cần thông báo."),
        "freelancer",
        "service_contract",
        mode,  # type: ignore[arg-type]
    )
    assert LABEL_GUIDE in llm.calls[-1][1]
    assert out.finding.violation_type == "SAFE"


@pytest.mark.asyncio
async def test_debate_shares_law_and_round_two_rebuts_counsel() -> None:
    fast, judge = FakeLLM("SAFE"), FakeLLM("UNFAVORABLE")
    await MultiAgentDebate(fast, judge, max_rounds=2).run(
        _finding("Thử việc theo thỏa thuận.", "UNFAVORABLE"), "employee", "labor_contract", evidence=[ART_25]
    )
    prompts = [p for _, p in [*fast.calls, *judge.calls]]
    assert len(prompts) == 5
    assert all(ART_25.content in p for p in prompts)
    assert all("tối đa 120 từ" in p for _, p in fast.calls)
    assert "Ý kiến số 2" in fast.calls[2][1]
    assert "ILLEGAL|UNFAVORABLE|SAFE" in judge.calls[0][1]


@pytest.mark.asyncio
async def test_judge_is_not_overridden_by_regex_safe_list() -> None:
    text = "Giám đốc theo Luật Doanh nghiệp áp dụng thời gian thử việc 180 ngày, không trả lương."
    updated, _ = await MultiAgentDebate(FakeLLM("SAFE"), FakeLLM("ILLEGAL")).run(
        _finding(text, "UNFAVORABLE"), "employee", "labor_contract", evidence=[ART_25]
    )
    assert updated.violation_type == "ILLEGAL"
    assert [c.citation_key for c in updated.legal_citations] == ["BLLĐ 2019 - Điều 25"]


@pytest.mark.asyncio
async def test_rule_violation_keeps_verdict_but_uses_llm_redline() -> None:
    redline = "Thời gian thử việc là 60 ngày, hưởng 85% mức lương chính thức."
    llm = FakeLLM("ILLEGAL", redline)
    out = await _dispatcher(llm).analyze_clause(
        _clause("Thời gian thử việc của kỹ sư trình độ đại học là 90 ngày."),
        "employee",
        "labor_contract",
        "full",
    )
    assert out.finding.suggested_redline == redline

    updated, _ = await MultiAgentDebate(llm, FakeLLM("SAFE", redline)).run(
        out.finding, "employee", "labor_contract", out.rule_violations, out.evidence
    )
    assert updated.violation_type == "ILLEGAL"
    assert updated.suggested_redline == redline


@pytest.mark.asyncio
async def test_judge_overturns_rule_tool_only_with_stated_misread() -> None:
    text = "Đủ 12 tháng được nghỉ 12 ngày hằng năm; cứ đủ 05 năm được tăng thêm 01 ngày phép."
    violations = [{"citation_key": "BLLĐ 2019 - Điều 113", "message": "Nghỉ phép năm 1 ngày thấp hơn 12 ngày."}]
    judge = FakeLLM("SAFE", text)

    kept, _ = await MultiAgentDebate(FakeLLM("SAFE"), judge).run(
        _finding(text, "ILLEGAL"), "employee", "labor_contract", violations, [ART_25]
    )
    assert kept.violation_type == "ILLEGAL"

    judge.verdict["tool_error"] = "'01 ngày phép' là mức tăng thêm theo thâm niên."
    overturned, _ = await MultiAgentDebate(FakeLLM("SAFE"), judge).run(
        _finding(text, "ILLEGAL"), "employee", "labor_contract", violations, [ART_25]
    )
    assert overturned.violation_type == "SAFE"
    assert "01 ngày phép" in overturned.debate_summary.judge_verdict


@pytest.mark.asyncio
async def test_judge_explanation_is_kept_when_it_confirms_the_rule_tool() -> None:
    violations = [{"citation_key": "BLLĐ 2019 - Điều 25", "message": "Thử việc 90 ngày vượt mức tối đa 60 ngày."}]
    finding = _finding("Thử việc 90 ngày.", "ILLEGAL").model_copy(update={"legal_citations": [ART_25]})
    judge = FakeLLM("ILLEGAL")
    judge.verdict["judge_verdict"] = "Thông lệ thị trường không thay được giới hạn 60 ngày."
    updated, _ = await MultiAgentDebate(FakeLLM("SAFE"), judge).run(
        finding, "employee", "labor_contract", violations, [ART_25]
    )
    assert updated.debate_summary.judge_verdict == judge.verdict["judge_verdict"]

    # A verdict that contradicts the final label must not be shown as the reason for it
    judge.verdict.update(violation_type="SAFE", judge_verdict="Điều khoản ổn.")
    updated, _ = await MultiAgentDebate(FakeLLM("SAFE"), judge).run(
        finding, "employee", "labor_contract", violations, [ART_25]
    )
    assert updated.violation_type == "ILLEGAL"
    assert violations[0]["message"] in updated.debate_summary.judge_verdict


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("chosen", "label", "keys"),
    [
        (["BLLĐ 2019 - Điều 127"], "ILLEGAL", ["BLLĐ 2019 - Điều 127"]),  # not among retrieved evidence
        (["BLLĐ 2019 - Điều 999"], "UNFAVORABLE", []),  # invented article
        ([], "UNFAVORABLE", []),
        ([ART_25.citation_key] * 2, "ILLEGAL", [ART_25.citation_key]),
    ],
)
async def test_judge_picks_citations_from_the_law_store_only(
    chosen: list[str], label: str, keys: list[str]
) -> None:
    judge = FakeLLM("ILLEGAL")
    judge.verdict["citations"] = chosen
    updated, _ = await MultiAgentDebate(
        FakeLLM("SAFE"), judge, mcp_client=MCPClientWrapper("in_process")
    ).run(
        _finding("Đi muộn bị trừ lương.", "ILLEGAL").model_copy(update={"legal_citations": [ART_25]}),
        "employee",
        "labor_contract",
        evidence=[ART_25],
    )
    assert "BLLĐ 2019 - Điều 127" in judge.calls[0][1]
    assert updated.violation_type == label
    assert [c.citation_key for c in updated.legal_citations] == keys


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "response",
    [
        '{"violation_type": "ILLEGAL"}',
        '{"violation_type": "ILLEGAL", "citations": null}',
        '{"violation_type": "ILLEGAL", "citations": "BLLĐ 2019 - Điều 25"}',
        '{"violation_type": "ILLEGAL", "citations": {"article": "Điều 25"}}',
        "bad json",
    ],
)
async def test_judge_cannot_inherit_unselected_citations(response: str) -> None:
    judge = FakeLLM("ILLEGAL")
    judge.generate = AsyncMock(return_value=response)
    finding = _finding("Thử việc theo thỏa thuận.", "ILLEGAL")
    finding.legal_citations = [ART_25]
    updated, _ = await MultiAgentDebate(
        FakeLLM("SAFE"), judge, mcp_client=MCPClientWrapper("in_process")
    ).run(finding, "employee", "labor_contract", evidence=[ART_25])

    assert updated.violation_type == "UNFAVORABLE"
    assert updated.severity == "MEDIUM"
    assert updated.confidence_score <= 0.72
    assert updated.legal_citations == []
    assert "sai định dạng" in updated.debate_summary.judge_verdict


@pytest.mark.asyncio
async def test_missing_citations_cannot_promote_web_search_result() -> None:
    web = LegalCitation(
        law="Web Update", article="Thông tin trực tuyến", summary="Kết quả tìm kiếm", score=0.01
    )
    updated, _ = await MultiAgentDebate(
        FakeLLM("SAFE"), FakeLLM("ILLEGAL"), mcp_client=MCPClientWrapper("in_process")
    ).run(
        _finding("Đi muộn bị trừ lương.", "UNFAVORABLE"),
        "employee",
        "labor_contract",
        evidence=[web],
    )
    assert updated.violation_type == "UNFAVORABLE"
    assert updated.legal_citations == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "catalog",
    [{"results": []}, {"error": "offline"}, {"results": None}, {"results": [{}]}],
)
async def test_unavailable_catalog_cannot_promote_rag_evidence(catalog: dict) -> None:
    client = MCPClientWrapper("in_process")
    client.call_tool = AsyncMock(return_value=catalog)
    judge = FakeLLM("ILLEGAL")
    judge.verdict["citations"] = [ART_25.citation_key]
    updated, _ = await MultiAgentDebate(FakeLLM("SAFE"), judge, mcp_client=client).run(
        _finding("Thử việc theo thỏa thuận.", "UNFAVORABLE"),
        "employee",
        "labor_contract",
        evidence=[ART_25],
    )

    assert updated.violation_type == "UNFAVORABLE"
    assert updated.confidence_score == 0.72
    assert updated.legal_citations == []
    assert "không khả dụng" in updated.debate_summary.judge_verdict


@pytest.mark.asyncio
@pytest.mark.parametrize("label", ["SAFE", "UNFAVORABLE"])
async def test_non_illegal_verdict_clears_selected_citations(label: str) -> None:
    judge = FakeLLM(label)
    judge.verdict["citations"] = [ART_25.citation_key]
    updated, _ = await MultiAgentDebate(
        FakeLLM("SAFE"), judge, mcp_client=MCPClientWrapper("in_process")
    ).run(_finding("Thử việc theo thỏa thuận.", "ILLEGAL"), "employee", "labor_contract")
    assert updated.violation_type == label
    assert updated.legal_citations == []


@pytest.mark.asyncio
async def test_rule_citation_does_not_require_judge_selection() -> None:
    finding = _finding("Thử việc 90 ngày.", "ILLEGAL")
    finding.legal_citations = [ART_25]
    client = MCPClientWrapper("in_process")
    updated, _ = await MultiAgentDebate(
        FakeLLM("SAFE"), FakeLLM("ILLEGAL"), mcp_client=client
    ).run(
        finding, "employee", "labor_contract",
        rule_violations=[{"citation_key": ART_25.citation_key, "message": "Thử việc quá hạn."}],
    )
    assert updated.violation_type == "ILLEGAL"
    assert updated.legal_citations == [ART_25]
    assert client.mcp_calls_total == 0


def test_law_store_covers_every_expected_citation() -> None:
    laws = [
        item
        for path in (ROOT / "data" / "laws").glob("*.json")
        for item in json.loads(path.read_text(encoding="utf-8"))
    ]
    available = {f"{item['law_short']} - {item['article']}" for item in laws}
    samples = json.loads((ROOT / "eval" / "dataset_200.json").read_text(encoding="utf-8"))
    assert {c for s in samples for c in s["expected_citations"]} <= available
