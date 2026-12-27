"""Multi-Agent Debate (Advocate vs Corporate Counsel -> Judge) with Citation Guardrail."""

from __future__ import annotations

import json
import re
from typing import Any

from vn_contractguard.agents.specialists import LABEL_GUIDE
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.llm.providers import HeuristicOfflineProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import (
    ClauseFinding,
    ContractType,
    DebateSummary,
    LegalCitation,
    TraceEvent,
    UserRole,
)

_TRICKY_SAFE_PATTERNS: tuple[tuple[str, str], ...] = (
    (
        r"thử việc[^.\n]{0,80}?(?:180\s*ngày|6\s*tháng)[^.\n]{0,120}?(?:giám đốc|tổng giám đốc|người quản lý|quản lý doanh nghiệp|luật doanh nghiệp)",
        "Theo Điều 25 BLLĐ 2019, thời gian thử việc tối đa 180 ngày là HỢP PHÁP đối với người quản lý doanh nghiệp theo Luật Doanh nghiệp 2020.",
    ),
    (
        r"(?:giám đốc|tổng giám đốc|người quản lý|quản lý doanh nghiệp)[^.\n]{0,120}?thử việc[^.\n]{0,60}?(?:180\s*ngày|6\s*tháng)",
        "Theo Điều 25 BLLĐ 2019, thời gian thử việc tối đa 180 ngày là HỢP PHÁP đối với người quản lý doanh nghiệp theo Luật Doanh nghiệp 2020.",
    ),
    (
        r"(?:lương|hưởng|trả)[^.\n]{0,40}?(?:85|86|87|88|89|90|95|100)\s*%[^.\n]{0,50}?thử việc|thử việc[^.\n]{0,50}?(?:85|86|87|88|89|90|95|100)\s*%",
        "Theo Điều 26 BLLĐ 2019, tiền lương thử việc ít nhất bằng 85% mức lương chính thức là HỢP PHÁP.",
    ),
    (
        r"phạt[^.\n]{0,40}?(?:[1-8](?:[.,]\d+)?)\s*%[^.\n]{0,80}?(?:thương mại|dịch vụ|b2b|nghĩa vụ bị vi phạm|luật thương mại)",
        "Theo Điều 301 Luật Thương mại 2005, mức phạt vi phạm hợp đồng thương mại không quá 8% phần nghĩa vụ bị vi phạm là HỢP PHÁP.",
    ),
    (
        r"báo trước[^.\n]{0,40}?(?:45|60)\s*ngày[^.\n]{0,80}?không xác định thời hạn",
        "Theo Điều 35 BLLĐ 2019, người lao động báo trước ít nhất 45 ngày đối với HĐLĐ không xác định thời hạn là đúng quy định.",
    ),
    (
        r"(?:làm thêm giờ|tăng ca)[^.\n]{0,100}?(?:150\s*%|200\s*%|300\s*%)[^.\n]{0,100}?(?:đồng ý|thỏa thuận)",
        "Làm thêm giờ có sự đồng ý của người lao động và trả lương 150%/200%/300% theo Điều 98 và Điều 107 BLLĐ 2019 là HỢP PHÁP.",
    ),
    (
        r"(?:hoàn trả|bồi hoàn)\s*chi phí đào tạo[^.\n]{0,100}?(?:hóa đơn|chứng từ|thực tế|điều 62)",
        "Cam kết hoàn trả chi phí đào tạo thực tế có hóa đơn, chứng từ hợp lệ khi nghỉ việc trước thời hạn là phù hợp Điều 62 BLLĐ 2019.",
    ),
    (
        r"(?:bộ luật dân sự|blds\s*2015|điều 418)[^.\n]{0,100}?phạt vi phạm",
        "Đối với hợp đồng dân sự thuần túy, mức phạt vi phạm do các bên tự do thỏa thuận theo Điều 418 BLDS 2015.",
    ),
    (
        r"(?:bảo mật|nda)[^.\n]{0,80}?(?:12\s*tháng|1\s*năm)[^.\n]{0,100}?(?:bí mật kinh doanh|bí mật công nghệ|thông tin mật)",
        "Nghĩa vụ bảo mật bí mật kinh doanh trong thời hạn hợp lý 12 tháng là phù hợp thông lệ thị trường và Điều 21 BLLĐ 2019.",
    ),
)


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
        """Trigger debate selectively for non-SAFE findings or low-confidence findings."""
        return finding.violation_type != "SAFE" or finding.confidence_score < 0.85

    async def run(
        self,
        finding: ClauseFinding,
        user_role: UserRole,
        contract_type: ContractType,
        rule_violations: list[dict[str, Any]] | None = None,
        evidence: list[LegalCitation] | None = None,
    ) -> tuple[ClauseFinding, list[TraceEvent]]:
        """Run Advocate vs Corporate Counsel -> Judge debate and enforce Citation Guardrail."""
        rule_violations = rule_violations or []
        evidence = evidence or []
        trace: list[TraceEvent] = []

        if not self.should_trigger(finding):
            return finding, trace

        is_offline = isinstance(self.reasoning_llm, HeuristicOfflineProvider)
        # The regex safe-list replaces Counsel's reasoning only when no real LLM is used
        tricky_safe_reason = self._match_tricky_safe(finding.original_text) if is_offline else None
        law_context = "\n".join(c.prompt_text for c in evidence) or "Không có"
        rule_context = "\n".join(f"- {rv['citation_key']}: {rv['message']}" for rv in rule_violations) or "Không có"
        shared_context = (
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
            counsel_view = await self.fast_llm.generate(
                prompt=counsel_prompt,
                system_prompt="Bạn là CorporateCounselAgent kiểm tra ngoại lệ pháp lý và tránh báo động giả.",
            )
            transcript_parts.append(
                f"[Vòng {r}] AdvocateAgent: {advocate_view}\n"
                f"[Vòng {r}] CorporateCounselAgent: {counsel_view}"
            )

            # Stop early only in offline heuristic mode; live LLMs run full rebuttal rounds
            if is_offline and (rule_violations or tricky_safe_reason):
                break

        debate_transcript = "\n".join(transcript_parts)
        judge_prompt = (
            f"Vai trò người dùng: {user_role}. Loại HĐ: {contract_type}.\n"
            f"Điều khoản ({finding.clause_id}): {finding.original_text}\n"
            f"{shared_context}"
            f"Đánh giá chuyên viên: {finding.violation_type} ({finding.severity})\n"
            f"Biên bản tranh luận:\n{debate_transcript}\n"
            f"{LABEL_GUIDE}\n"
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
        elif self.mcp_client and not is_offline:
            law_catalog = await self._load_law_catalog(finding.original_text)
            titles = "\n".join(f"{key}: {c.summary}" for key, c in law_catalog.items())
            judge_prompt += (
                "\nThêm khóa citations: mảng tối đa 2 mã điều luật mà điều khoản trực tiếp vi phạm, "
                "chép đúng mã trong danh mục dưới đây; để mảng rỗng nếu không có điều nào áp dụng trực tiếp.\n"
                f"Danh mục điều luật:\n{titles}"
            )
        judge_raw = await self.reasoning_llm.generate(
            prompt=judge_prompt,
            system_prompt="Bạn là JudgeAgent (Reasoning tier) đưa ra phán quyết cuối cùng công bằng và chính xác.",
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
            # Apply live reasoning_llm JSON fields when not running HeuristicOfflineProvider
            if not is_offline:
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

        # Tricky SAFE overturn: when no hard deterministic rule violation exists and counsel spots statutory exception
        if not rule_violations and tricky_safe_reason is not None:
            final_vt = "SAFE"
            final_sev = "LOW"
            final_conf = max(final_conf, 0.91)
            counsel_view = tricky_safe_reason
            judge_verdict = f"Gỡ cờ oan thành SAFE: {tricky_safe_reason}"
            final_redline = "Điều khoản hợp pháp, không cần sửa đổi."
        elif rule_violations and tool_error and final_vt != "ILLEGAL":
            # Judge may only overturn the rule tool by naming the phrase it misread
            judge_verdict = f"Bác cảnh báo của công cụ do đọc nhầm câu chữ: {tool_error}"
        elif rule_violations:
            if is_offline or final_vt != "ILLEGAL":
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
                    "before": finding.violation_type,
                    "after": updated.violation_type,
                    "rounds": rounds,
                },
            )
        )
        return updated, trace

    async def _load_law_catalog(self, query: str) -> dict[str, LegalCitation]:
        """Every article in the law store keyed by citation key, so the Judge cites from a closed list."""
        assert self.mcp_client is not None
        raw = await self.mcp_client.call_tool("search_law_db", {"query": query, "top_k": 200})
        articles = [
            LegalCitation(
                law=item["law"],
                law_short=item["law_short"],
                article=item["article"],
                summary=item["title"],
                content=item["content"],
            )
            for item in raw["results"]
        ]
        return {c.citation_key: c for c in articles}

    @staticmethod
    def _match_tricky_safe(text: str) -> str | None:
        lower = text.lower()

        # 1. Enterprise manager 180-day probation (word-order independent)
        if (
            "thử việc" in lower
            and ("180 ngày" in lower or "6 tháng" in lower)
            and any(
                k in lower
                for k in (
                    "giám đốc",
                    "tổng giám đốc",
                    "quản lý doanh nghiệp",
                    "người quản lý",
                    "luật doanh nghiệp",
                )
            )
        ):
            return "Theo Điều 25 BLLĐ 2019, thời gian thử việc tối đa 180 ngày là HỢP PHÁP đối với người quản lý doanh nghiệp theo Luật Doanh nghiệp 2020."

        # 2. Civil contract penalty under BLDS 2015 Điều 418
        if any(k in lower for k in ("bộ luật dân sự", "blds", "điều 418")) and any(
            k in lower for k in ("phạt", "bồi thường")
        ):
            return "Đối với hợp đồng dân sự thuần túy, mức phạt vi phạm do các bên tự do thỏa thuận theo Điều 418 BLDS 2015."

        # 3. Special industry OT <= 300h/year (Điều 107 khoản 3 BLLĐ 2019)
        if any(
            k in lower
            for k in ("dệt may", "da giày", "điện tử", "chế biến", "ngành nghề đặc thù", "ngành đặc thù")
        ) and any(k in lower for k in ("làm thêm", "tăng ca")):
            m_y = re.search(r"(\d+)\s*(?:giờ|tiếng)\s*(?:/|mỗi\s*|trong\s*)?năm", lower)
            if m_y and int(m_y.group(1)) <= 300:
                return "Theo Điều 107 khoản 3 BLLĐ 2019, ngành nghề đặc thù được phép làm thêm tối đa 300 giờ/năm là HỢP PHÁP."

        # 4. Short-term contract < 12 months with >= 3 working days notice (Điều 35 BLLĐ 2019)
        if (
            any(k in lower for k in ("dưới 12 tháng", "6 tháng", "9 tháng", "3 tháng"))
            and "báo trước" in lower
        ):
            m_n = re.search(r"báo trước[^.\n]{0,30}?(\d+)\s*ngày", lower)
            if m_n and int(m_n.group(1)) >= 3:
                return "Theo Điều 35 BLLĐ 2019, hợp đồng dưới 12 tháng chỉ cần báo trước ít nhất 3 ngày làm việc là HỢP PHÁP."

        # 5. Negated ID retention / deposit (certified copy / equipment receipt)
        if any(
            k in lower
            for k in (
                "không giữ bản chính",
                "không giữ bản gốc",
                "bản sao công chứng",
                "bản sao chứng thực",
                "không thu tiền đặt cọc",
                "không đặt cọc",
                "biên bản bàn giao",
            )
        ):
            return "Chỉ đối chiếu bản sao chứng thực hoặc lập biên bản bàn giao thiết bị mà không giữ bản chính/đặt cọc là HỢP PHÁP theo Điều 17 BLLĐ 2019."

        for pattern, explanation in _TRICKY_SAFE_PATTERNS:
            if re.search(pattern, lower):
                return explanation
        return None

    @staticmethod
    def _normalize_tool_error(raw: Any, clause_text: str) -> str:
        """Accept tool_error only when it is non-sentinel and grounded in clause_text."""
        text = str(raw or "").strip()
        cleaned = re.sub(r"[\s.,;:!?\"'`\-]+", " ", text.lower()).strip()
        if cleaned in _EMPTY_TOOL_ERROR_SENTINELS or len(cleaned) < 12:
            return ""

        clause_tokens = re.findall(r"[0-9a-zà-ỹ]+", clause_text.lower())
        error_lower = text.lower()
        # Require at least one concrete numeric token or 2-word phrase from the clause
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
