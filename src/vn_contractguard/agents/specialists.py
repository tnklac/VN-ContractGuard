"""Parallel Specialist Agents by ClauseCategory for VN-ContractGuard."""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.llm.providers import HeuristicOfflineProvider
from vn_contractguard.mcp_client import MCPClientWrapper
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

# What each specialist looks for. Only `full` uses it: simple_rag and agentic_rag measure retrieval alone.
_SPECIALIST_FOCUS: dict[ClauseCategory, str] = {
    "probation_salary": (
        "Chuyên môn của bạn: thử việc, tiền lương, bảo hiểm, đặt cọc và giấy tờ gốc. Cần soi:\n"
        "- Thời gian thử việc so với chức danh: tối đa 180 ngày với người quản lý doanh nghiệp, "
        "60 ngày với việc cần trình độ cao đẳng trở lên, 30 ngày với việc cần trình độ trung cấp, "
        "06 ngày làm việc với việc khác; chỉ thử việc một lần cho một công việc.\n"
        "- Lương thử việc ít nhất 85% lương chính thức; kỳ hạn trả lương; căn cứ khấu trừ lương.\n"
        "- Hợp đồng lao động né bảo hiểm bắt buộc, giữ bản chính giấy tờ, bắt đặt cọc hoặc ký quỹ.\n"
        "- Hợp đồng dịch vụ: hạn thanh toán quá dài hoặc phụ thuộc vào bên thứ ba."
    ),
    "termination_penalty": (
        "Chuyên môn của bạn: chấm dứt hợp đồng, kỷ luật, phạt và bồi thường. Cần soi:\n"
        "- Phạt tiền hoặc cắt lương thay cho kỷ luật lao động; hình thức kỷ luật ngoài luật; lý do sa thải.\n"
        "- Thời hạn báo trước khi nghỉ việc và lý do người sử dụng lao động đơn phương chấm dứt.\n"
        "- Bồi thường khi nghỉ việc, hoàn trả chi phí đào tạo có đúng chi phí thực tế hay không.\n"
        "- Hợp đồng dịch vụ, thương mại: mức phạt vi phạm (Luật Thương mại giới hạn 8% phần nghĩa vụ bị vi phạm) "
        "và quyền chấm dứt có cân xứng giữa hai bên hay không."
    ),
    "confidentiality_ip": (
        "Chuyên môn của bạn: bảo mật, không cạnh tranh và sở hữu trí tuệ. Cần soi:\n"
        "- Phạm vi, thời hạn bảo mật và mức bồi thường có rõ ràng, hợp lý hay không; "
        "nghĩa vụ giữ bí mật kinh doanh thông thường không phải là rủi ro.\n"
        "- Không cạnh tranh: thời hạn, lĩnh vực, địa bàn và khoản bù đắp cho người bị hạn chế.\n"
        "- Chuyển giao sở hữu trí tuệ có lấn sang sản phẩm cá nhân làm ngoài giờ, ngoài phạm vi công việc hay không."
    ),
    "working_time_leave": (
        "Chuyên môn của bạn: giờ làm việc, làm thêm giờ, nghỉ ngơi và thai sản. Cần soi:\n"
        "- Giờ làm bình thường tối đa 08 giờ/ngày và 48 giờ/tuần (tính theo tuần thì tối đa 10 giờ/ngày).\n"
        "- Làm thêm giờ phải có sự đồng ý, không vượt giới hạn theo ngày, tháng, năm; "
        "trả ít nhất 150% ngày thường, 200% ngày nghỉ tuần, 300% ngày lễ.\n"
        "- Nghỉ hằng tuần ít nhất 24 giờ liên tục, nghỉ giữa giờ, nghỉ lễ hưởng nguyên lương, "
        "nghỉ hằng năm ít nhất 12 ngày khi làm đủ 12 tháng.\n"
        "- Quyền của lao động nữ mang thai, nghỉ thai sản, nuôi con nhỏ."
    ),
    "admin_general": (
        "Chuyên môn của bạn: điều khoản chung và hành chính. Cần soi:\n"
        "- Một bên được đơn phương thay đổi công việc, địa điểm, thù lao hoặc nội dung hợp đồng.\n"
        "- Tự động gia hạn, miễn trừ trách nhiệm, bồi thường không giới hạn hoặc chỉ ràng buộc một bên.\n"
        "- Thời hạn hợp đồng lao động xác định thời hạn không quá 36 tháng.\n"
        "- Thông tin các bên, hiệu lực, số bản, giải quyết tranh chấp theo pháp luật thường là SAFE."
    ),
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

_UNFAVORABLE_PATTERNS: tuple[tuple[str, str, str], ...] = (
    (
        r"(?:không cạnh tranh|nca|hạn chế cạnh tranh)[^.\n]{0,100}?(?:18\s*tháng|2\s*năm|3\s*năm|24\s*tháng|36\s*tháng|vĩnh viễn|không giới hạn|không\s*(?:có\s*)?(?:trợ cấp|bồi hoàn|thanh toán|chi trả))",
        "Điều khoản không cạnh tranh (NCA) quá rộng hoặc kéo dài 2-3 năm mà không có khoản bù đắp tài chính.",
        "Giới hạn phạm vi không cạnh tranh tối đa 6-12 tháng cho bí mật kinh doanh cốt lõi và bổ sung khoản trợ cấp bù đắp hợp lý.",
    ),
    (
        r"(?:sở hữu trí tuệ|bản quyền|sản phẩm|tác phẩm|ý tưởng)[^.\n]{0,100}?(?:ngoài giờ|cá nhân|riêng tư|tất cả mọi|bất kỳ ý tưởng|thiết bị cá nhân)",
        "Điều khoản chuyển giao quyền sở hữu trí tuệ bao trùm cả sản phẩm cá nhân làm ngoài giờ.",
        "Giới hạn quyền SHTT thuộc về công ty chỉ đối với sản phẩm tạo ra trong phạm vi công việc và sử dụng tài nguyên của công ty.",
    ),
    (
        r"(?:thanh toán|trả thù lao|chi trả)[^.\n]{0,60}?(?:90\s*ngày|120\s*ngày|sau khi.*khách hàng.*trả|chờ.*khách hàng)",
        "Thời hạn thanh toán kéo dài 90-120 ngày hoặc phụ thuộc bên thứ ba gây rủi ro dòng tiền.",
        "Rút ngắn thời hạn thanh toán xuống tối đa 15-30 ngày kể từ ngày nghiệm thu hợp lệ.",
    ),
    (
        r"(?:tự động gia hạn|tự động tái ký)[^.\n]{0,100}?(?:không cần thông báo|mặc nhiên|trừ khi.*trước\s*(?:60|90)\s*ngày|khóa)",
        "Bẫy tự động gia hạn hợp đồng thiếu cơ chế thông báo minh bạch.",
        "Yêu cầu xác nhận bằng văn bản hoặc thông báo trước ít nhất 15-30 ngày trước khi gia hạn.",
    ),
    (
        r"(?:đơn phương thay đổi|toàn quyền điều chỉnh|tùy ý sửa đổi|có quyền thay đổi mà không cần)[^.\n]{0,80}?(?:phạm vi|kpi|chỉ tiêu|lương|thù lao|địa điểm|công việc|giá)",
        "Một bên có quyền đơn phương thay đổi phạm vi công việc, KPI hoặc thù lao mà không cần thỏa thuận.",
        "Mọi thay đổi về phạm vi công việc, KPI hoặc thù lao phải được hai bên thống nhất bằng phụ lục văn bản.",
    ),
    (
        r"(?:miễn trừ toàn bộ trách nhiệm|không chịu bất kỳ trách nhiệm|bồi thường toàn bộ.*không giới hạn|chỉ.*một bên.*chấm dứt|đơn phương chấm dứt bất cứ lúc nào mà không)",
        "Trách nhiệm bồi thường, quyền chấm dứt hoặc miễn trừ trách nhiệm mất cân xứng giữa hai bên.",
        "Quy định giới hạn trách nhiệm (Liability Cap) và quyền chấm dứt hợp đồng đối xứng cho cả hai bên.",
    ),
)

_COLLOQUIAL_ILLEGAL_SIGNALS: tuple[tuple[str, str, str, str], ...] = (
    (
        r"(?:nghỉ ngang|bắt đền)[^.\n]{0,80}?(?:triệu|tháng lương|tiền|phạt)",
        "Bộ luật Lao động 2019",
        "Điều 35",
        "Yêu cầu bồi thường/bắt đền tùy tiện khi người lao động nghỉ việc vượt quá phạm vi chi phí đào tạo thực tế (BLLĐ 2019 Điều 35, Điều 62).",
    ),
    (
        r"(?:giữ\s*(?:bản gốc|bản chính)?\s*(?:bằng|cccd|cmnd|hộ chiếu)|làm tin)(?!.*không giữ)",
        "Bộ luật Lao động 2019",
        "Điều 17",
        "Cấm giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ hoặc yêu cầu đặt cọc làm tin (BLLĐ 2019 Điều 17).",
    ),
    (
        r"(?:trừ thẳng vào lương|trừ\s*\d*%?\s*lương|cắt\s*(?:giảm\s*)?(?:\d*%?\s*)?(?:tiền\s*)?lương|phạt tiền|phạt trễ)(?!\s*(?:không|cấm))",
        "Bộ luật Lao động 2019",
        "Điều 127",
        "Cấm áp dụng hình thức phạt tiền hoặc cắt/trừ lương thay cho xử lý kỷ luật lao động (BLLĐ 2019 Điều 127).",
    ),
    (
        r"(?:không đóng bảo hiểm|tự lo bảo hiểm|tự đóng bhxh|gộp.*bảo hiểm.*vào lương|quy đổi.*bhxh.*vào lương)",
        "Bộ luật Lao động 2019",
        "Điều 168",
        "Không được thỏa thuận trốn đóng hoặc gộp bảo hiểm xã hội bắt buộc vào lương (BLLĐ 2019 Điều 168).",
    ),
    (
        r"(?:gia hạn thử việc|thử việc lần 2|thử việc lại)",
        "Bộ luật Lao động 2019",
        "Điều 25",
        "Chỉ được thử việc một lần đối với một công việc (BLLĐ 2019 Điều 25).",
    ),
    (
        r"(?:bầu bí|mang thai|thai sản|nuôi con dưới 12 tháng)[^.\n]{0,60}?(?:sa thải|chấm dứt|cho nghỉ|buộc thôi việc)",
        "Bộ luật Lao động 2019",
        "Điều 137",
        "Cấm sa thải hoặc đơn phương chấm dứt HĐLĐ với lao động nữ vì lý do mang thai, nghỉ thai sản hoặc nuôi con dưới 12 tháng tuổi (BLLĐ 2019 Điều 137).",
    ),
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
        mcp_client: MCPClientWrapper,
        rag: AgenticRAG | None = None,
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
            rule_check = await self.mcp_client.call_tool(
                "check_labor_rules",
                {
                    "clause_text": clause.text,
                    "contract_type": resolved_ct,
                    "contract_context": clause.context,
                },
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
            f"{clause.context_note}"
            f"Điều khoản ({clause.clause_id}):\n{clause.text}\n\n"
            f"Căn cứ pháp lý truy xuất được:\n{citations_context or 'Không có'}\n\n"
            f"{LABEL_GUIDE}\n\n"
            "Hãy phân tích và trả về JSON gồm: violation_type (ILLEGAL|UNFAVORABLE|SAFE), "
            "severity (LOW|MEDIUM|HIGH), confidence_score (0.0-1.0), reason, suggested_redline."
        )
        system_prompt = f"Bạn là {agent_name}, chuyên gia rà soát hợp đồng Việt Nam."
        if mode == "full":
            system_prompt += (
                f"\n{_SPECIALIST_FOCUS[clause.category]}\n"
                "Nếu điều khoản có nội dung ngoài chuyên môn này, vẫn đánh giá toàn bộ điều khoản."
            )
        raw_json = await self.fast_llm.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            json_mode=True,
        )
        parsed = self._parse_llm_json(raw_json)

        violation_type: ViolationType = parsed["violation_type"]
        severity: Severity = parsed["severity"]
        confidence: float = parsed["confidence_score"]
        redline: str = parsed["suggested_redline"]
        citations = list(rag_result.citations)
        # Regex signals below stand in for language understanding only when no real LLM is used
        is_offline = isinstance(self.fast_llm, HeuristicOfflineProvider)

        # Apply deterministic rule violations in full mode (prioritize exact statutory citations)
        if rule_violations:
            if is_offline or violation_type != "ILLEGAL":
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
            # Deduplicate verified citations while prioritizing them over noisy RAG hits
            seen_keys: set[str] = set()
            deduped: list[LegalCitation] = []
            for c in verified_citations:
                if c.citation_key not in seen_keys:
                    seen_keys.add(c.citation_key)
                    deduped.append(c)
            citations = deduped

        # In agentic_rag and full modes, refine colloquial traps & unfavorable patterns
        if is_offline and mode in ("agentic_rag", "full") and violation_type != "ILLEGAL":
            lower = clause.text.lower()
            for pattern, law, article, msg in _COLLOQUIAL_ILLEGAL_SIGNALS:
                if re.search(pattern, lower):
                    violation_type = "ILLEGAL"
                    severity = "HIGH"
                    confidence = max(confidence, 0.88)
                    redline = msg
                    if not any(c.article == article for c in citations):
                        citations.insert(
                            0,
                            LegalCitation(
                                law=law,
                                article=article,
                                summary=msg,
                                score=0.95,
                            ),
                        )
                    break

        if is_offline and violation_type == "SAFE":
            lower = clause.text.lower()
            for pattern, _reason, suggested in _UNFAVORABLE_PATTERNS:
                if re.search(pattern, lower):
                    violation_type = "UNFAVORABLE"
                    severity = "MEDIUM"
                    confidence = max(confidence, 0.82)
                    redline = suggested
                    break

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
            f"{clause.context_note}"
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
