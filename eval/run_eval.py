"""Run whole contracts through the system and score each article against the labels.

Input: the 20 scanned contracts in eval/hdld_raw_20 (create them with restore_pdfs.py first).
The labels were proposed by AI, so a score is agreement with those labels, not legal accuracy.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval.metrics import (
    compute_citation_metrics,
    compute_classification_metrics,
    format_markdown,
)
from vn_contractguard.agents.specialists import PipelineMode
from vn_contractguard.config import Settings, get_settings
from vn_contractguard.parser.document_parser import parse_document
from vn_contractguard.pipeline import ContractGuardPipeline

DATASET_DIR = Path(__file__).parent / "hdld_raw_20"
RESULTS_DIR = Path(__file__).parent / "results"
MODES: tuple[PipelineMode, ...] = ("zero_shot", "simple_rag", "agentic_rag", "full")
SEVERITY_ORDER = ("SAFE", "UNFAVORABLE", "ILLEGAL")

# One article: its worst label and every law cited for it
Article = tuple[str, set[str]]


def merge_by_article(rows: list[tuple[int, str, list[str]]]) -> dict[int, Article]:
    """Merge the parts of an article ("Điều 3.1", "Điều 3.2"): the worst label wins."""
    merged: dict[int, Article] = {}
    for number, label, citations in rows:
        old_label, old_citations = merged.get(number, ("SAFE", set()))
        worst = max(old_label, label, key=SEVERITY_ORDER.index)
        merged[number] = (worst, old_citations | set(citations))
    return merged


def load_labels() -> dict[str, dict[int, Article]]:
    """Read clause_labels.csv as {contract id: {article number: (label, citations)}}."""
    rows: dict[str, list[tuple[int, str, list[str]]]] = defaultdict(list)
    with (DATASET_DIR / "clause_labels.csv").open(encoding="utf-8-sig", newline="") as file:
        for item in csv.DictReader(file):
            number = re.match(r"Điều (\d+)", item["clause_id"])
            if number:  # the only other label is an appendix, which has no article number
                citations = [c for c in item["legal_citations"].split("; ") if c]
                rows[item["contract_id"]].append(
                    (int(number[1]), item["violation_type"], citations)
                )
    return {contract: merge_by_article(items) for contract, items in rows.items()}


async def evaluate_mode(
    texts: dict[str, str],
    labels: dict[str, dict[int, Article]],
    mode: PipelineMode,
    settings: Settings,
) -> dict[str, Any]:
    """Audit every contract in one mode and score the findings article by article."""
    started = time.perf_counter()
    truth: list[Article] = []
    predicted: list[Article] = []
    details: list[dict[str, Any]] = []
    missing = tokens = 0

    async with ContractGuardPipeline(settings=settings) as pipeline:
        for contract, text in texts.items():
            report = await pipeline.audit_text(text, "employee", "labor_contract", mode)
            found = merge_by_article(
                [
                    (int(number[1]), f.violation_type, [c.citation_key for c in f.legal_citations])
                    for f in report.findings
                    if (number := re.match(r"D(\d+)", f.clause_id))
                ]
            )
            for number, expected in labels[contract].items():
                # An article the system did not find gives the user no warning, same as SAFE
                actual = found.get(number, ("SAFE", set()))
                missing += number not in found
                truth.append(expected)
                predicted.append(actual)
                details.append(
                    {
                        "contract": contract,
                        "article": number,
                        "label": expected[0],
                        "predicted": actual[0] if number in found else None,
                        "expected_citations": sorted(expected[1]),
                        "predicted_citations": sorted(actual[1]),
                    }
                )
            print(f"  {contract}: score {report.safety_score}, {len(report.findings)} findings")
        for llm in (pipeline.graph.fast_llm, pipeline.graph.reasoning_llm):
            tokens += llm.total_prompt_tokens + llm.total_completion_tokens

    return {
        **compute_classification_metrics([t[0] for t in truth], [p[0] for p in predicted]),
        **compute_citation_metrics([t[1] for t in truth], [p[1] for p in predicted]),
        "contracts": len(texts),
        "articles": len(truth),
        "articles_not_found": missing,
        "total_tokens": tokens,
        "seconds": round(time.perf_counter() - started, 1),
        "details": details,
    }


def parse_args() -> argparse.Namespace:
    cfg = get_settings()
    parser = argparse.ArgumentParser(description="Score the system on 20 whole contracts.")
    parser.add_argument(
        "--provider", choices=["gemini", "openai", "ollama"], default=cfg.llm_provider
    )
    parser.add_argument("--fast-model", default=cfg.fast_model)
    parser.add_argument("--reasoning-model", default=cfg.reasoning_model)
    parser.add_argument("--contracts", nargs="+", help="Only these, e.g. HD01 HD05 (default: all).")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=["full"])
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    settings = get_settings().model_copy(
        update={
            "llm_provider": args.provider,
            "fast_model": args.fast_model,
            "reasoning_model": args.reasoning_model,
        }
    )
    labels = load_labels()
    print("Reading the scanned contracts...")
    texts = {
        contract: parse_document(DATASET_DIR / "raw" / f"{contract}.pdf")
        for contract in args.contracts or labels
    }

    results: dict[str, dict[str, Any]] = {}
    for mode in args.modes:
        print(f"Mode {mode}, {len(texts)} contracts, {settings.fast_model}")
        results[mode] = await evaluate_mode(texts, labels, mode, settings)

    RESULTS_DIR.mkdir(exist_ok=True)
    markdown = format_markdown(results, settings.fast_model, settings.reasoning_model)
    (RESULTS_DIR / "eval_report.md").write_text(markdown, encoding="utf-8")
    (RESULTS_DIR / "eval_summary.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n{markdown}\nSaved to {RESULTS_DIR}")


if __name__ == "__main__":
    asyncio.run(main())
