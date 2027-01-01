"""Evaluation metrics and Markdown reporting for VN-ContractGuard."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from sklearn.metrics import accuracy_score, precision_recall_fscore_support

from vn_contractguard.mcp_server.law_store import LawStore

LABELS = ["ILLEGAL", "UNFAVORABLE", "SAFE"]
RAG_STRATEGIES = ("NO_RETRIEVAL", "SIMPLE_RAG", "AGENTIC_RAG")


def normalize_citation_key(citation: str) -> str:
    """Normalize a citation key for case- and whitespace-insensitive comparison."""
    return " ".join(unicodedata.normalize("NFC", citation).lower().split())


def get_valid_citation_keys(law_store: LawStore | None = None) -> set[str]:
    """Return normalized citation keys present in LawStore."""
    store = law_store if law_store is not None else LawStore()
    return {
        normalize_citation_key(f"{doc['law_short']} - {doc['article']}")
        for doc in store.articles
        if doc.get("law_short") and doc.get("article")
    }


def compute_classification_metrics(y_true: Sequence[str], y_pred: Sequence[str]) -> dict[str, float]:
    """Compute accuracy, macro F1, ILLEGAL precision/recall/F1 and the SAFE false alarm rate."""
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=LABELS, average=None, zero_division=0
    )
    safe_predictions = [p for t, p in zip(y_true, y_pred, strict=True) if t == "SAFE"]
    false_alarms = sum(p != "SAFE" for p in safe_predictions)
    return {
        "illegal_precision": round(float(precision[0]), 4),
        "illegal_recall": round(float(recall[0]), 4),
        "illegal_f1": round(float(f1[0]), 4),
        "macro_f1": round(float(f1.mean()), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "safe_fpr": round(false_alarms / len(safe_predictions), 4) if safe_predictions else 0.0,
    }


def compute_citation_metrics(
    expected_list: Sequence[Sequence[str]],
    predicted_list: Sequence[Sequence[str]],
) -> dict[str, float]:
    """Compute micro Precision, Recall, F1, and Exact Match Rate for legal citations."""
    if len(expected_list) != len(predicted_list):
        raise ValueError(
            f"Length mismatch: expected={len(expected_list)} vs predicted={len(predicted_list)}"
        )

    total_tp = 0
    total_pred = 0
    total_exp = 0
    exact_matches_with_exp = 0
    samples_with_exp = 0
    overall_exact_matches = 0

    for exp_items, pred_items in zip(expected_list, predicted_list):
        exp_set = {c.strip() for c in exp_items if c and c.strip()}
        pred_set = {c.strip() for c in pred_items if c and c.strip()}

        total_tp += len(exp_set & pred_set)
        total_pred += len(pred_set)
        total_exp += len(exp_set)

        if exp_set == pred_set:
            overall_exact_matches += 1
        if exp_set:
            samples_with_exp += 1
            if exp_set == pred_set:
                exact_matches_with_exp += 1

    precision = total_tp / total_pred if total_pred > 0 else 0.0
    recall = total_tp / total_exp if total_exp > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    exact_match = exact_matches_with_exp / samples_with_exp if samples_with_exp > 0 else 0.0
    overall_exact = overall_exact_matches / len(expected_list) if expected_list else 0.0

    return {
        "citation_precision": round(precision, 4),
        "citation_recall": round(recall, 4),
        "citation_f1": round(f1, 4),
        "citation_exact_match": round(exact_match, 4),
        "overall_citation_exact_match": round(overall_exact, 4),
    }


def compute_hallucinated_citation_rate(
    predicted_list: Sequence[Iterable[str]],
    valid_citations: Iterable[str] | None = None,
) -> float:
    """Compute fraction of predicted citations whose normalized key is absent from LawStore."""
    valid_normalized = (
        {normalize_citation_key(c) for c in valid_citations if c and c.strip()}
        if valid_citations is not None
        else get_valid_citation_keys()
    )
    total_pred = 0
    hallucinated = 0
    for pred_items in predicted_list:
        pred_set = {normalize_citation_key(c) for c in pred_items if c and c.strip()}
        total_pred += len(pred_set)
        hallucinated += sum(1 for key in pred_set if key not in valid_normalized)
    return round(hallucinated / total_pred, 4) if total_pred > 0 else 0.0


def compute_routing_metrics(
    expected_categories: Sequence[Iterable[str]],
    predicted_categories: Sequence[Iterable[str]],
) -> dict[str, float]:
    """Compare per-article predicted category sets against expected categories.

    An article counts as routed correctly when predicted categories overlap expected
    categories (handling split articles like Điều 3.1 / Điều 3.2 cleanly).
    """
    if len(expected_categories) != len(predicted_categories):
        raise ValueError(
            f"Length mismatch: expected={len(expected_categories)} "
            f"vs predicted={len(predicted_categories)}"
        )
    if not expected_categories:
        return {"routing_accuracy": 0.0, "routing_exact_match": 0.0}

    overlap_matches = 0
    exact_matches = 0
    for exp_items, pred_items in zip(expected_categories, predicted_categories):
        exp_set = {c.strip() for c in exp_items if c and c.strip()}
        pred_set = {c.strip() for c in pred_items if c and c.strip()}
        if (exp_set and bool(exp_set & pred_set)) or (not exp_set and not pred_set):
            overlap_matches += 1
        if exp_set == pred_set:
            exact_matches += 1

    total = len(expected_categories)
    return {
        "routing_accuracy": round(overlap_matches / total, 4),
        "routing_exact_match": round(exact_matches / total, 4),
    }


def compute_retrieval_recall(
    expected_labels: Sequence[str],
    expected_citations: Sequence[Iterable[str]],
    retrieved_citations: Sequence[Iterable[str]],
) -> float:
    """Compute micro recall of expected ILLEGAL citations found in RAG-retrieved citations."""
    if not (len(expected_labels) == len(expected_citations) == len(retrieved_citations)):
        raise ValueError("Length mismatch across labels, expected_citations, retrieved_citations")

    total_exp = 0
    total_hit = 0
    for label, exp_items, ret_items in zip(expected_labels, expected_citations, retrieved_citations):
        if label != "ILLEGAL":
            continue
        exp_set = {normalize_citation_key(c) for c in exp_items if c and c.strip()}
        if not exp_set:
            continue
        ret_set = {normalize_citation_key(c) for c in ret_items if c and c.strip()}
        total_exp += len(exp_set)
        total_hit += len(exp_set & ret_set)

    return round(total_hit / total_exp, 4) if total_exp > 0 else 0.0


def compute_rag_diagnostics(
    rag_strategies: Sequence[str],
    rewritten_clauses: int,
    self_corrected_clauses: int,
) -> dict[str, Any]:
    """Compute Agentic RAG rewrite rate, self-correction rate, and strategy distribution."""
    total_findings = len(rag_strategies)
    counts = {strategy: 0 for strategy in RAG_STRATEGIES}
    for strategy in rag_strategies:
        if strategy in counts:
            counts[strategy] += 1
        else:
            counts[strategy] = counts.get(strategy, 0) + 1

    rewrite_rate = round(rewritten_clauses / total_findings, 4) if total_findings > 0 else 0.0
    self_correction_rate = (
        round(self_corrected_clauses / rewritten_clauses, 4) if rewritten_clauses > 0 else 0.0
    )
    return {
        "rewrite_rate": rewrite_rate,
        "self_correction_rate": self_correction_rate,
        "rag_strategy_counts": counts,
    }


def compute_mcp_diagnostics(
    mcp_calls_total: int,
    mcp_calls_success: int,
    rule_check_events: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Compute MCP tool call totals, success rate, and deterministic rule-violation hits."""
    success_rate = round(mcp_calls_success / mcp_calls_total, 4) if mcp_calls_total > 0 else 0.0
    rule_violation_hits = sum(1 for event in rule_check_events if event.get("violations"))
    return {
        "mcp_calls_total": mcp_calls_total,
        "mcp_success_rate": success_rate,
        "rule_violation_hits": rule_violation_hits,
    }


