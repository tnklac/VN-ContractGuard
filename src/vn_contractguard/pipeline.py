"""High-level E2E ContractGuardPipeline facade."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from vn_contractguard.agents.graph import ContractAuditGraph
from vn_contractguard.agents.memory import FollowUpAgent, SessionMemory
from vn_contractguard.agents.specialists import PipelineMode
from vn_contractguard.config import Settings, get_settings
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import (
    AuditReport,
    Clause,
    ClauseFinding,
    ContractType,
    UserRole,
)
from vn_contractguard.parser.document_parser import classify_clause_category, parse_document


class ContractGuardPipeline:
    """High-level facade for auditing contracts, single clauses, and follow-up Q&A."""

    def __init__(
        self,
        settings: Settings | None = None,
        mcp_transport: Literal["in_process", "stdio"] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        transport = mcp_transport or self.settings.mcp_transport
        self.mcp_client = MCPClientWrapper(transport=transport, settings=self.settings)
        self.graph = ContractAuditGraph(mcp_client=self.mcp_client, settings=self.settings)
        self.memory = SessionMemory()
        self.followup_agent = FollowUpAgent(
            memory=self.memory,
            reasoning_llm=self.graph.reasoning_llm,
            mcp_client=self.mcp_client,
        )

    async def __aenter__(self) -> Self:
        await self.mcp_client.connect()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def close(self) -> None:
        """Close underlying MCP client resources if open."""
        await self.mcp_client.close()

    async def audit_text(
        self,
        text: str,
        user_role: UserRole = "employee",
        contract_type: ContractType = "auto",
        mode: PipelineMode = "full",
    ) -> AuditReport:
        """Audit raw Vietnamese contract text and store the result in SessionMemory."""
        report, masked_text = await self.graph.run(
            raw_text=text,
            user_role=user_role,
            contract_type=contract_type,
            mode=mode,
        )
        self.memory.store_audit(report=report, masked_text=masked_text)
        return report

    async def audit_file(
        self,
        file_path: str | Path,
        user_role: UserRole = "employee",
        contract_type: ContractType = "auto",
        mode: PipelineMode = "full",
    ) -> AuditReport:
        """Parse a PDF/DOCX/TXT/MD contract file and run the full audit pipeline."""
        text = parse_document(Path(file_path))
        return await self.audit_text(
            text=text,
            user_role=user_role,
            contract_type=contract_type,
            mode=mode,
        )

    async def audit_clause(
        self,
        clause_text: str,
        clause_id: str = "Điều 1",
        user_role: UserRole = "employee",
        contract_type: ContractType = "labor_contract",
        mode: PipelineMode = "full",
    ) -> ClauseFinding:
        """Audit a single clause directly (optimized for single-clause evaluation)."""
        category = classify_clause_category(clause_id, clause_text)
        clause = Clause(
            clause_id=clause_id,
            title=clause_id,
            text=clause_text,
            category=category,
        )
        specialist_out = await self.graph.dispatcher.analyze_clause(
            clause=clause,
            user_role=user_role,
            contract_type=contract_type,
            mode=mode,
        )
        finding = specialist_out.finding
        if mode == "full" and self.graph.debate.should_trigger(finding):
            finding, _ = await self.graph.debate.run(
                finding=finding,
                user_role=user_role,
                contract_type=contract_type,
                rule_violations=specialist_out.rule_violations,
                evidence=specialist_out.evidence,
            )
        return finding

    async def ask_followup(self, question: str) -> str:
        """Answer a follow-up question grounded in the last audited contract."""
        return await self.followup_agent.answer(question)
