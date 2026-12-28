"""Evaluation metrics and Markdown reporting for VN-ContractGuard."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sklearn.metrics import accuracy_score, precision_recall_fscore_support

LABELS = ["ILLEGAL", "UNFAVORABLE", "SAFE"]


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


def format_markdown(results: dict[str, dict[str, Any]], fast_model: str, reasoning_model: str) -> str:
    """Render the scores of each mode as a Markdown report."""
    first = next(iter(results.values()))
    lines = [
        "# Kết quả trên hợp đồng hoàn chỉnh",
        "",
        f"- Dữ liệu: {first['contracts']} hợp đồng scan, {first['articles']} điều.",
        f"- Mô hình: `{fast_model}` và `{reasoning_model}`.",
        "- Nhãn do AI đề xuất, nên điểm là **mức khớp với nhãn này**, không phải độ đúng về pháp lý.",
        "- Mỗi điều lấy nhãn nặng nhất trong các khoản. Điều không đọc được tính là SAFE.",
        "",
        "| Chế độ | Khớp nhãn | Macro-F1 | ILLEGAL P | ILLEGAL R | ILLEGAL F1 | Báo nhầm SAFE | Trích dẫn P | Trích dẫn R | Điều không đọc được | Token |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    columns = (
        "accuracy", "macro_f1", "illegal_precision", "illegal_recall", "illegal_f1",
        "safe_fpr", "citation_precision", "citation_recall",
    )
    for mode, result in results.items():
        cells = [f"{result[column]:.1%}" for column in columns]
        cells += [str(result["articles_not_found"]), f"{result['total_tokens']:,}"]
        lines.append(f"| `{mode}` | {' | '.join(cells)} |")
    return "\n".join(lines) + "\n"
