"""Shared Pydantic v2 data models for VN-ContractGuard."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

UserRole = Literal["employee", "freelancer", "employer"]
ContractType = Literal["labor_contract", "service_contract", "auto"]
Severity = Literal["LOW", "MEDIUM", "HIGH"]
ViolationType = Literal["ILLEGAL", "UNFAVORABLE", "SAFE"]
RAGStrategy = Literal["NO_RETRIEVAL", "SIMPLE_RAG", "AGENTIC_RAG"]
ClauseCategory = Literal[
    "probation_salary",
    "termination_penalty",
    "confidentiality_ip",
    "working_time_leave",
    "admin_general",
]

_LAW_SHORT_MAP: dict[str, str] = {
    "Bộ luật Lao động 2012": "BLLĐ 2012",
    "Bộ luật Lao động 2019": "BLLĐ 2019",
    "Bộ luật Dân sự 2015": "BLDS 2015",
    "Luật Thương mại 2005": "LTM 2005",
    "Luật Doanh nghiệp 2020": "LDN 2020",
    "Nghị định 145/2020/NĐ-CP": "NĐ 145/2020/NĐ-CP",
    "Nghị định 283/2026/NĐ-CP": "NĐ 283/2026/NĐ-CP",
    "Nghị định 293/2025/NĐ-CP": "NĐ 293/2025/NĐ-CP",
}


class Clause(BaseModel):
    """A single parsed contract clause."""

    clause_id: str
    title: str
    text: str
    category: ClauseCategory
    context: str = ""  # contract name and job title, stated outside this clause

    @property
    def context_note(self) -> str:
        return f"Bối cảnh hợp đồng: {self.context}\n" if self.context else ""


class LegalCitation(BaseModel):
    """A statutory citation supporting a finding."""

    law: str
    article: str
    summary: str
    content: str = ""
    score: float = 1.0
    law_short: str = ""
    source_url: str = ""
    edition: str = ""

    @property
    def resolved_law_short(self) -> str:
        if self.law_short:
            return self.law_short
        return _LAW_SHORT_MAP.get(self.law, self.law)

    @property
    def citation_key(self) -> str:
        """Standard evaluation key formatted as '<law_short> - <article>'."""
        return f"{self.resolved_law_short} - {self.article}"

    @property
    def prompt_text(self) -> str:
        """Citation with full statutory text, as shown to LLM agents."""
        return f"- {self.citation_key} ({self.summary}): {self.content or self.summary}"


class DebateSummary(BaseModel):
    """Summary of multi-agent debate on a flagged clause."""

    advocate_view: str
    counsel_view: str
    judge_verdict: str
    rounds: int = Field(ge=1)


class ClauseFinding(BaseModel):
    """Audit result for a single contract clause."""

    clause_id: str
    original_text: str
    category: ClauseCategory
    severity: Severity
    violation_type: ViolationType
    legal_citations: list[LegalCitation] = Field(default_factory=list)
    debate_summary: DebateSummary | None = None
    suggested_redline: str = ""
    confidence_score: float = Field(ge=0.0, le=1.0)
    rag_strategy_used: RAGStrategy
    self_corrected: bool = False


class TraceEvent(BaseModel):
    """Execution trace entry for observability."""

    step: str
    agent: str
    detail: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class AuditMetrics(BaseModel):
    """Quantitative metrics collected during an audit run."""

    latency_seconds: float = Field(ge=0.0)
    mcp_calls_total: int = Field(ge=0)
    mcp_calls_success: int = Field(ge=0)
    rag_retries_total: int = Field(ge=0)
    self_corrections: int = Field(ge=0)
    debate_triggered_count: int = Field(ge=0)
    estimated_tokens: int = Field(ge=0)


class AuditReport(BaseModel):
    """Complete audit report for a contract."""

    contract_type: ContractType
    user_role: UserRole
    safety_score: int = Field(ge=0, le=100)
    overall_risk: Severity
    illegal_count: int = Field(ge=0)
    unfavorable_count: int = Field(ge=0)
    safe_count: int = Field(ge=0)
    findings: list[ClauseFinding] = Field(default_factory=list)
    missing_mandatory_clauses: list[str] = Field(default_factory=list)
    reasoning_trace: list[TraceEvent] = Field(default_factory=list)
    metrics: AuditMetrics
    pii_masked_count: int = Field(default=0, ge=0)
