"""Tests for behaviour specific to real (non-heuristic) LLM providers."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

from vn_contractguard.agents.debate import MultiAgentDebate
from vn_contractguard.agents.specialists import (
    _SPECIALIST_SYSTEM_PROMPTS,
    LABEL_GUIDE,
    SpecialistDispatcher,
)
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


@asynccontextmanager
async def _dispatcher(llm: FakeLLM) -> AsyncIterator[SpecialistDispatcher]:
    async with MCPClientWrapper() as client:
        yield SpecialistDispatcher(fast_llm=llm, rag=AgenticRAG(client, llm), mcp_client=client)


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
    async with _dispatcher(llm) as dispatcher:
        await dispatcher.analyze_clause(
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
    async with _dispatcher(llm) as dispatcher:
        out = await dispatcher.analyze_clause(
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
    async with _dispatcher(llm) as dispatcher:
        out = await dispatcher.analyze_clause(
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
    ],
)
async def test_judge_picks_citations_from_the_law_store_only(
    chosen: list[str], label: str, keys: list[str]
) -> None:
    judge = FakeLLM("ILLEGAL")
    judge.verdict["citations"] = chosen
    async with MCPClientWrapper() as client:
        updated, _ = await MultiAgentDebate(FakeLLM("SAFE"), judge, mcp_client=client).run(
            _finding("Đi muộn bị trừ lương.", "ILLEGAL").model_copy(update={"legal_citations": [ART_25]}),
            "employee",
            "labor_contract",
            evidence=[ART_25],
        )
    assert "BLLĐ 2019 - Điều 127" in judge.calls[0][1]
    assert updated.violation_type == label
    assert [c.citation_key for c in updated.legal_citations] == keys


def test_law_store_covers_every_expected_citation() -> None:
    laws = [
        item
        for path in (ROOT / "data" / "laws").glob("*.json")
        for item in json.loads(path.read_text(encoding="utf-8"))
    ]
    available = {f"{item['law_short']} - {item['article']}" for item in laws}
    samples = json.loads((ROOT / "eval" / "dataset_200.json").read_text(encoding="utf-8"))
    assert {c for s in samples for c in s["expected_citations"]} <= available


@pytest.mark.asyncio
async def test_each_specialist_has_its_own_instructions_only_in_full_mode() -> None:
    categories = ("probation_salary", "termination_penalty", "confidentiality_ip", "working_time_leave", "admin_general")
    llm = FakeLLM("SAFE")
    clauses = [Clause(clause_id=c, title=c, text="Hai bên thực hiện theo thỏa thuận.", category=c) for c in categories]

    async with _dispatcher(llm) as dispatcher:
        await dispatcher.analyze_all(clauses, "employee", "labor_contract", mode="full")
        prompts = [system for system, _ in llm.calls if "Chuyên môn của bạn" in system]
        assert len(set(prompts)) == len(categories)

        llm.calls.clear()
        await dispatcher.analyze_all(clauses, "employee", "labor_contract", mode="agentic_rag")
    assert not any("Chuyên môn của bạn" in system for system, _ in llm.calls)


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_tool_error", ["Không có", "None", "N/A", "Công cụ hiểu chưa đúng ngữ cảnh."])
async def test_sentinel_or_ungrounded_tool_error_cannot_overturn_rule(bad_tool_error: str) -> None:
    text = "Thời gian thử việc của kỹ sư đại học là 90 ngày."
    violations = [{"citation_key": "BLLĐ 2019 - Điều 25", "message": "Thử việc 90 ngày vượt mức tối đa 60 ngày."}]
    judge = FakeLLM("SAFE", text)
    judge.verdict["tool_error"] = bad_tool_error
    updated, _ = await MultiAgentDebate(FakeLLM("SAFE"), judge, max_rounds=2).run(
        _finding(text, "ILLEGAL").model_copy(update={"legal_citations": [ART_25]}),
        "employee",
        "labor_contract",
        violations,
        [ART_25],
    )
    assert updated.violation_type == "ILLEGAL"


@pytest.mark.asyncio
async def test_live_debate_runs_full_rounds_with_rule_violations_and_keeps_transcript() -> None:
    text = "Mức phạt tối đa 8%, mọi yêu cầu phạt 15% đều vô hiệu."
    violations = [{"citation_key": "LTM 2005 - Điều 301", "message": "Phạt 15% vượt trần 8%."}]
    fast, judge = FakeLLM("SAFE"), FakeLLM("SAFE", text)
    judge.verdict["tool_error"] = "Cụm từ 'phạt 15% đều vô hiệu' là giả định bị loại trừ, không áp dụng."

    updated, _ = await MultiAgentDebate(fast, judge, max_rounds=2).run(
        _finding(text, "ILLEGAL"),
        "employer",
        "service_contract",
        violations,
        [ART_25],
    )
    # Ran all 2 rounds (4 fast calls) instead of breaking after round 1
    assert len(fast.calls) == 4
    assert updated.debate_summary.rounds == 2
    # Judge received BOTH Round 1 and Round 2 in transcript
    assert "[Vòng 1]" in judge.calls[0][1]
    assert "[Vòng 2]" in judge.calls[0][1]
    assert "Ý kiến số 1" in judge.calls[0][1]
    assert "Ý kiến số 4" in judge.calls[0][1]
    # Employer role switches Advocate to warn employer of penalty/invalidity risk
    assert "xử phạt hành chính" in fast.calls[0][1]
    # Grounded tool_error successfully overturns misread rule
    assert updated.violation_type == "SAFE"


def test_label_guide_enforces_all_four_boundary_rules() -> None:
    guide_lower = LABEL_GUIDE.lower()
    # Rule 1: ILLEGAL requires concrete statutory prohibition or numeric floor/ceiling; else UNFAVORABLE
    assert "illegal" in guide_lower and "trần/sàn" in guide_lower and "unfavorable" in guide_lower
    # Rule 2: Do not infer ILLEGAL from missing/ambiguous external details
    assert "lương theo quy định riêng" in guide_lower and "phụ lục" in guide_lower
    # Rule 3: ILLEGAL applies regardless of user_role (even employer -> void & administrative penalty, never SAFE)
    assert "user_role" in guide_lower and "employer" in guide_lower and "xử phạt hành chính" in guide_lower
    assert "không gán safe" in guide_lower
    # Rule 4: suggested_redline complete drop-in wording; keep unchanged if SAFE
    assert "suggested_redline" in guide_lower and "giữ nguyên" in guide_lower


@pytest.mark.asyncio
async def test_all_five_categories_receive_distinct_domain_system_prompts() -> None:
    expected_markers: dict[str, tuple[str, ...]] = {
        "probation_salary": ("Điều 25", "Điều 26", "85%", "Điều 168", "phụ lục"),
        "termination_penalty": ("Điều 35", "Điều 36", "Điều 127", "Điều 129", "Điều 301", "8%", "Điều 17"),
        "confidentiality_ip": ("Điều 21.2", "NCA", "UNFAVORABLE", "IP"),
        "working_time_leave": ("Điều 105", "48 giờ/tuần", "Điều 107", "40 giờ/tháng", "200 giờ/năm", "Điều 111", "24 giờ", "Điều 113", "12 ngày", "Điều 137"),
        "admin_general": ("Điều 20", "36 tháng", "Điều 22", "Điều 21", "SAFE"),
    }
    assert set(_SPECIALIST_SYSTEM_PROMPTS) == set(expected_markers)

    captured: dict[str, str] = {}
    llm = FakeLLM("SAFE")
    async with _dispatcher(llm) as dispatcher:
        for category, markers in expected_markers.items():
            llm.calls.clear()
            clause = Clause(
                clause_id=f"C-{category}",
                title=category,
                text="Hai bên thực hiện theo thỏa thuận hợp đồng.",
                category=category,  # type: ignore[arg-type]
            )
            await dispatcher.analyze_clause(clause, "employee", "labor_contract", mode="full")
            system_prompt, user_prompt = llm.calls[-1]
            captured[category] = system_prompt
            assert system_prompt == _SPECIALIST_SYSTEM_PROMPTS[category]  # type: ignore[index]
            assert LABEL_GUIDE in user_prompt
            for marker in markers:
                assert marker in system_prompt, f"Missing {marker!r} in {category} system prompt"

    assert len(set(captured.values())) == 5


@pytest.mark.asyncio
async def test_zero_shot_uses_generic_system_prompt_and_includes_label_guide() -> None:
    llm = FakeLLM("SAFE")
    async with _dispatcher(llm) as dispatcher:
        clause = Clause(
            clause_id="Z1",
            title="Thử việc",
            text="Thời gian thử việc là 60 ngày.",
            category="probation_salary",
        )
        await dispatcher.analyze_clause(clause, "employer", "labor_contract", mode="zero_shot")
    assert len(llm.calls) == 1
    system_prompt, user_prompt = llm.calls[0]
    assert "zero-shot" in system_prompt.lower()
    assert system_prompt != _SPECIALIST_SYSTEM_PROMPTS["probation_salary"]
    assert LABEL_GUIDE in user_prompt
