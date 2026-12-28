"""LangGraph StateGraph Hybrid Orchestrator for VN-ContractGuard."""

from __future__ import annotations

import asyncio
import json
import time
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from vn_contractguard.agents.debate import MultiAgentDebate
from vn_contractguard.agents.specialists import (
    PipelineMode,
    SpecialistDispatcher,
    SpecialistOutput,
)
from vn_contractguard.config import Settings, get_settings
from vn_contractguard.llm.factory import get_llm_providers
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import (
    AuditMetrics,
    AuditReport,
    Clause,
    ClauseFinding,
    ContractType,
    Severity,
    TraceEvent,
    UserRole,
)
from vn_contractguard.parser.document_parser import (
    detect_contract_type,
    normalize_text,
    split_clauses,
)
from vn_contractguard.parser.pii_masker import PIIMasker
from vn_contractguard.rag.agentic_rag import AgenticRAG


class ContractAuditState(TypedDict, total=False):
    """State passed across LangGraph nodes during contract auditing."""

    raw_text: str
    masked_text: str
    pii_masked_count: int
    user_role: UserRole
    contract_type: ContractType
    mode: PipelineMode
    clauses: list[Clause]
    specialist_outputs: list[SpecialistOutput]
    findings: list[ClauseFinding]
    debate_triggered_count: int
    missing_mandatory_clauses: list[str]
    trace: list[TraceEvent]
    start_time: float
    report: AuditReport


