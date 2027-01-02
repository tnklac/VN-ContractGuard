"""Multi-Agent Debate (Advocate vs Corporate Counsel -> Judge) with Citation Guardrail."""

from __future__ import annotations

import json
import re
from typing import Any

from vn_contractguard.agents.specialists import LABEL_GUIDE
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import (
    ClauseFinding,
    ContractType,
    DebateSummary,
    LegalCitation,
    TraceEvent,
    UserRole,
)
from vn_contractguard.rag.agentic_rag import _strip_clause_heading

_BREVITY = " Trả lời tối đa 120 từ, văn xuôi, không dùng bảng hay tiêu đề."

_EMPTY_TOOL_ERROR_SENTINELS = frozenset(
    {
        "",
        "none",
        "null",
        "n/a",
        "na",
        "nil",
        "false",
        "không",
        "khong",
        "không có",
        "khong co",
        "không có lỗi",
        "khong co loi",
        "không có lỗi công cụ",
        "khong co loi cong cu",
        "công cụ đúng",
        "cong cu dung",
    }
)


class MultiAgentDebate:
    """Selective multi-agent debate to resolve edge cases and enforce Citation Guardrail."""

    def __init__(
        self,
        fast_llm: BaseLLMProvider,
        reasoning_llm: BaseLLMProvider,
        max_rounds: int = 2,
        mcp_client: MCPClientWrapper | None = None,
    ) -> None:
        self.fast_llm = fast_llm
        self.reasoning_llm = reasoning_llm
        self.max_rounds = max_rounds
        self.mcp_client = mcp_client

    def should_trigger(self, finding: ClauseFinding) -> bool:
        """Trigger debate selectively for non-SAFE findings or genuinely uncertain SAFE findings."""
        return finding.violation_type != "SAFE" or finding.confidence_score < 0.70

    async def run(
        self,
        finding: ClauseFinding,
        user_role: UserRole,
        contract_type: ContractType,
        rule_violations: list[dict[str, Any]] | None = None,
        evidence: list[LegalCitation] | None = None,
        context_note: str = "",
    ) -> tuple[ClauseFinding, list[TraceEvent]]:
        """Run Advocate vs Corporate Counsel -> Judge debate and enforce Citation Guardrail."""
        rule_violations = rule_violations or []
        evidence = evidence or []
        trace: list[TraceEvent] = []

        if not self.should_trigger(finding):
            return finding, trace

        law_context = "\n".join(c.prompt_text for c in evidence) or "Không có"
        rule_context = (
            "\n".join(f"- {rv['citation_key']}: {rv['message']}" for rv in rule_violations)
            or "Không có"
        )
        shared_context = (
            f"{context_note}"
            f"Căn cứ pháp lý truy xuất được:\n{law_context}\n"
            f"Vi phạm do công cụ kiểm tra số liệu phát hiện:\n{rule_context}\n"
        )

        rounds = 0
        advocate_view = ""
        counsel_view = ""
        transcript_parts: list[str] = []

        advocate_stance = (
            "Hãy nêu lập luận ngắn gọn cảnh báo rủi ro pháp lý, nguy cơ điều khoản vô hiệu hoặc bị xử phạt hành chính cho doanh nghiệp."
            if user_role == "employer"
            else "Hãy nêu lập luận ngắn gọn từ góc độ Advocate để bảo vệ quyền lợi hợp pháp cho vai trò này."
        )

        for r in range(1, self.max_rounds + 1):
            rounds = r
            advocate_prompt = (
                f"[Vòng {r}] Vai trò cần bảo vệ: {user_role}. Loại HĐ: {contract_type}.\n"
                f"Điều khoản ({finding.clause_id}): {finding.original_text}\n"
                f"Đánh giá ban đầu: {finding.violation_type} ({finding.severity}).\n"
                f"{shared_context}"
            )
            if counsel_view:
                advocate_prompt += (
                    f"Phản biện của CorporateCounsel ở vòng trước: {counsel_view}\n"
                    "Hãy phản hồi trực tiếp phản biện này: điểm nào đúng, điểm nào sai và vì sao.\n"
                )
            advocate_prompt += advocate_stance + _BREVITY
            advocate_view = await self.fast_llm.generate(
                prompt=advocate_prompt,
                system_prompt="Bạn là AdvocateAgent bảo vệ quyền lợi người dùng.",
            )

            counsel_prompt = (
                f"[Vòng {r}] Kiểm tra ngoại lệ pháp lý & thông lệ thị trường cho điều khoản:\n"
                f"{finding.original_text}\n"
                f"{shared_context}"
                f"Lập luận Advocate: {advocate_view}\n"
                "Hãy kiểm tra xem có ngoại lệ hợp pháp nào không (chức danh quản lý, loại hợp đồng dân sự/thương mại, "
                "ngưỡng trần/sàn luật định, ngành nghề đặc thù, hoặc câu phủ định hành vi bị cấm)."
                + _BREVITY
            )
            if r < self.max_rounds and not rule_violations:
                counsel_prompt += (
                    " Nếu bạn hoàn toàn đồng thuận với Advocate và không có ngoại lệ pháp lý nào để phản biện thêm, "
                    "hãy kết thúc bằng thẻ [ĐỒNG THUẬN]."
                )
            counsel_view = await self.fast_llm.generate(
                prompt=counsel_prompt,
                system_prompt="Bạn là CorporateCounselAgent kiểm tra ngoại lệ pháp lý và tránh báo động giả.",
            )
            consensus = (
                r < self.max_rounds
                and not rule_violations
                and "[ĐỒNG THUẬN]" in counsel_view.upper()
            )
            if consensus:
                counsel_view = re.sub(r"\s*\[ĐỒNG THUẬN\]\s*", " ", counsel_view, flags=re.IGNORECASE).strip()
            transcript_parts.append(
                f"[Vòng {r}] AdvocateAgent: {advocate_view}\n"
                f"[Vòng {r}] CorporateCounselAgent: {counsel_view}"
            )
            if consensus:
                break

        debate_transcript = "\n".join(transcript_parts)
        judge_prompt = (
            f"Vai trò người dùng: {user_role}. Loại HĐ: {contract_type}.\n"
            f"Điều khoản ({finding.clause_id}): {finding.original_text}\n"
            f"{shared_context}"
            f"Đánh giá chuyên viên: {finding.violation_type} ({finding.severity})\n"
            f"Biên bản tranh luận:\n{debate_transcript}\n"
            f"{LABEL_GUIDE}\n"
            "Nguyên tắc phán xử của Judge:\n"
            "1. Giữ ILLEGAL khi có vi phạm trực tiếp: nếu câu chữ điều khoản vượt trần, thấp hơn sàn, "
            "hoặc tước bỏ/hạn chế quyền bắt buộc theo điều luật hiện hành trong Căn cứ pháp lý truy xuất được, "
            "PHẢI giữ ILLEGAL và chọn đúng 1-2 mã điều luật bị vi phạm. KHÔNG hạ ILLEGAL xuống UNFAVORABLE "
            "chỉ vì lý do 'thông lệ thị trường', 'hai bên tự thỏa thuận' hay 'nội quy công ty có thể bổ sung sau'.\n"
            "2. Chỉ hạ ILLEGAL xuống UNFAVORABLE/SAFE nếu CorporateCounsel chỉ ra được ngoại lệ hợp pháp "
            "có thật ngay trong câu chữ điều khoản (ví dụ câu phủ định hành vi bị cấm, đúng đối tượng ngoại lệ luật định) "
            "hoặc thực sự không có điều luật nào trong căn cứ bị vi phạm trực tiếp.\n"
            "3. Giữ UNFAVORABLE nếu điều khoản bất lợi một chiều, mơ hồ về quyền/nghĩa vụ định lượng hoặc "
            "trao quyền tùy nghi cho bên còn lại; ngược lại, các điều khoản hành chính/thi hành chuẩn mẫu "
            "(hiệu lực, số bản sao, hoặc dẫn chiếu chung tới pháp luật lao động, thỏa ước tập thể, nội quy "
            "hợp pháp mà không tước bỏ hay hạn chế quyền cụ thể nào) PHẢI phán quyết là SAFE, không nâng lên "
            "UNFAVORABLE chỉ vì không đính kèm toàn văn nội quy.\n"
            "Hãy tổng hợp phán quyết cuối cùng dưới dạng JSON: "
            "violation_type (chỉ nhận ILLEGAL|UNFAVORABLE|SAFE), severity (chỉ nhận LOW|MEDIUM|HIGH), "
            "confidence_score (0.0-1.0), judge_verdict (lý do, tối đa 80 từ, tiếng Việt dễ hiểu cho người "
            "không rành luật, không dùng mã tiếng Anh như ILLEGAL), suggested_redline."
        )
        law_catalog: dict[str, LegalCitation] = {}
        if rule_violations:
            judge_prompt += (
                "\nCông cụ so sánh số liệu chính xác nhưng có thể đọc nhầm câu chữ của điều khoản. "
                "Thêm khóa tool_error: nếu mọi vi phạm công cụ nêu đều do đọc nhầm, trích đúng cụm từ bị đọc nhầm "
                "và giải thích; nếu còn ít nhất một vi phạm đúng, để chuỗi rỗng và giữ violation_type là ILLEGAL."
            )
        elif self.mcp_client:
            law_catalog = await self._load_law_catalog(
                finding.original_text,
                seed_citations=[*evidence, *finding.legal_citations],
            )
            titles = "\n".join(f"{key}: {c.summary}" for key, c in law_catalog.items())
            judge_prompt += (
                "\nThêm khóa citations: mảng 1-2 mã điều luật mà điều khoản trực tiếp vi phạm "
                "(BẮT BUỘC điền nếu phán quyết ILLEGAL; ưu tiên kiểm tra các điều ở đầu danh mục từ RAG), "
                "chép đúng mã trong danh mục dưới đây; để mảng rỗng nếu không có điều nào áp dụng trực tiếp.\n"
                f"Danh mục điều luật:\n{titles}"
            )
        judge_raw = await self.reasoning_llm.generate(
            prompt=judge_prompt,
            system_prompt=(
                "Bạn là JudgeAgent (Reasoning tier) đưa ra phán quyết cuối cùng công bằng, chính xác "
                "và bám sát điều luật bắt buộc hiện hành."
            ),
            json_mode=True,
        )

        final_vt = finding.violation_type
        final_sev = finding.severity
        final_conf = finding.confidence_score
        final_redline = finding.suggested_redline
        citations = finding.legal_citations or evidence[:2]
        judge_verdict = f"Giữ nguyên đánh giá {final_vt} sau tranh luận {rounds} vòng."

        tool_error = ""
        parsed_judge = self._try_parse_json(judge_raw)
        if parsed_judge:
            judge_verdict = str(
                parsed_judge.get("reason") or parsed_judge.get("judge_verdict") or judge_verdict
            )
            raw_vt = str(parsed_judge.get("violation_type", "")).upper()
            if raw_vt in ("ILLEGAL", "UNFAVORABLE", "SAFE"):
                final_vt = raw_vt
            raw_sev = str(parsed_judge.get("severity", "")).upper()
            if raw_sev in ("LOW", "MEDIUM", "HIGH"):
                final_sev = raw_sev
            if "confidence_score" in parsed_judge:
                try:
                    final_conf = float(parsed_judge["confidence_score"])
                except (TypeError, ValueError):
                    pass
            raw_redline = str(parsed_judge.get("suggested_redline", "")).strip()
            if raw_redline:
                final_redline = raw_redline
            tool_error = self._normalize_tool_error(
                parsed_judge.get("tool_error"),
                finding.original_text,
            )
            chosen = parsed_judge.get("citations")
            if law_catalog and isinstance(chosen, list):
                # Only articles that exist in the law store are accepted
                keys = [str(key).split(":")[0].strip() for key in chosen]
                citations = [law_catalog[key] for key in keys if key in law_catalog][:2]

        if rule_violations and tool_error and final_vt != "ILLEGAL":
            # Judge may only overturn the rule tool by naming the phrase it misread
            judge_verdict = f"Bác cảnh báo của công cụ do đọc nhầm câu chữ: {tool_error}"
        elif rule_violations:
            if final_vt != "ILLEGAL":
                judge_verdict = (
                    f"Điều khoản trái quy định: {rule_violations[0].get('message')} "
                    f"(Căn cứ {rule_violations[0].get('citation_key')})"
                )
            final_vt = "ILLEGAL"
            final_sev = "HIGH"
            final_conf = max(final_conf, 0.95)

        # Citation Guardrail: every ILLEGAL finding MUST have >= 1 verified LegalCitation
        if final_vt != "ILLEGAL":
            citations = []
        if final_vt == "ILLEGAL" and len(citations) == 0:
            final_vt = "UNFAVORABLE"
            final_sev = "MEDIUM"
            final_conf = min(final_conf, 0.72)
            judge_verdict = (
                "Hạ từ trái luật xuống bất lợi, vì kho luật không có điều nào áp dụng trực tiếp. "
                f"Nhận định của Judge: {judge_verdict}"
            )

        updated = finding.model_copy(
            update={
                "violation_type": final_vt,
                "severity": final_sev,
                "confidence_score": round(min(max(final_conf, 0.0), 1.0), 3),
                "suggested_redline": final_redline,
                "legal_citations": citations,
                "debate_summary": DebateSummary(
                    advocate_view=advocate_view.strip(),
                    counsel_view=counsel_view.strip(),
                    judge_verdict=judge_verdict.strip(),
                    rounds=rounds,
                ),
            }
        )
        trace.append(
            TraceEvent(
                step="multi_agent_debate",
                agent="JudgeAgent",
                detail=(
                    f"[{finding.clause_id}] Debate ({rounds} round(s)): "
                    f"{finding.violation_type} -> {updated.violation_type}."
                ),
                metadata={
                    "clause_id": finding.clause_id,
                    "before": finding.violation_type,
                    "after": updated.violation_type,
                    "initial_violation_type": finding.violation_type,
                    "final_violation_type": updated.violation_type,
                    "rounds": rounds,
                },
            )
        )
        return updated, trace

    async def _load_law_catalog(
        self,
        query: str,
        seed_citations: list[LegalCitation] | None = None,
    ) -> dict[str, LegalCitation]:
        """Relevant articles keyed by citation key, seeded with RAG evidence so Judge never loses them."""
        assert self.mcp_client is not None
        catalog: dict[str, LegalCitation] = {}
        for citation in seed_citations or []:
            catalog.setdefault(citation.citation_key, citation)

        clean_query = _strip_clause_heading(query)
        raw = await self.mcp_client.call_tool("search_law_db", {"query": clean_query, "top_k": 40})
        for item in raw["results"]:
            citation = LegalCitation(
                law=item["law"],
                law_short=item["law_short"],
                source_url=item.get("source_url", ""),
                edition=item.get("edition", ""),
                article=item["article"],
                summary=item["title"],
                content=item["content"],
            )
            catalog.setdefault(citation.citation_key, citation)
        return catalog

    @staticmethod
    def _normalize_tool_error(raw: Any, clause_text: str) -> str:
        """Accept tool_error only when it is non-sentinel and grounded in clause_text."""
        text = str(raw or "").strip()
        cleaned = re.sub(r"[\s.,;:!?\"'`\-]+", " ", text.lower()).strip()
        if cleaned in _EMPTY_TOOL_ERROR_SENTINELS or len(cleaned) < 12:
            return ""

        clause_tokens = re.findall(r"[0-9a-zà-ỹ]+", clause_text.lower())
        error_lower = text.lower()
        numeric_tokens = [t for t in clause_tokens if any(ch.isdigit() for ch in t)]
        if any(num in error_lower for num in numeric_tokens):
            return text
        bigrams = [
            f"{clause_tokens[i]} {clause_tokens[i + 1]}"
            for i in range(len(clause_tokens) - 1)
            if len(clause_tokens[i]) >= 2 and len(clause_tokens[i + 1]) >= 2
        ]
        if any(bg in error_lower for bg in bigrams):
            return text
        return ""

    @staticmethod
    def _try_parse_json(raw: str) -> dict[str, Any] | None:
        parsed: Any = None
        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, TypeError, ValueError):
            match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if match:
                try:
                    parsed = json.loads(match.group(0))
                except (json.JSONDecodeError, TypeError, ValueError):
                    return None
        if isinstance(parsed, list):
            parsed = parsed[0] if parsed and isinstance(parsed[0], dict) else None
        return parsed if isinstance(parsed, dict) else None
