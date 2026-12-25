"""Run 4-mode ablation evaluation on the 200-sample VN-ContractGuard benchmark."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval.metrics import (
    compute_citation_metrics,
    compute_classification_metrics,
    format_ablation_markdown,
)
from vn_contractguard.agents.specialists import PipelineMode
from vn_contractguard.config import Settings, get_settings
from vn_contractguard.pipeline import ContractGuardPipeline

DATASET_PATH = Path(__file__).parent / "dataset_200.json"
RESULTS_DIR = Path(__file__).parent / "results"
MODES: tuple[PipelineMode, ...] = ("zero_shot", "simple_rag", "agentic_rag", "full")


def stratified_subset(samples: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    """Select a deterministic stratified subset preserving label & trap_type ratios."""
    if limit <= 0 or limit >= len(samples):
        return samples
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for s in samples:
        buckets[(s["ground_truth_label"], s["trap_type"])].append(s)

    selected: list[dict[str, Any]] = []
    total = len(samples)
    for key in sorted(buckets):
        items = buckets[key]
        k = max(1, round(limit * len(items) / total))
        selected.extend(items[:k])

    # Trim or top up deterministically to exact `limit`
    selected_ids = {s["id"] for s in selected}
    if len(selected) > limit:
        selected = selected[:limit]
    elif len(selected) < limit:
        for s in samples:
            if s["id"] not in selected_ids:
                selected.append(s)
                selected_ids.add(s["id"])
                if len(selected) == limit:
                    break
    return sorted(selected, key=lambda s: s["id"])


async def evaluate_mode(
    samples: list[dict[str, Any]],
    mode: PipelineMode,
    settings: Settings,
    concurrency: int = 1,
    delay: float = 0.0,
) -> dict[str, Any]:
    """Evaluate a single ablation mode across benchmark samples."""
    sem = asyncio.Semaphore(max(1, concurrency))

    t0 = time.perf_counter()
    async with ContractGuardPipeline(settings=settings, mcp_transport="in_process") as pipeline:
        async def _eval_one(idx: int, sample: dict[str, Any]) -> tuple[int, Any]:
            async with sem:
                if delay > 0 and idx > 0:
                    await asyncio.sleep(delay)
                finding = await pipeline.audit_clause(
                    clause_text=sample["clause_text"],
                    clause_id=sample["clause_id"],
                    user_role=sample["user_role"],
                    contract_type=sample["contract_type"],
                    mode=mode,
                )
                return idx, finding

        pairs = await asyncio.gather(*(_eval_one(i, s) for i, s in enumerate(samples)))
        pairs.sort(key=lambda item: item[0])
        findings = [f for _, f in pairs]

        mcp_total = pipeline.mcp_client.mcp_calls_total
        mcp_success = pipeline.mcp_client.mcp_calls_success
        fast_llm = pipeline.graph.fast_llm
        reasoning_llm = pipeline.graph.reasoning_llm
        llm_calls = fast_llm.total_calls + reasoning_llm.total_calls
        prompt_tokens = fast_llm.total_prompt_tokens + reasoning_llm.total_prompt_tokens
        completion_tokens = (
            fast_llm.total_completion_tokens + reasoning_llm.total_completion_tokens
        )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    y_true = [s["ground_truth_label"] for s in samples]
    y_pred = [f.violation_type for f in findings]
    y_sev_true = [s["ground_truth_severity"] for s in samples]
    y_sev_pred = [f.severity for f in findings]
    trap_types = [s["trap_type"] for s in samples]
    expected_cits = [s["expected_citations"] for s in samples]
    predicted_cits = [[c.citation_key for c in f.legal_citations] for f in findings]
    self_corrected_count = sum(1 for f in findings if f.self_corrected)

    cls_metrics = compute_classification_metrics(
        y_true=y_true,
        y_pred=y_pred,
        y_sev_true=y_sev_true,
        y_sev_pred=y_sev_pred,
        trap_types=trap_types,
    )
    cit_metrics = compute_citation_metrics(expected_cits, predicted_cits)

    return {
        **cls_metrics,
        **cit_metrics,
        "samples_evaluated": len(samples),
        "self_correction_count": self_corrected_count,
        "self_correction_rate": round(self_corrected_count / len(samples), 4),
        "latency_ms_per_sample": round(elapsed_ms / len(samples), 2),
        "total_latency_seconds": round(elapsed_ms / 1000.0, 3),
        "mcp_calls_total": mcp_total,
        "mcp_calls_success": mcp_success,
        "mcp_tool_success_rate": round(mcp_success / mcp_total, 4) if mcp_total > 0 else None,
        "llm_calls_total": llm_calls,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
    }


def parse_args() -> argparse.Namespace:
    base_cfg = get_settings()
    parser = argparse.ArgumentParser(description="Run VN-ContractGuard ablation benchmark.")
    parser.add_argument(
        "--provider",
        choices=["heuristic", "gemini", "openai", "ollama"],
        default=base_cfg.llm_provider,
        help="LLM provider to benchmark (default: from .env).",
    )
    parser.add_argument("--fast-model", default=base_cfg.fast_model)
    parser.add_argument("--reasoning-model", default=base_cfg.reasoning_model)
    parser.add_argument(
        "--limit",
        type=int,
        default=200,
        help="Number of samples (200 = full dataset; <200 = stratified subset).",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=0,
        help="Concurrent requests per mode (0 = auto: 1 for heuristic, 8 for live LLM).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Optional delay in seconds between samples (useful for free-tier RPM limits).",
    )
    parser.add_argument(
        "--output-suffix",
        default="",
        help="Optional suffix for result files (e.g. '_openai').",
    )
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    all_samples: list[dict[str, Any]] = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    if len(all_samples) != 200:
        raise ValueError(f"Expected 200 samples in {DATASET_PATH}, got {len(all_samples)}")

    samples = stratified_subset(all_samples, args.limit)
    base_cfg = get_settings()
    settings = base_cfg.model_copy(
        update={
            "llm_provider": args.provider,
            "fast_model": args.fast_model,
            "reasoning_model": args.reasoning_model,
            "mcp_transport": "in_process",
        }
    )
    concurrency = args.concurrency or (1 if args.provider == "heuristic" else 8)

    print(
        f"Benchmark config: provider={settings.llm_provider}, "
        f"fast_model={settings.fast_model}, reasoning_model={settings.reasoning_model}, "
        f"samples={len(samples)}, concurrency={concurrency}"
    )

    results_by_mode: dict[str, dict[str, Any]] = {}
    for mode in MODES:
        print(f"Evaluating mode={mode} on {len(samples)} samples...")
        results_by_mode[mode] = await evaluate_mode(
            samples=samples,
            mode=mode,
            settings=settings,
            concurrency=concurrency,
            delay=args.delay,
        )
        m = results_by_mode[mode]
        print(
            f"  -> ILLEGAL F1={m['illegal_f1']:.1%}, Macro-F1={m['macro_f1']:.1%}, "
            f"SAFE FPR={m['safe_fpr']:.1%}, Tokens={m['total_tokens']}, "
            f"Time={m['total_latency_seconds']}s"
        )

    simple_macro = results_by_mode["simple_rag"]["macro_f1"]
    for mode in ("agentic_rag", "full"):
        results_by_mode[mode]["self_correction_gain"] = round(
            results_by_mode[mode]["macro_f1"] - simple_macro, 4
        )

    suffix = args.output_suffix
    summary_path = RESULTS_DIR / f"eval_summary{suffix}.json"
    report_path = RESULTS_DIR / f"eval_report{suffix}.md"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(
        json.dumps(results_by_mode, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    header = (
        f"<!-- provider={settings.llm_provider} fast={settings.fast_model} "
        f"reasoning={settings.reasoning_model} samples={len(samples)} -->\n"
    )
    markdown = header + format_ablation_markdown(results_by_mode)
    report_path.write_text(markdown, encoding="utf-8")

    print("\n" + markdown)
    print(f"Saved JSON -> {summary_path}")
    print(f"Saved Markdown -> {report_path}")


if __name__ == "__main__":
    asyncio.run(main())
