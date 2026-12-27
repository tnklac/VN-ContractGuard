"""Parallel Specialist Agents by ClauseCategory for VN-ContractGuard."""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.mcp_server.rules import extract_and_check_clause
from vn_contractguard.models import (
    Clause,
    ClauseCategory,
    ClauseFinding,
    ContractType,
    LegalCitation,
    Severity,
    TraceEvent,
    UserRole,
    ViolationType,
)
from vn_contractguard.rag.agentic_rag import AgenticRAG, RAGResult

PipelineMode = Literal["zero_shot", "simple_rag", "agentic_rag", "full"]

_SPECIALIST_NAMES: dict[ClauseCategory, str] = {
    "probation_salary": "ProbationSalarySpecialist",
    "termination_penalty": "TerminationPenaltySpecialist",
    "confidentiality_ip": "ConfidentialityIPSpecialist",
    "working_time_leave": "WorkingTimeLeaveSpecialist",
    "admin_general": "AdminGeneralSpecialist",
}

# Shared by every ablation mode so that modes differ only in the technique under test
LABEL_GUIDE = (
    "Định nghĩa nhãn:\n"
    "- ILLEGAL: trái quy định bắt buộc của pháp luật.\n"
    "- UNFAVORABLE: không trái luật nhưng gây bất lợi đáng kể cho vai trò người dùng.\n"
    "- SAFE: hợp pháp và không gây bất lợi đáng kể.\n"
    "suggested_redline phải là câu chữ thay thế hoàn chỉnh, dùng được ngay trong hợp đồng; "
    "nếu SAFE thì giữ nguyên điều khoản."
)


@dataclass
class SpecialistOutput:
    """Output from analyzing a single clause by its specialist agent."""

    finding: ClauseFinding
    rag_retries: int = 0
    rule_violations: list[dict[str, Any]] = field(default_factory=list)
    evidence: list[LegalCitation] = field(default_factory=list)
    trace: list[TraceEvent] = field(default_factory=list)