def compute_debate_diagnostics(
    debate_triggered_count: int,
    total_findings: int,
    debate_events: Sequence[Mapping[str, Any]],
    debated_articles: Sequence[tuple[str, str, str]] = (),
) -> dict[str, float]:
    """Compute selective debate trigger, flip, and correction rates.

    Args:
        debate_triggered_count: Number of clauses routed into multi-agent debate.
        total_findings: Total clauses analyzed across contracts.
        debate_events: Metadata dicts from ``multi_agent_debate`` trace events.
        debated_articles: Sequence of ``(ground_truth, initial_label, final_label)`` tuples
            for articles with at least one debated clause.
    """
    trigger_rate = round(debate_triggered_count / total_findings, 4) if total_findings > 0 else 0.0

    debated_clauses = len(debate_events)
    flipped = 0
    for meta in debate_events:
        initial = meta.get("initial_violation_type") or meta.get("before")
        final = meta.get("final_violation_type") or meta.get("after")
        if initial and final and initial != final:
            flipped += 1
    flip_rate = round(flipped / debated_clauses, 4) if debated_clauses > 0 else 0.0

    initially_wrong = 0
    corrected = 0
    for gt_label, initial_label, final_label in debated_articles:
        if initial_label != gt_label:
            initially_wrong += 1
            if final_label == gt_label:
                corrected += 1
    correction_rate = round(corrected / initially_wrong, 4) if initially_wrong > 0 else 0.0

    return {
        "debate_trigger_rate": trigger_rate,
        "debate_flip_rate": flip_rate,
        "debate_correction_rate": correction_rate,
    }


