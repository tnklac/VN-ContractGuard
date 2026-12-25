"""Evaluation metrics and Markdown reporting for VN-ContractGuard."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support

LABELS = ["ILLEGAL", "UNFAVORABLE", "SAFE"]


def compute_classification_metrics(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    y_sev_true: Sequence[str] | None = None,
    y_sev_pred: Sequence[str] | None = None,
    trap_types: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Compute 3-class classification metrics, ILLEGAL P/R/F1, SAFE FPR, and Severity Accuracy."""
    if len(y_true) != len(y_pred):
        raise ValueError(f"Length mismatch: y_true={len(y_true)} vs y_pred={len(y_pred)}")

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=LABELS,
        average=None,
        zero_division=0,
    )
    macro_f1 = float(f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0))
    acc = float(accuracy_score(y_true, y_pred))

    safe_indices = [i for i, y in enumerate(y_true) if y == "SAFE"]
    safe_total = len(safe_indices)
    safe_fp_any = sum(1 for i in safe_indices if y_pred[i] != "SAFE")
    safe_fp_illegal = sum(1 for i in safe_indices if y_pred[i] == "ILLEGAL")

    result: dict[str, Any] = {
        "illegal_precision": round(float(precision[0]), 4),
        "illegal_recall": round(float(recall[0]), 4),
        "illegal_f1": round(float(f1[0]), 4),
        "macro_f1": round(macro_f1, 4),
        "accuracy": round(acc, 4),
        "safe_fpr": round(safe_fp_any / safe_total, 4) if safe_total else 0.0,
        "safe_illegal_fpr": round(safe_fp_illegal / safe_total, 4) if safe_total else 0.0,
    }

    if trap_types is not None:
        if len(trap_types) != len(y_true):
            raise ValueError("trap_types length must match y_true")
        safe_trap_idx = [
            i for i, (y, t) in enumerate(zip(y_true, trap_types))
            if y == "SAFE" and t == "safe_trap"
        ]
        if safe_trap_idx:
            trap_fp_any = sum(1 for i in safe_trap_idx if y_pred[i] != "SAFE")
            trap_fp_illegal = sum(1 for i in safe_trap_idx if y_pred[i] == "ILLEGAL")
            result["safe_trap_fpr"] = round(trap_fp_any / len(safe_trap_idx), 4)
            result["safe_trap_illegal_fpr"] = round(trap_fp_illegal / len(safe_trap_idx), 4)
        else:
            result["safe_trap_fpr"] = 0.0
            result["safe_trap_illegal_fpr"] = 0.0

        colloquial_idx = [
            i for i, (y, t) in enumerate(zip(y_true, trap_types))
            if y == "ILLEGAL" and t == "colloquial_illegal"
        ]
        if colloquial_idx:
            coll_tp = sum(1 for i in colloquial_idx if y_pred[i] == "ILLEGAL")
            result["colloquial_illegal_recall"] = round(coll_tp / len(colloquial_idx), 4)
        else:
            result["colloquial_illegal_recall"] = 0.0

    if y_sev_true is not None and y_sev_pred is not None:
        if len(y_sev_true) != len(y_sev_pred) or len(y_sev_true) != len(y_true):
            raise ValueError("Severity lists must match y_true length")
        result["severity_accuracy"] = round(float(accuracy_score(y_sev_true, y_sev_pred)), 4)

    return result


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


def _pct(val: float | None) -> str:
    if val is None:
        return "N/A"
    return f"{val * 100:.1f}%"


def _num(val: float | None, fmt: str = ".1f") -> str:
    if val is None:
        return "N/A"
    return f"{val:{fmt}}"


def format_ablation_markdown(results_by_mode: dict[str, dict[str, Any]]) -> str:
    """Render an ablation comparison Markdown report from per-mode metric dicts."""
    lines = [
        "# VN-ContractGuard — 200-Sample Ablation Evaluation Report",
        "",
        "## 1. Classification & Trap Robustness",
        "",
        "| Mode | ILLEGAL P | ILLEGAL R | ILLEGAL F1 | Macro-F1 | SAFE FPR | Tricky SAFE Trap FPR | Colloquial Illegal R | Severity Acc |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for mode, m in results_by_mode.items():
        lines.append(
            f"| `{mode}` "
            f"| {_pct(m.get('illegal_precision'))} "
            f"| {_pct(m.get('illegal_recall'))} "
            f"| {_pct(m.get('illegal_f1'))} "
            f"| {_pct(m.get('macro_f1'))} "
            f"| {_pct(m.get('safe_fpr'))} "
            f"| {_pct(m.get('safe_trap_fpr'))} "
            f"| {_pct(m.get('colloquial_illegal_recall'))} "
            f"| {_pct(m.get('severity_accuracy'))} |"
        )

    lines.extend([
        "",
        "## 2. Citation Grounding, Self-Correction & System Efficiency",
        "",
        "| Mode | Citation P | Citation R | Citation Exact Match | Self-Correction Rate | Self-Correction Gain (vs Simple RAG) | Avg Latency (ms/sample) | MCP Tool Success Rate |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])

    for mode, m in results_by_mode.items():
        gain = m.get("self_correction_gain")
        gain_str = f"{gain * 100:+.1f}%" if gain is not None else "N/A"
        lines.append(
            f"| `{mode}` "
            f"| {_pct(m.get('citation_precision'))} "
            f"| {_pct(m.get('citation_recall'))} "
            f"| {_pct(m.get('citation_exact_match'))} "
            f"| {_pct(m.get('self_correction_rate'))} "
            f"| {gain_str} "
            f"| {_num(m.get('latency_ms_per_sample'))} "
            f"| {_pct(m.get('mcp_tool_success_rate'))} |"
        )

    lines.append("")
    return "\n".join(lines)