class SpecialistDispatcher:
    """Runs parallel specialist analysis across clauses according to pipeline mode."""

    def __init__(
        self,
        fast_llm: BaseLLMProvider,
        rag: AgenticRAG | None = None,
        mcp_client: MCPClientWrapper | None = None,
        max_rag_retries: int = 2,
    ) -> None:
        self.fast_llm = fast_llm
        self.rag = rag
        self.mcp_client = mcp_client
        self.max_rag_retries = max_rag_retries

    async def analyze_all(
        self,
        clauses: list[Clause],
        user_role: UserRole,
        contract_type: ContractType,
        mode: PipelineMode = "full",
    ) -> list[SpecialistOutput]:
        """Analyze all clauses in parallel using asyncio.gather."""
        tasks = [
            self.analyze_clause(
                clause=clause,
                user_role=user_role,
                contract_type=contract_type,
                mode=mode,
            )
            for clause in clauses
        ]
        return list(await asyncio.gather(*tasks))

    async def analyze_clause(
        self,
        clause: Clause,
        user_role: UserRole,
        contract_type: ContractType,
        mode: PipelineMode = "full",
    ) -> SpecialistOutput:
        """Analyze a single clause using the configured ablation mode."""
        agent_name = _SPECIALIST_NAMES.get(clause.category, "SpecialistAgent")
        trace: list[TraceEvent] = []

        if mode == "zero_shot":
            return await self._analyze_zero_shot(clause, user_role, contract_type, agent_name, trace)

        rag_result = await self._run_rag(clause, contract_type, mode)
        trace.extend(rag_result.trace)

        rule_violations: list[dict[str, Any]] = []
        if mode == "full":
            resolved_ct = contract_type if contract_type != "auto" else "labor_contract"
            if self.mcp_client is not None:
                rule_check = await self.mcp_client.call_tool(
                    "check_labor_rules",
                    {"clause_text": clause.text, "contract_type": resolved_ct},
                )
            else:
                rule_check = extract_and_check_clause(
                    clause.text,
                    contract_type=resolved_ct,
                )
            rule_violations = rule_check.get("violations", [])
            trace.append(
                TraceEvent(
                    step="mcp_rule_check",
                    agent=agent_name,
                    detail=f"[{clause.clause_id}] check_labor_rules found {len(rule_violations)} deterministic violations.",
                    metadata={"violations": [v.get("rule_id") for v in rule_violations]},
                )
            )

        citations_context = "\n".join(c.prompt_text for c in rag_result.citations)
        prompt = (
            f"Vai trò người dùng: {user_role}\n"
            f"Loại hợp đồng: {contract_type}\n"
            f"Nhóm điều khoản: {clause.category}\n"
            f"Điều khoản ({clause.clause_id}):\n{clause.text}\n\n"
            f"Căn cứ pháp lý truy xuất được:\n{citations_context or 'Không có'}\n\n"
            f"{LABEL_GUIDE}\n\n"
            "Hãy phân tích và trả về JSON gồm: violation_type (ILLEGAL|UNFAVORABLE|SAFE), "
            "severity (LOW|MEDIUM|HIGH), confidence_score (0.0-1.0), reason, suggested_redline."
        )
        raw_json = await self.fast_llm.generate(
            prompt=prompt,
            system_prompt=f"Bạn là {agent_name}, chuyên gia rà soát hợp đồng Việt Nam.",
            json_mode=True,
        )
        parsed = self._parse_llm_json(raw_json)

        violation_type: ViolationType = parsed["violation_type"]
        severity: Severity = parsed["severity"]
        confidence: float = parsed["confidence_score"]
        redline: str = parsed["suggested_redline"]
        citations = list(rag_result.citations)

        # Apply deterministic rule violations in full mode (prioritize exact statutory citations)
        if rule_violations:
            if violation_type != "ILLEGAL":
                redline = rule_violations[0].get("message", redline)
            violation_type = "ILLEGAL"
            severity = "HIGH"
            confidence = max(confidence, 0.94)
            verified_citations = [
                LegalCitation(
                    law=rv["law"],
                    law_short=rv["law_short"],
                    article=rv["article"],
                    summary=rv["message"],
                    score=1.0,
                )
                for rv in rule_violations
            ]
            seen_keys: set[str] = set()
            deduped: list[LegalCitation] = []
            for c in verified_citations:
                if c.citation_key not in seen_keys:
                    seen_keys.add(c.citation_key)
                    deduped.append(c)
            citations = deduped

        # Keep citations focused strictly on statutory violations (ILLEGAL)
        if violation_type == "ILLEGAL":
            citations = citations[:2]
        else:
            citations = []

        finding = ClauseFinding(
            clause_id=clause.clause_id,
            original_text=clause.text,
            category=clause.category,
            severity=severity,
            violation_type=violation_type,
            legal_citations=citations,
            debate_summary=None,
            suggested_redline=redline,
            confidence_score=round(min(max(confidence, 0.0), 1.0), 3),
            rag_strategy_used=rag_result.strategy_used,
            self_corrected=rag_result.self_corrected,
        )
        trace.append(
            TraceEvent(
                step="specialist_analysis",
                agent=agent_name,
                detail=(
                    f"[{clause.clause_id}] mode={mode} -> {finding.violation_type} "
                    f"(severity={finding.severity}, conf={finding.confidence_score})."
                ),
                metadata={"mode": mode, "violation_type": finding.violation_type},
            )
        )
        return SpecialistOutput(
            finding=finding,
            rag_retries=rag_result.retries,
            rule_violations=rule_violations,
            evidence=rag_result.citations,
            trace=trace,
        )

    async def _analyze_zero_shot(
        self,
        clause: Clause,
        user_role: UserRole,
        contract_type: ContractType,
        agent_name: str,
        trace: list[TraceEvent],
    ) -> SpecialistOutput:
        prompt = (
            f"Vai trò: {user_role} | Loại HĐ: {contract_type}\n"
            f"Điều khoản ({clause.clause_id}): {clause.text}\n\n"
            f"{LABEL_GUIDE}\n\n"
            "Trả về JSON: violation_type (ILLEGAL|UNFAVORABLE|SAFE), "
            "severity (LOW|MEDIUM|HIGH), confidence_score, reason, suggested_redline."
        )
        raw_json = await self.fast_llm.generate(
            prompt=prompt,
            system_prompt="Bạn là trợ lý rà soát hợp đồng cơ bản (zero-shot, không tra cứu).",
            json_mode=True,
        )
        parsed = self._parse_llm_json(raw_json)
        finding = ClauseFinding(
            clause_id=clause.clause_id,
            original_text=clause.text,
            category=clause.category,
            severity=parsed["severity"],
            violation_type=parsed["violation_type"],
            legal_citations=[],
            debate_summary=None,
            suggested_redline=parsed["suggested_redline"],
            confidence_score=parsed["confidence_score"],
            rag_strategy_used="NO_RETRIEVAL",
            self_corrected=False,
        )
        trace.append(
            TraceEvent(
                step="specialist_zero_shot",
                agent=agent_name,
                detail=f"[{clause.clause_id}] zero_shot -> {finding.violation_type} (no citations).",
            )
        )
        return SpecialistOutput(finding=finding, rag_retries=0, rule_violations=[], trace=trace)

    async def _run_rag(
        self,
        clause: Clause,
        contract_type: ContractType,
        mode: PipelineMode,
    ) -> RAGResult:
        if self.rag is None:
            return RAGResult(strategy_used="NO_RETRIEVAL", is_relevant=True)
        rag_mode: Literal["simple_rag", "agentic_rag"] = (
            "simple_rag" if mode == "simple_rag" else "agentic_rag"
        )
        return await self.rag.retrieve(
            clause=clause,
            contract_type=contract_type,
            mode=rag_mode,
            max_retries=self.max_rag_retries,
        )

    @staticmethod
    def _parse_llm_json(raw: str) -> dict[str, Any]:
        default = {
            "violation_type": "SAFE",
            "severity": "LOW",
            "confidence_score": 0.75,
            "reason": "",
            "suggested_redline": "Giữ nguyên nội dung điều khoản.",
        }
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError, ValueError):
            match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if not match:
                return default
            try:
                data = json.loads(match.group(0))
            except (json.JSONDecodeError, TypeError, ValueError):
                return default

        if isinstance(data, list):
            data = data[0] if data and isinstance(data[0], dict) else default
        if not isinstance(data, dict):
            return default

        vt = str(data.get("violation_type", "SAFE")).upper()
        if vt not in ("ILLEGAL", "UNFAVORABLE", "SAFE"):
            vt = "SAFE"
        sev = str(data.get("severity", "LOW")).upper()
        if sev not in ("LOW", "MEDIUM", "HIGH"):
            sev = "LOW"
        try:
            conf = float(data.get("confidence_score", 0.75))
        except (TypeError, ValueError):
            conf = 0.75

        return {
            "violation_type": vt,
            "severity": sev,
            "confidence_score": min(max(conf, 0.0), 1.0),
            "reason": str(data.get("reason", "")),
            "suggested_redline": str(data.get("suggested_redline", "Giữ nguyên nội dung điều khoản.")),
        }