def compute_contract_rollup_metrics(
    expected_contract_labels: Sequence[str],
    predicted_contract_labels: Sequence[str],
    missing_mandatory_counts: Sequence[int],
) -> dict[str, float]:
    """Compute contract-level accuracy and average missing mandatory clauses."""
    if len(expected_contract_labels) != len(predicted_contract_labels):
        raise ValueError(
            f"Length mismatch: expected={len(expected_contract_labels)} "
            f"vs predicted={len(predicted_contract_labels)}"
        )
    contract_acc = (
        round(
            sum(
                exp == pred
                for exp, pred in zip(expected_contract_labels, predicted_contract_labels)
            )
            / len(expected_contract_labels),
            4,
        )
        if expected_contract_labels
        else 0.0
    )
    avg_missing = (
        round(sum(missing_mandatory_counts) / len(missing_mandatory_counts), 2)
        if missing_mandatory_counts
        else 0.0
    )
    return {
        "contract_accuracy": contract_acc,
        "avg_missing_mandatory": avg_missing,
    }


def format_markdown(results: dict[str, dict[str, Any]], fast_model: str, reasoning_model: str) -> str:
    """Render Tier-1 end-to-end scores and Tier-2 pipeline diagnostics as two Markdown tables."""
    first = next(iter(results.values()))
    lines = [
        "# Kết quả trên hợp đồng hoàn chỉnh",
        "",
        f"- Dữ liệu: {first['contracts']} hợp đồng scan, {first['articles']} điều.",
        f"- Mô hình: `{fast_model}` và `{reasoning_model}`.",
        "- Nhãn do AI đề xuất, nên điểm là **mức khớp với nhãn này**, không phải độ đúng về pháp lý.",
        "- Mỗi điều lấy nhãn nặng nhất trong các khoản. Điều không đọc được tính là SAFE.",
        "",
        "## 1. End-to-End Results",
        "",
        (
            "| Mode | Accuracy | Macro-F1 | ILLEGAL P | ILLEGAL R | ILLEGAL F1 | SAFE FPR "
            "| Citation P | Citation R | Hallucinated % | Missing | Tokens | Time |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    tier1_pct_cols = (
        "accuracy",
        "macro_f1",
        "illegal_precision",
        "illegal_recall",
        "illegal_f1",
        "safe_fpr",
        "citation_precision",
        "citation_recall",
        "hallucinated_citation_rate",
    )
    for mode, result in results.items():
        cells = [f"{result.get(col, 0.0):.1%}" for col in tier1_pct_cols]
        cells += [
            str(result.get("articles_not_found", 0)),
            f"{result.get('total_tokens', 0):,}",
            f"{result.get('seconds', 0.0):.1f}s",
        ]
        lines.append(f"| `{mode}` | {' | '.join(cells)} |")

    lines.extend(
        [
            "",
            "## 2. Pipeline Component Diagnostics",
            "",
            (
                "| Mode | Contract Acc | Routing Acc | RAG Recall | Rewrite % "
                "| Self-Correct % | MCP Success | Debate Trigger % | Debate Flip % | PII Masked |"
            ),
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    tier2_pct_cols = (
        "contract_accuracy",
        "routing_accuracy",
        "retrieval_recall",
        "rewrite_rate",
        "self_correction_rate",
        "mcp_success_rate",
        "debate_trigger_rate",
        "debate_flip_rate",
    )
    for mode, result in results.items():
        cells = [f"{result.get(col, 0.0):.1%}" for col in tier2_pct_cols]
        cells.append(str(result.get("pii_masked_total", 0)))
        lines.append(f"| `{mode}` | {' | '.join(cells)} |")

    return "\n".join(lines) + "\n"