class ContractAuditGraph:
    """LangGraph StateGraph orchestrating parse -> parallel specialists -> selective debate -> report."""

    def __init__(
        self,
        mcp_client: MCPClientWrapper,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.mcp_client = mcp_client
        self.fast_llm, self.reasoning_llm = get_llm_providers(self.settings)
        self.rag = AgenticRAG(mcp_client=self.mcp_client, fast_llm=self.fast_llm)
        self.dispatcher = SpecialistDispatcher(
            fast_llm=self.fast_llm,
            rag=self.rag,
            mcp_client=self.mcp_client,
            max_rag_retries=self.settings.max_rag_retries,
        )
        self.debate = MultiAgentDebate(
            fast_llm=self.fast_llm,
            reasoning_llm=self.reasoning_llm,
            max_rounds=self.settings.max_debate_rounds,
            mcp_client=self.mcp_client,
        )
        self.pii_masker = PIIMasker()
        self._graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(ContractAuditState)
        builder.add_node("parse_and_mask", self._node_parse_and_mask)
        builder.add_node("parallel_specialist_analysis", self._node_parallel_specialists)
        builder.add_node("selective_debate", self._node_selective_debate)
        builder.add_node("synthesize_report", self._node_synthesize_report)

        builder.add_edge(START, "parse_and_mask")
        builder.add_edge("parse_and_mask", "parallel_specialist_analysis")
        builder.add_edge("parallel_specialist_analysis", "selective_debate")
        builder.add_edge("selective_debate", "synthesize_report")
        builder.add_edge("synthesize_report", END)
        return builder.compile()

    async def run(
        self,
        raw_text: str,
        user_role: UserRole = "employee",
        contract_type: ContractType = "auto",
        mode: PipelineMode = "full",
    ) -> tuple[AuditReport, str]:
        """Execute the LangGraph audit workflow and return (AuditReport, masked_text)."""
        initial_state: ContractAuditState = {
            "raw_text": raw_text,
            "user_role": user_role,
            "contract_type": contract_type,
            "mode": mode,
            "trace": [],
            "start_time": time.perf_counter(),
        }
        final_state = await self._graph.ainvoke(initial_state)
        return final_state["report"], final_state.get("masked_text", raw_text)

    async def _node_parse_and_mask(self, state: ContractAuditState) -> dict:
        raw_text = normalize_text(state["raw_text"])
        masked_text, pii_count, _mapping = self.pii_masker.mask(raw_text)
        contract_type = state["contract_type"]
        if contract_type == "auto":
            contract_type = detect_contract_type(masked_text)
        clauses = split_clauses(masked_text)

        trace = list(state.get("trace", []))
        trace.append(
            TraceEvent(
                step="parse_and_mask",
                agent="ParserAgent",
                detail=(
                    f"Detected contract_type={contract_type}, split {len(clauses)} clause(s), "
                    f"masked {pii_count} PII item(s)."
                ),
                metadata={"clauses": len(clauses), "pii_masked": pii_count},
            )
        )
        return {
            "masked_text": masked_text,
            "pii_masked_count": pii_count,
            "contract_type": contract_type,
            "clauses": clauses,
            "trace": trace,
        }

    async def _node_parallel_specialists(self, state: ContractAuditState) -> dict:
        outputs = await self.dispatcher.analyze_all(
            clauses=state["clauses"],
            user_role=state["user_role"],
            contract_type=state["contract_type"],
            mode=state["mode"],
        )
        trace = list(state.get("trace", []))
        for out in outputs:
            trace.extend(out.trace)
        return {
            "specialist_outputs": outputs,
            "findings": [o.finding for o in outputs],
            "trace": trace,
        }

    async def _node_selective_debate(self, state: ContractAuditState) -> dict:
        outputs = state["specialist_outputs"]
        trace = list(state.get("trace", []))

        if state["mode"] != "full":
            return {
                "findings": [o.finding for o in outputs],
                "debate_triggered_count": 0,
                "trace": trace,
            }

        async def _maybe_debate(clause: Clause, out: SpecialistOutput):
            if not self.debate.should_trigger(out.finding):
                return out.finding, [], False
            updated, d_trace = await self.debate.run(
                finding=out.finding,
                user_role=state["user_role"],
                contract_type=state["contract_type"],
                rule_violations=out.rule_violations,
                evidence=out.evidence,
                context_note=clause.context_note,
            )
            return updated, d_trace, True

        results = await asyncio.gather(*map(_maybe_debate, state["clauses"], outputs))
        final_findings: list[ClauseFinding] = []
        debate_count = 0
        for finding, d_trace, triggered in results:
            final_findings.append(finding)
            trace.extend(d_trace)
            if triggered:
                debate_count += 1

        return {
            "findings": final_findings,
            "debate_triggered_count": debate_count,
            "trace": trace,
        }

    async def _node_synthesize_report(self, state: ContractAuditState) -> dict:
        findings = state["findings"]
        outputs = state["specialist_outputs"]
        contract_type = state["contract_type"]
        trace = list(state.get("trace", []))

        missing = await self._check_missing_mandatory_clauses(
            masked_text=state["masked_text"],
            contract_type=contract_type,
        )

        illegal_count = sum(1 for f in findings if f.violation_type == "ILLEGAL")
        unfavorable_count = sum(1 for f in findings if f.violation_type == "UNFAVORABLE")
        safe_count = sum(1 for f in findings if f.violation_type == "SAFE")

        # A long article is split into parts ("D3-1", "D3-2"): deduct once, for its worst part
        points = {"ILLEGAL": 25, "UNFAVORABLE": 10, "SAFE": 0}
        article_penalty: dict[str, int] = {}
        for f in findings:
            article = f.clause_id.split("-")[0]
            article_penalty[article] = max(
                article_penalty.get(article, 0), points[f.violation_type]
            )
        penalty = sum(article_penalty.values()) + min(len(missing), 3) * 3
        safety_score = max(0, min(100, 100 - penalty))

        overall_risk: Severity = "LOW"
        if illegal_count > 0 or safety_score < 60:
            overall_risk = "HIGH"
        elif unfavorable_count > 0 or safety_score < 85:
            overall_risk = "MEDIUM"

        elapsed = max(0.0, time.perf_counter() - state["start_time"])
        rag_retries_total = sum(o.rag_retries for o in outputs)
        self_corrections = sum(1 for f in findings if f.self_corrected)
        debate_count = state.get("debate_triggered_count", 0)
        est_tokens = max(
            100,
            len(state["masked_text"]) // 3 + len(findings) * 220 + debate_count * 350,
        )

        metrics = AuditMetrics(
            latency_seconds=round(elapsed, 4),
            mcp_calls_total=self.mcp_client.mcp_calls_total,
            mcp_calls_success=self.mcp_client.mcp_calls_success,
            rag_retries_total=rag_retries_total,
            self_corrections=self_corrections,
            debate_triggered_count=debate_count,
            estimated_tokens=est_tokens,
        )

        trace.append(
            TraceEvent(
                step="synthesize_report",
                agent="ReportSynthesizer",
                detail=(
                    f"Safety score={safety_score}/100, risk={overall_risk}, "
                    f"ILLEGAL={illegal_count}, UNFAVORABLE={unfavorable_count}, SAFE={safe_count}."
                ),
            )
        )

        report = AuditReport(
            contract_type=contract_type,
            user_role=state["user_role"],
            safety_score=safety_score,
            overall_risk=overall_risk,
            illegal_count=illegal_count,
            unfavorable_count=unfavorable_count,
            safe_count=safe_count,
            findings=findings,
            missing_mandatory_clauses=missing,
            reasoning_trace=trace,
            metrics=metrics,
            pii_masked_count=state["pii_masked_count"],
        )
        return {"report": report, "trace": trace, "missing_mandatory_clauses": missing}

    async def _check_missing_mandatory_clauses(
        self,
        masked_text: str,
        contract_type: ContractType,
    ) -> list[str]:
        uri = (
            "law://checklists/service_contract"
            if contract_type == "service_contract"
            else "law://checklists/labor_contract"
        )
        raw = await self.mcp_client.read_resource(uri)
        try:
            data = json.loads(raw)
            mandatory: list[str] = data.get("mandatory_clauses", [])
        except (json.JSONDecodeError, TypeError, ValueError, AttributeError):
            return []

        lower = masked_text.lower()
        keyword_checks = {
            "lương": ("lương", "thù lao"),
            "thời hạn": ("thời hạn", "ngày", "tháng", "năm"),
            "bảo hiểm": ("bảo hiểm", "bhxh", "bhyt"),
            "thời giờ": ("giờ làm việc", "thời giờ", "nghỉ phép", "nghỉ"),
            "công việc": ("công việc", "phạm vi", "dịch vụ", "vị trí"),
            "nghiệm thu": ("nghiệm thu", "bàn giao"),
            "bảo mật": ("bảo mật", "nda"),
            "sở hữu trí tuệ": ("sở hữu trí tuệ", "bản quyền"),
        }
        missing: list[str] = []
        for item in mandatory:
            item_lower = item.lower()
            matched = False
            for key, syns in keyword_checks.items():
                if key in item_lower and any(s in lower for s in syns):
                    matched = True
                    break
            if not matched:
                # Check if at least 2 meaningful words appear in the contract
                words = [w for w in item_lower.replace(",", "").split() if len(w) > 3]
                if words and sum(1 for w in words if w in lower) >= 2:
                    matched = True
            if not matched:
                missing.append(item)
        return missing
