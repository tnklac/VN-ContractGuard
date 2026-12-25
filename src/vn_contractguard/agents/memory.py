"""Session memory and Follow-up Q&A agent grounded in AuditReport and MCP tools."""

from __future__ import annotations

from pydantic import BaseModel, Field

from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.llm.providers import HeuristicOfflineProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import AuditReport, ClauseFinding


class SessionMemory(BaseModel):
    """Stores the latest AuditReport, masked contract text, and Q&A history."""

    report: AuditReport | None = None
    masked_text: str = ""
    history: list[dict[str, str]] = Field(default_factory=list)

    def store_audit(self, report: AuditReport, masked_text: str) -> None:
        """Store a newly completed audit report and reset prior chat history."""
        self.report = report
        self.masked_text = masked_text
        self.history = []

    def add_turn(self, question: str, answer: str) -> None:
        """Append a user question and assistant answer to conversation history."""
        self.history.append({"question": question, "answer": answer})

    def clear(self) -> None:
        """Clear stored report and history."""
        self.report = None
        self.masked_text = ""
        self.history = []


class FollowUpAgent:
    """Answers follow-up questions grounded in SessionMemory and MCP legal tools."""

    def __init__(
        self,
        memory: SessionMemory,
        reasoning_llm: BaseLLMProvider,
        mcp_client: MCPClientWrapper | None = None,
    ) -> None:
        self.memory = memory
        self.reasoning_llm = reasoning_llm
        self.mcp_client = mcp_client

    async def answer(self, question: str) -> str:
        """Answer a follow-up question based on the audited contract and MCP law DB."""
        if self.memory.report is None:
            return "Chưa có báo cáo rà soát hợp đồng nào trong phiên làm việc. Vui lòng rà soát hợp đồng trước."

        report = self.memory.report
        matched = self._match_findings(question, report.findings)

        law_snippets: list[str] = []
        if self.mcp_client is not None:
            res = await self.mcp_client.call_tool(
                "search_law_db",
                {"query": question, "law_name": "all", "top_k": 2},
            )
            for item in res.get("results", []):
                law_snippets.append(
                    f"{item.get('law_short', item.get('law', ''))} - {item.get('article', '')}: "
                    f"{item.get('title', '')}"
                )

        if isinstance(self.reasoning_llm, HeuristicOfflineProvider):
            reply = self._build_grounded_heuristic_answer(question, report, matched, law_snippets)
        else:
            findings_ctx = "\n".join(
                f"- {f.clause_id} [{f.violation_type}/{f.severity}]: {f.original_text[:200]} | "
                f"Citations: {', '.join(c.citation_key for c in f.legal_citations) or 'N/A'} | "
                f"Redline: {f.suggested_redline}"
                for f in matched
            )
            history_ctx = "\n".join(
                f"User: {t['question']}\nAssistant: {t['answer']}"
                for t in self.memory.history[-4:]
            )
            prompt = (
                f"Báo cáo tổng quan: Điểm an toàn {report.safety_score}/100, "
                f"ILLEGAL={report.illegal_count}, UNFAVORABLE={report.unfavorable_count}, SAFE={report.safe_count}.\n"
                f"Điều khoản liên quan:\n{findings_ctx}\n\n"
                f"Tham khảo luật từ MCP:\n{chr(10).join(law_snippets) or 'Không có'}\n\n"
                f"Lịch sử hỏi đáp:\n{history_ctx or 'Chưa có'}\n\n"
                f"Câu hỏi người dùng: {question}"
            )
            reply = await self.reasoning_llm.generate(
                prompt=prompt,
                system_prompt="Bạn là trợ lý pháp lý VN-ContractGuard. Hãy trả lời chính xác, dẫn chiếu điều khoản và điều luật cụ thể.",
            )

        self.memory.add_turn(question, reply)
        return reply

    @staticmethod
    def _match_findings(question: str, findings: list[ClauseFinding]) -> list[ClauseFinding]:
        q_lower = question.lower()
        scored: list[tuple[int, ClauseFinding]] = []
        q_tokens = [tok for tok in q_lower.split() if len(tok) > 2]

        for f in findings:
            score = 0
            if f.clause_id.lower() in q_lower:
                score += 5
            text_lower = f.original_text.lower()
            score += sum(1 for tok in q_tokens if tok in text_lower)
            if f.violation_type != "SAFE":
                score += 1
            scored.append((score, f))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[:3]]

    @staticmethod
    def _build_grounded_heuristic_answer(
        question: str,
        report: AuditReport,
        matched: list[ClauseFinding],
        law_snippets: list[str],
    ) -> str:
        lines = [
            (
                f"Dựa trên báo cáo rà soát (Điểm an toàn: **{report.safety_score}/100**, "
                f"Mức rủi ro: **{report.overall_risk}**; ILLEGAL: {report.illegal_count}, "
                f"UNFAVORABLE: {report.unfavorable_count}, SAFE: {report.safe_count}):"
            ),
        ]
        if matched:
            lines.append("")
            lines.append("**Các điều khoản liên quan:**")
            for f in matched:
                cites = ", ".join(c.citation_key for c in f.legal_citations) or "Chưa có điều luật cụ thể"
                lines.append(
                    f"- **{f.clause_id} [{f.violation_type}]**: {f.suggested_redline} "
                    f"(Căn cứ: {cites})"
                )
        if law_snippets:
            lines.append("")
            lines.append(f"**Tham chiếu pháp lý bổ sung:** {'; '.join(law_snippets)}")
        if report.missing_mandatory_clauses and "thiếu" in question.lower():
            lines.append("")
            lines.append(
                f"**Nội dung bắt buộc còn thiếu:** {', '.join(report.missing_mandatory_clauses)}"
            )
        return "\n".join(lines)
