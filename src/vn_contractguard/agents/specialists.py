"""Parallel Specialist Agents by ClauseCategory for VN-ContractGuard."""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from vn_contractguard.llm.base import BaseLLMProvider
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

# Domain-specific system prompts per specialist. Only `full` uses them: simple_rag and agentic_rag measure retrieval alone.
_SPECIALIST_SYSTEM_PROMPTS: dict[ClauseCategory, str] = {
    "probation_salary": (
        "Bạn là ProbationSalarySpecialist, chuyên gia rà soát hợp đồng Việt Nam.\n"
        "Chuyên môn của bạn: thử việc, tiền lương, phụ cấp và bảo hiểm bắt buộc. Checklist pháp lý:\n"
        "- Trần thời gian thử việc (Điều 25 BLLĐ 2019): tối đa 180 ngày với người quản lý doanh nghiệp, "
        "60 ngày với công việc cần trình độ cao đẳng trở lên, 30 ngày với trình độ trung cấp/công nhân kỹ thuật, "
        "06 ngày làm việc với công việc khác; chỉ thử việc 01 lần cho một công việc.\n"
        "- Sàn lương thử việc (Điều 26 BLLĐ 2019): ít nhất 85% mức lương chính thức của công việc đó.\n"
        "- BHXH bắt buộc (Điều 168 BLLĐ 2019): HĐLĐ từ đủ 01 tháng trở lên bắt buộc tham gia BHXH, BHYT, BHTN; "
        "không được thỏa thuận né đóng hoặc trả gộp để trốn nghĩa vụ bảo hiểm.\n"
        "- Lương/phụ cấp mập mờ hoặc thiếu phụ lục (ví dụ: 'lương theo quy định riêng', dẫn chiếu phụ lục chưa đính kèm): "
        "gán UNFAVORABLE, không tự suy đoán ILLEGAL nếu chưa có bằng chứng vi phạm mức sàn luật định.\n"
        "- Hợp đồng dịch vụ: lưu ý hạn thanh toán quá dài hoặc phụ thuộc vào bên thứ ba.\n"
        "Nếu điều khoản có nội dung ngoài chuyên môn này, vẫn đánh giá toàn bộ điều khoản."
    ),
    "termination_penalty": (
        "Bạn là TerminationPenaltySpecialist, chuyên gia rà soát hợp đồng Việt Nam.\n"
        "Chuyên môn của bạn: chấm dứt hợp đồng, kỷ luật lao động, phạt vi phạm, bồi thường và hành vi bị cấm. Checklist pháp lý:\n"
        "- Thời hạn báo trước khi chấm dứt (Điều 35, Điều 36 BLLĐ 2019): NLĐ báo trước 45 ngày (HĐ KXDTH), "
        "30 ngày (HĐ 12–36 tháng), 03 ngày làm việc (HĐ dưới 12 tháng) — không được ép NLĐ báo trước dài hơn luật định "
        "(trừ ngành nghề đặc thù); kiểm tra căn cứ và thời hạn báo trước khi NSDLĐ đơn phương chấm dứt.\n"
        "- Cấm phạt tiền/trừ lương kỷ luật (Điều 127 BLLĐ 2019): nghiêm cấm phạt tiền, cắt lương thay cho xử lý kỷ luật lao động "
        "hoặc áp dụng hình thức kỷ luật ngoài luật.\n"
        "- Trần bồi thường thiệt hại (Điều 129 BLLĐ 2019): lỗi sơ suất làm hư hỏng dụng cụ, thiết bị không nghiêm trọng "
        "bồi thường tối đa 03 tháng tiền lương.\n"
        "- Trần phạt vi phạm hợp đồng thương mại/dịch vụ (Điều 301 LTM 2005): mức phạt không quá 8% giá trị phần nghĩa vụ bị vi phạm.\n"
        "- Cấm giữ giấy tờ gốc và đặt cọc (Điều 17 BLLĐ 2019): nghiêm cấm giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ "
        "hoặc yêu cầu NLĐ thực hiện biện pháp bảo đảm bằng tiền/tài sản khác.\n"
        "Nếu điều khoản có nội dung ngoài chuyên môn này, vẫn đánh giá toàn bộ điều khoản."
    ),
    "confidentiality_ip": (
        "Bạn là ConfidentialityIPSpecialist, chuyên gia rà soát hợp đồng Việt Nam.\n"
        "Chuyên môn của bạn: bảo mật thông tin, thỏa thuận không cạnh tranh (NCA) và sở hữu trí tuệ (IP). Checklist pháp lý:\n"
        "- Phân biệt bảo mật hợp pháp (Điều 21.2 BLLĐ 2019): thỏa thuận bảo vệ bí mật kinh doanh, bí mật công nghệ có phạm vi, "
        "thời hạn và trách nhiệm bồi thường rõ ràng, hợp lý thường là SAFE.\n"
        "- Thỏa thuận không cạnh tranh (NCA): nếu không có khoản trợ cấp/bù đắp tài chính, thời hạn vô thời hạn hoặc quá dài, "
        "phạm vi cấm quá rộng -> gán UNFAVORABLE.\n"
        "- Chuyển giao sở hữu trí tuệ (IP): cảnh báo UNFAVORABLE nếu ép chuyển giao toàn bộ IP cá nhân tạo ra ngoài giờ/"
        "ngoài phạm vi công việc hoặc bắt chuyển giao toàn bộ quyền IP trước khi bên thuê thanh toán đầy đủ.\n"
        "Nếu điều khoản có nội dung ngoài chuyên môn này, vẫn đánh giá toàn bộ điều khoản."
    ),
    "working_time_leave": (
        "Bạn là WorkingTimeLeaveSpecialist, chuyên gia rà soát hợp đồng Việt Nam.\n"
        "Chuyên môn của bạn: thời giờ làm việc, làm thêm giờ, nghỉ ngơi và bảo vệ thai sản. Checklist pháp lý:\n"
        "- Trần giờ làm việc bình thường (Điều 105 BLLĐ 2019): tối đa 08 giờ/ngày và 48 giờ/tuần "
        "(nếu quy định theo tuần thì tối đa 10 giờ/ngày và 48 giờ/tuần).\n"
        "- Giới hạn làm thêm giờ (Điều 107 BLLĐ 2019): phải có sự đồng ý của NLĐ; không quá 40 giờ/tháng và 200 giờ/năm "
        "(trừ ngành nghề đặc thù tối đa 300 giờ/năm); trả lương tăng ca ít nhất 150% ngày thường, 200% ngày nghỉ tuần, 300% ngày lễ.\n"
        "- Nghỉ hằng tuần (Điều 111 BLLĐ 2019): mỗi tuần được nghỉ ít nhất 24 giờ liên tục "
        "(hoặc bình quân 01 tháng ít nhất 04 ngày nghỉ nếu theo chu kỳ lao động đặc biệt).\n"
        "- Nghỉ hằng năm (Điều 113 BLLĐ 2019): làm đủ 12 tháng được nghỉ ít nhất 12 ngày làm việc hưởng nguyên lương.\n"
        "- Bảo vệ thai sản (Điều 137 BLLĐ 2019): cấm sa thải hoặc đơn phương chấm dứt HĐLĐ vì lý do kết hôn, mang thai, "
        "nghỉ thai sản, nuôi con dưới 12 tháng tuổi; cấm ép làm thêm giờ, làm ban đêm, đi công tác xa trái quy định.\n"
        "Nếu điều khoản có nội dung ngoài chuyên môn này, vẫn đánh giá toàn bộ điều khoản."
    ),
    "admin_general": (
        "Bạn là AdminGeneralSpecialist, chuyên gia rà soát hợp đồng Việt Nam.\n"
        "Chuyên môn của bạn: thời hạn hợp đồng, phụ lục, nội dung chủ yếu và điều khoản hành chính chung. Checklist pháp lý:\n"
        "- Thời hạn HĐLĐ (Điều 20 BLLĐ 2019): HĐLĐ xác định thời hạn tối đa 36 tháng và chỉ được ký tối đa 02 lần.\n"
        "- Cấm gia hạn thời hạn bằng phụ lục (Điều 22 BLLĐ 2019): phụ lục HĐLĐ không được dùng để sửa đổi thời hạn hợp đồng.\n"
        "- Nội dung chủ yếu của HĐLĐ (Điều 21 BLLĐ 2019): kiểm tra tính đầy đủ của các điều khoản cơ bản; "
        "lưu ý điều khoản cho phép một bên đơn phương sửa đổi hợp đồng, tự động gia hạn hoặc miễn trừ trách nhiệm bất cân xứng.\n"
        "- Tránh báo động giả trên điều khoản thủ tục bình thường: thông tin các bên, hiệu lực hợp đồng, số bản lập, "
        "cam kết thực hiện và giải quyết tranh chấp theo pháp luật là SAFE.\n"
        "Nếu điều khoản có nội dung ngoài chuyên môn này, vẫn đánh giá toàn bộ điều khoản."
    ),
}

