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
from vn_contractguard.agents.specialists import PipelineMode
from vn_contractguard.config import Settings, get_settings
from vn_contractguard.models import TraceEvent
from vn_contractguard.parser.document_parser import parse_document
from vn_contractguard.pipeline import ContractGuardPipeline

DATASET_DIR = Path(__file__).parent / "hdld_raw_20"
RESULTS_DIR = Path(__file__).parent / "results"
MODES: tuple[PipelineMode, ...] = ("zero_shot", "simple_rag", "agentic_rag", "full")
SEVERITY_ORDER = ("SAFE", "UNFAVORABLE", "ILLEGAL")

# One article: its worst label and every law cited for it
Article = tuple[str, set[str]]

_TRACE_CLAUSE_RE = re.compile(r"\[([^\]]+)\]")
_CLAUSE_ARTICLE_RE = re.compile(r"D(\d+)")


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


def load_article_categories() -> dict[str, dict[int, set[str]]]:
    """Read clause_labels.csv as {contract id: {article number: {expected categories}}}."""
    categories: dict[str, dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    with (DATASET_DIR / "clause_labels.csv").open(encoding="utf-8-sig", newline="") as file:
        for item in csv.DictReader(file):
            number = re.match(r"Điều (\d+)", item["clause_id"])
            if number and item.get("category"):
                categories[item["contract_id"]][int(number[1])].add(item["category"].strip())
    return {contract: dict(articles) for contract, articles in categories.items()}


def load_contract_labels() -> dict[str, str]:
    """Read labels.csv as {contract id: worst label}."""
    labels: dict[str, str] = {}
    with (DATASET_DIR / "labels.csv").open(encoding="utf-8-sig", newline="") as file:
        for item in csv.DictReader(file):
            contract_id = Path(item["file"]).stem
            labels[contract_id] = item["label"].strip()
    return labels


def _extract_clause_id(event: TraceEvent) -> str:
    """Extract clause_id from trace metadata or leading '[clause_id]' prefix in detail."""
    clause_id = event.metadata.get("clause_id")
    if isinstance(clause_id, str) and clause_id:
        return clause_id
    match = _TRACE_CLAUSE_RE.search(event.detail)
    return match.group(1) if match else ""


def _extract_article_number(clause_id: str) -> int | None:
    """Extract integer article number from a finding clause_id like 'D3' or 'D3-1'."""
    match = _CLAUSE_ARTICLE_RE.match(clause_id)
    return int(match.group(1)) if match else None


async def evaluate_mode(
    texts: dict[str, str],
    labels: dict[str, dict[int, Article]],
    mode: PipelineMode,
    settings: Settings,
    article_categories: dict[str, dict[int, set[str]]] | None = None,
    contract_labels: dict[str, str] | None = None,
    valid_citations: set[str] | None = None,
) -> dict[str, Any]:
    """Audit every contract in one mode and score Tier-1 and Tier-2 metrics."""
    started = time.perf_counter()
    article_categories = (
        article_categories if article_categories is not None else load_article_categories()
    )
    contract_labels = contract_labels if contract_labels is not None else load_contract_labels()
    valid_citations = valid_citations if valid_citations is not None else get_valid_citation_keys()

    truth: list[Article] = []
    predicted: list[Article] = []
    details: list[dict[str, Any]] = []

    expected_cats: list[set[str]] = []
    predicted_cats: list[set[str]] = []
    retrieved_cites_per_article: list[set[str]] = []

    expected_contract_ys: list[str] = []
    predicted_contract_ys: list[str] = []
    missing_mandatory_counts: list[int] = []

    rag_strategies: list[str] = []
    rewritten_clauses = 0
    self_corrected_clauses = 0
    rule_check_events: list[dict[str, Any]] = []
    debate_events: list[dict[str, Any]] = []
    debated_articles: list[tuple[str, str, str]] = []
    debate_triggered_total = 0
    pii_masked_total = 0
    missing = tokens = 0

    async with ContractGuardPipeline(settings=settings) as pipeline:
        for contract, text in texts.items():
            report = await pipeline.audit_text(text, "employee", "labor_contract", mode)
            pii_masked_total += report.pii_masked_count
            missing_mandatory_counts.append(len(report.missing_mandatory_clauses))
            rewritten_clauses += report.metrics.rag_retries_total
            self_corrected_clauses += report.metrics.self_corrections
            debate_triggered_total += report.metrics.debate_triggered_count

            for finding in report.findings:
                rag_strategies.append(finding.rag_strategy_used)

            # Contract-level worst predicted label
            if contract in contract_labels:
                worst_contract_label = max(
                    (f.violation_type for f in report.findings),
                    key=SEVERITY_ORDER.index,
                    default="SAFE",
                )
                expected_contract_ys.append(contract_labels[contract])
                predicted_contract_ys.append(worst_contract_label)

            # Collect trace-derived diagnostics for this contract
            rag_citations_by_article: dict[int, set[str]] = defaultdict(set)
            debate_by_clause: dict[str, tuple[str, str]] = {}
            for event in report.reasoning_trace:
                if event.step in ("rag_retrieve", "rag_rewrite"):
                    clause_id = _extract_clause_id(event)
                    art_num = _extract_article_number(clause_id)
                    if art_num is not None:
                        cites = event.metadata.get("citations", [])
                        if isinstance(cites, list):
                            rag_citations_by_article[art_num].update(str(c) for c in cites if c)
                elif event.step == "mcp_rule_check":
                    rule_check_events.append(event.metadata)
                elif event.step == "multi_agent_debate":
                    debate_events.append(event.metadata)
                    clause_id = _extract_clause_id(event)
                    initial = str(
                        event.metadata.get("initial_violation_type")
                        or event.metadata.get("before")
                        or ""
                    )
                    final = str(
                        event.metadata.get("final_violation_type")
                        or event.metadata.get("after")
                        or ""
                    )
                    if clause_id and initial and final:
                        debate_by_clause[clause_id] = (initial, final)

            # Group findings by article for classification, routing, and debate correction
            found = merge_by_article(
                [
                    (int(number[1]), f.violation_type, [c.citation_key for c in f.legal_citations])
                    for f in report.findings
                    if (number := _CLAUSE_ARTICLE_RE.match(f.clause_id))
                ]
            )
            pred_cats_by_article: dict[int, set[str]] = defaultdict(set)
            initial_labels_by_article: dict[int, list[str]] = defaultdict(list)
            final_labels_by_article: dict[int, list[str]] = defaultdict(list)
            debated_article_nums: set[int] = set()
            for finding in report.findings:
                art_num = _extract_article_number(finding.clause_id)
                if art_num is None:
                    continue
                pred_cats_by_article[art_num].add(finding.category)
                if finding.clause_id in debate_by_clause:
                    init_vt, final_vt = debate_by_clause[finding.clause_id]
                    debated_article_nums.add(art_num)
                else:
                    init_vt = final_vt = finding.violation_type
                initial_labels_by_article[art_num].append(init_vt)
                final_labels_by_article[art_num].append(final_vt)

            contract_exp_cats = article_categories.get(contract, {})
            for number, expected in labels[contract].items():
                # An article the system did not find gives the user no warning, same as SAFE
                actual = found.get(number, ("SAFE", set()))
                missing += number not in found
                truth.append(expected)
                predicted.append(actual)
                expected_cats.append(contract_exp_cats.get(number, set()))
                predicted_cats.append(pred_cats_by_article.get(number, set()))
                retrieved_cites_per_article.append(rag_citations_by_article.get(number, set()))

                if number in debated_article_nums:
                    init_art = max(initial_labels_by_article[number], key=SEVERITY_ORDER.index)
                    final_art = max(final_labels_by_article[number], key=SEVERITY_ORDER.index)
                    debated_articles.append((expected[0], init_art, final_art))

                details.append(
                    {
                        "contract": contract,
                        "article": number,
                        "label": expected[0],
                        "predicted": actual[0] if number in found else None,
                        "expected_citations": sorted(expected[1]),
                        "predicted_citations": sorted(actual[1]),
                        "expected_categories": sorted(contract_exp_cats.get(number, set())),
                        "predicted_categories": sorted(pred_cats_by_article.get(number, set())),
                        "retrieved_citations": sorted(rag_citations_by_article.get(number, set())),
                    }
                )
            print(f"  {contract}: score {report.safety_score}, {len(report.findings)} findings")

        mcp_calls_total = pipeline.mcp_client.mcp_calls_total
        mcp_calls_success = pipeline.mcp_client.mcp_calls_success
        for llm in (pipeline.graph.fast_llm, pipeline.graph.reasoning_llm):
            tokens += llm.total_prompt_tokens + llm.total_completion_tokens

    truth_labels = [t[0] for t in truth]
    truth_citations = [t[1] for t in truth]
    pred_labels = [p[0] for p in predicted]
    pred_citations = [p[1] for p in predicted]

    return {
        **compute_classification_metrics(truth_labels, pred_labels),
        **compute_citation_metrics(truth_citations, pred_citations),
        "hallucinated_citation_rate": compute_hallucinated_citation_rate(
            pred_citations, valid_citations
        ),
        **compute_routing_metrics(expected_cats, predicted_cats),
        "retrieval_recall": compute_retrieval_recall(
            truth_labels, truth_citations, retrieved_cites_per_article
        ),
        **compute_rag_diagnostics(rag_strategies, rewritten_clauses, self_corrected_clauses),
        **compute_mcp_diagnostics(mcp_calls_total, mcp_calls_success, rule_check_events),
        **compute_debate_diagnostics(
            debate_triggered_total,
            len(rag_strategies),
            debate_events,
            debated_articles,
        ),
        **compute_contract_rollup_metrics(
            expected_contract_ys, predicted_contract_ys, missing_mandatory_counts
        ),
        "pii_masked_total": pii_masked_total,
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
    article_categories = load_article_categories()
    contract_labels = load_contract_labels()
    valid_citations = get_valid_citation_keys()

    print("Reading the scanned contracts...")
    texts = {
        contract: parse_document(DATASET_DIR / "raw" / f"{contract}.pdf")
        for contract in args.contracts or labels
    }

    results: dict[str, dict[str, Any]] = {}
    for mode in args.modes:
        print(f"Mode {mode}, {len(texts)} contracts, {settings.fast_model}")
        results[mode] = await evaluate_mode(
            texts,
            labels,
            mode,
            settings,
            article_categories=article_categories,
            contract_labels=contract_labels,
            valid_citations=valid_citations,
        )

    RESULTS_DIR.mkdir(exist_ok=True)
    markdown = format_markdown(results, settings.fast_model, settings.reasoning_model)
    (RESULTS_DIR / "eval_report.md").write_text(markdown, encoding="utf-8")
    (RESULTS_DIR / "eval_summary.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n{markdown}\nSaved to {RESULTS_DIR}")


if __name__ == "__main__":
    asyncio.run(main())
