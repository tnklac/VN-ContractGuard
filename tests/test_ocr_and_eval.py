"""Tests for scanned PDFs and for scoring whole contracts."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from PIL import Image, ImageDraw, ImageFont

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from eval.metrics import (
    compute_classification_metrics,
    compute_contract_rollup_metrics,
    compute_debate_diagnostics,
    compute_hallucinated_citation_rate,
    compute_mcp_diagnostics,
    compute_rag_diagnostics,
    compute_retrieval_recall,
    compute_routing_metrics,
    format_markdown,
    get_valid_citation_keys,
)
from eval.run_eval import (
    evaluate_mode,
    load_article_categories,
    load_contract_labels,
    load_labels,
    merge_by_article,
)
from vn_contractguard.config import Settings
from vn_contractguard.models import (
    AuditMetrics,
    AuditReport,
    ClauseFinding,
    LegalCitation,
    TraceEvent,
)
from vn_contractguard.parser.document_parser import parse_document
from vn_contractguard.parser.ocr import _HEADING_RE, _fix_heading


def test_scanned_pdf_is_read_with_ocr(tmp_path: Path) -> None:
    page = Image.new("L", (1240, 600), 255)
    font = ImageFont.load_default(size=48)
    ImageDraw.Draw(page).text((100, 200), "HOP DONG 2026", font=font, fill=0)
    scan = tmp_path / "scan.pdf"
    page.save(scan, resolution=150)

    text = parse_document(scan)
    assert "2026" in text


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Điêu 1: Thời hạn", "Điều 1: Thời hạn"),
        ("-_ Điền 4: Nghĩa vụ", "Điều 4: Nghĩa vụ"),
        ("Điều 2; Chế độ làm việc", "Điều 2: Chế độ làm việc"),
        ("Điêu §; Điều khoản thi hành", "Điều 5: Điều khoản thi hành"),
        ("Điều hành người lao động", "Điều hành người lao động"),
        ("theo Điêu 4 của hợp đồng", "theo Điêu 4 của hợp đồng"),
    ],
)
def test_misread_article_headings_are_repaired(line: str, expected: str) -> None:
    assert _HEADING_RE.sub(_fix_heading, line) == expected


def test_worst_label_of_an_article_wins() -> None:
    merged = merge_by_article(
        [(3, "UNFAVORABLE", []), (3, "ILLEGAL", ["BLLĐ 2019 - Điều 26"]), (4, "SAFE", [])]
    )
    assert merged == {3: ("ILLEGAL", {"BLLĐ 2019 - Điều 26"}), 4: ("SAFE", set())}


def test_labels_cover_all_contracts() -> None:
    labels = load_labels()
    assert len(labels) == 20
    assert labels["HD05"][1] == ("ILLEGAL", {"BLLĐ 2019 - Điều 20"})


def test_classification_metrics() -> None:
    scores = compute_classification_metrics(
        ["ILLEGAL", "ILLEGAL", "SAFE", "SAFE"], ["ILLEGAL", "SAFE", "SAFE", "UNFAVORABLE"]
    )
    assert scores["illegal_precision"] == 1.0
    assert scores["illegal_recall"] == 0.5
    assert scores["safe_fpr"] == 0.5


def test_article_categories_and_contract_labels_loaders() -> None:
    categories = load_article_categories()
    assert len(categories) == 20
    # HD01 Điều 3 is split into 3.1 (probation_salary) and 3.2 (termination_penalty)
    assert categories["HD01"][3] == {"probation_salary", "termination_penalty"}

    contract_labels = load_contract_labels()
    assert len(contract_labels) == 20
    assert contract_labels["HD01"] == "UNFAVORABLE"
    assert contract_labels["HD05"] == "ILLEGAL"


def test_hallucinated_citation_rate_against_law_store() -> None:
    valid_keys = get_valid_citation_keys()
    assert "bllđ 2019 - điều 20" in valid_keys

    # 2 valid (including case/spacing difference) + 1 hallucinated = 1/3
    rate = compute_hallucinated_citation_rate(
        [
            ["BLLĐ 2019 - Điều 20", "bllđ 2019  -  Điều 25"],
            ["BLLĐ 2019 - Điều 9999"],
            [],
        ],
        valid_keys,
    )
    assert rate == pytest.approx(1 / 3, abs=1e-4)
    assert compute_hallucinated_citation_rate([[], []], valid_keys) == 0.0


def test_routing_metrics_handles_split_articles() -> None:
    expected = [
        {"probation_salary", "termination_penalty"},  # split article
        {"working_time_leave"},
        {"admin_general"},
    ]
    predicted = [
        {"probation_salary"},  # overlaps split article, not exact
        {"working_time_leave"},  # exact match
        set(),  # missing article
    ]
    scores = compute_routing_metrics(expected, predicted)
    assert scores["routing_accuracy"] == pytest.approx(2 / 3, abs=1e-4)
    assert scores["routing_exact_match"] == pytest.approx(1 / 3, abs=1e-4)


def test_retrieval_recall_only_scores_illegal_articles() -> None:
    recall = compute_retrieval_recall(
        expected_labels=["ILLEGAL", "ILLEGAL", "UNFAVORABLE", "SAFE"],
        expected_citations=[
            {"BLLĐ 2019 - Điều 20"},
            {"BLLĐ 2019 - Điều 105", "BLLĐ 2019 - Điều 111"},
            {"BLLĐ 2019 - Điều 129"},
            set(),
        ],
        retrieved_citations=[
            {"BLLĐ 2019 - Điều 20", "BLLĐ 2019 - Điều 22"},
            {"BLLĐ 2019 - Điều 105"},
            set(),
            set(),
        ],
    )
    # 2 of 3 expected ILLEGAL citations retrieved
    assert recall == pytest.approx(2 / 3, abs=1e-4)


def test_rag_mcp_debate_and_contract_rollup_diagnostics() -> None:
    rag = compute_rag_diagnostics(
        rag_strategies=["NO_RETRIEVAL", "SIMPLE_RAG", "AGENTIC_RAG", "AGENTIC_RAG"],
        rewritten_clauses=2,
        self_corrected_clauses=1,
    )
    assert rag["rewrite_rate"] == 0.5
    assert rag["self_correction_rate"] == 0.5
    assert rag["rag_strategy_counts"] == {"NO_RETRIEVAL": 1, "SIMPLE_RAG": 1, "AGENTIC_RAG": 2}

    mcp = compute_mcp_diagnostics(
        mcp_calls_total=10,
        mcp_calls_success=9,
        rule_check_events=[
            {"violations": ["PROBATION_DURATION"]},
            {"violations": []},
            {"violations": ["WEEKLY_HOURS", "WEEKLY_REST"]},
        ],
    )
    assert mcp == {
        "mcp_calls_total": 10,
        "mcp_success_rate": 0.9,
        "rule_violation_hits": 2,
    }

    debate = compute_debate_diagnostics(
        debate_triggered_count=3,
        total_findings=6,
        debate_events=[
            {"initial_violation_type": "UNFAVORABLE", "final_violation_type": "ILLEGAL"},
            {"initial_violation_type": "ILLEGAL", "final_violation_type": "ILLEGAL"},
            {"before": "ILLEGAL", "after": "SAFE"},
        ],
        debated_articles=[
            ("ILLEGAL", "UNFAVORABLE", "ILLEGAL"),  # wrong -> corrected
            ("ILLEGAL", "ILLEGAL", "ILLEGAL"),  # already right (excluded from denominator)
            ("UNFAVORABLE", "ILLEGAL", "SAFE"),  # wrong -> still wrong
        ],
    )
    assert debate["debate_trigger_rate"] == 0.5
    assert debate["debate_flip_rate"] == pytest.approx(2 / 3, abs=1e-4)
    assert debate["debate_correction_rate"] == 0.5

    rollup = compute_contract_rollup_metrics(
        expected_contract_labels=["ILLEGAL", "UNFAVORABLE", "SAFE"],
        predicted_contract_labels=["ILLEGAL", "ILLEGAL", "SAFE"],
        missing_mandatory_counts=[1, 2, 0],
    )
    assert rollup["contract_accuracy"] == pytest.approx(2 / 3, abs=1e-4)
    assert rollup["avg_missing_mandatory"] == 1.0


def test_format_markdown_renders_both_tables() -> None:
    results = {
        "zero_shot": {
            "contracts": 20,
            "articles": 100,
            "accuracy": 0.65,
            "macro_f1": 0.55,
            "illegal_precision": 0.7,
            "illegal_recall": 0.5,
            "illegal_f1": 0.5833,
            "safe_fpr": 0.1,
            "citation_precision": 0.0,
            "citation_recall": 0.0,
            "hallucinated_citation_rate": 0.0,
            "articles_not_found": 2,
            "total_tokens": 12000,
            "seconds": 15.4,
            "contract_accuracy": 0.75,
            "routing_accuracy": 0.85,
            "retrieval_recall": 0.0,
            "rewrite_rate": 0.0,
            "self_correction_rate": 0.0,
            "mcp_success_rate": 1.0,
            "debate_trigger_rate": 0.0,
            "debate_flip_rate": 0.0,
            "pii_masked_total": 40,
        },
        "full": {
            "contracts": 20,
            "articles": 100,
            "accuracy": 0.88,
            "macro_f1": 0.84,
            "illegal_precision": 0.92,
            "illegal_recall": 0.86,
            "illegal_f1": 0.889,
            "safe_fpr": 0.05,
            "citation_precision": 0.9,
            "citation_recall": 0.85,
            "hallucinated_citation_rate": 0.02,
            "articles_not_found": 1,
            "total_tokens": 45000,
            "seconds": 62.1,
            "contract_accuracy": 0.95,
            "routing_accuracy": 0.92,
            "retrieval_recall": 0.91,
            "rewrite_rate": 0.25,
            "self_correction_rate": 0.8,
            "mcp_success_rate": 0.99,
            "debate_trigger_rate": 0.4,
            "debate_flip_rate": 0.15,
            "pii_masked_total": 40,
        },
    }
    md = format_markdown(results, "gemini-2.5-flash", "gemini-2.5-pro")
    assert "## 1. End-to-End Results" in md
    assert "## 2. Pipeline Component Diagnostics" in md
    assert "Hallucinated %" in md
    assert "Contract Acc" in md
    assert "Debate Flip %" in md
    assert "`zero_shot`" in md
    assert "`full`" in md
    assert "62.1s" in md
    assert "40" in md


@pytest.mark.asyncio
async def test_evaluate_mode_collects_tier1_and_tier2_metrics_offline() -> None:
    report = AuditReport(
        contract_type="labor_contract",
        user_role="employee",
        safety_score=50,
        overall_risk="HIGH",
        illegal_count=1,
        unfavorable_count=0,
        safe_count=1,
        findings=[
            ClauseFinding(
                clause_id="D1",
                original_text="Thời hạn hợp đồng 48 tháng",
                category="probation_salary",
                severity="HIGH",
                violation_type="ILLEGAL",
                legal_citations=[
                    LegalCitation(
                        law="Bộ luật Lao động 2019",
                        law_short="BLLĐ 2019",
                        article="Điều 20",
                        summary="Loại hợp đồng lao động",
                    )
                ],
                confidence_score=0.95,
                rag_strategy_used="AGENTIC_RAG",
                self_corrected=True,
            ),
            ClauseFinding(
                clause_id="D2",
                original_text="Điều khoản thi hành",
                category="admin_general",
                severity="LOW",
                violation_type="SAFE",
                legal_citations=[],
                confidence_score=0.95,
                rag_strategy_used="NO_RETRIEVAL",
                self_corrected=False,
            ),
        ],
        missing_mandatory_clauses=["Bảo hiểm xã hội"],
        reasoning_trace=[
            TraceEvent(
                step="rag_retrieve",
                agent="AgenticRAG",
                detail="[D1] AGENTIC_RAG initial search -> 1 citations",
                metadata={"clause_id": "D1", "citations": ["BLLĐ 2019 - Điều 20"]},
            ),
            TraceEvent(
                step="rag_rewrite",
                agent="AgenticRAG",
                detail="[D1] Retry 1 rewritten query",
                metadata={"clause_id": "D1", "retry": 1, "relevant": True, "citations": ["BLLĐ 2019 - Điều 20"]},
            ),
            TraceEvent(
                step="mcp_rule_check",
                agent="ProbationSalarySpecialist",
                detail="[D1] check_labor_rules found 1 deterministic violations.",
                metadata={"violations": ["CONTRACT_DURATION_OVER_36M"]},
            ),
            TraceEvent(
                step="multi_agent_debate",
                agent="JudgeAgent",
                detail="[D1] Debate (1 round(s)): UNFAVORABLE -> ILLEGAL.",
                metadata={
                    "clause_id": "D1",
                    "before": "UNFAVORABLE",
                    "after": "ILLEGAL",
                    "initial_violation_type": "UNFAVORABLE",
                    "final_violation_type": "ILLEGAL",
                    "rounds": 1,
                },
            ),
        ],
        metrics=AuditMetrics(
            latency_seconds=1.2,
            mcp_calls_total=5,
            mcp_calls_success=5,
            rag_retries_total=1,
            self_corrections=1,
            debate_triggered_count=1,
            estimated_tokens=500,
        ),
        pii_masked_count=3,
    )

    mock_pipeline = SimpleNamespace(
        audit_text=AsyncMock(return_value=report),
        mcp_client=SimpleNamespace(mcp_calls_total=5, mcp_calls_success=5),
        graph=SimpleNamespace(
            fast_llm=SimpleNamespace(total_prompt_tokens=100, total_completion_tokens=50),
            reasoning_llm=SimpleNamespace(total_prompt_tokens=200, total_completion_tokens=100),
        ),
    )

    class _FakeContext:
        async def __aenter__(self):
            return mock_pipeline

        async def __aexit__(self, exc_type, exc, tb):
            return None

    labels = {"HD_TEST": {1: ("ILLEGAL", {"BLLĐ 2019 - Điều 20"}), 2: ("SAFE", set())}}
    article_cats = {"HD_TEST": {1: {"probation_salary"}, 2: {"admin_general"}}}
    contract_labels = {"HD_TEST": "ILLEGAL"}

    with patch("eval.run_eval.ContractGuardPipeline", return_value=_FakeContext()):
        result = await evaluate_mode(
            texts={"HD_TEST": "Hợp đồng thử nghiệm"},
            labels=labels,
            mode="full",
            settings=Settings(),
            article_categories=article_cats,
            contract_labels=contract_labels,
            valid_citations={"bllđ 2019 - điều 20"},
        )

    assert result["accuracy"] == 1.0
    assert result["hallucinated_citation_rate"] == 0.0
    assert result["routing_accuracy"] == 1.0
    assert result["routing_exact_match"] == 1.0
    assert result["retrieval_recall"] == 1.0
    assert result["rewrite_rate"] == 0.5
    assert result["self_correction_rate"] == 1.0
    assert result["rag_strategy_counts"] == {"NO_RETRIEVAL": 1, "SIMPLE_RAG": 0, "AGENTIC_RAG": 1}
    assert result["mcp_calls_total"] == 5
    assert result["mcp_success_rate"] == 1.0
    assert result["rule_violation_hits"] == 1
    assert result["debate_trigger_rate"] == 0.5
    assert result["debate_flip_rate"] == 1.0
    assert result["debate_correction_rate"] == 1.0
    assert result["contract_accuracy"] == 1.0
    assert result["avg_missing_mandatory"] == 1.0
    assert result["pii_masked_total"] == 3
    assert result["total_tokens"] == 450