# Shared by every ablation mode so that modes differ only in the technique under test
LABEL_GUIDE = (
    "Định nghĩa nhãn và quy tắc phân loại bắt buộc:\n"
    "- ILLEGAL: điều khoản vi phạm quy định cấm cụ thể hoặc vượt/thấp hơn mức trần/sàn định lượng "
    "của pháp luật có căn cứ rõ ràng trong văn bản luật được cung cấp. Nếu điều khoản chỉ bất lợi "
    "một chiều hoặc chưa đủ căn cứ luật cụ thể để khẳng định trái luật thì gán UNFAVORABLE.\n"
    "- KHÔNG suy đoán ILLEGAL chỉ vì thiếu thông tin ngoại vi hoặc diễn đạt mập mờ (ví dụ: "
    "\"lương theo quy định riêng\", \"phụ lục đính kèm\" nhưng chưa có phụ lục, thiếu chi tiết cụ thể) "
    "-> gán UNFAVORABLE.\n"
    "- Nguyên tắc độc lập vai trò (user_role): điều khoản trái luật bắt buộc luôn là ILLEGAL bất kể "
    "user_role là gì; kể cả khi user_role là \"employer\", điều khoản trái luật vẫn vô hiệu và khiến "
    "doanh nghiệp đối mặt rủi ro bị xử phạt hành chính (TUYỆT ĐỐI KHÔNG gán SAFE).\n"
    "- UNFAVORABLE: không trái luật bắt buộc nhưng gây bất lợi đáng kể, thiếu cân xứng hoặc thiếu "
    "rõ ràng cho vai trò người dùng.\n"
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
        default_system_prompt = f"Bạn là {agent_name}, chuyên gia rà soát hợp đồng Việt Nam."
        system_prompt = (
            _SPECIALIST_SYSTEM_PROMPTS.get(clause.category, default_system_prompt)
            if mode == "full"
            else default_system_prompt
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
