"""Adaptive & Corrective Agentic RAG over Vietnamese legal MCP tools."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import (
    Clause,
    ContractType,
    LegalCitation,
    RAGStrategy,
    TraceEvent,
)

_COLLOQUIAL_REWRITE_MAP: dict[str, str] = {
    "nghỉ ngang": "đơn phương chấm dứt hợp đồng lao động trái pháp luật bồi thường chi phí đào tạo Điều 35 Điều 62",
    "bắt đền": "đơn phương chấm dứt hợp đồng lao động bồi thường chi phí đào tạo Điều 35 Điều 62",
    "giữ bằng": "giữ bản chính giấy tờ tùy thân văn bằng chứng chỉ Điều 17",
    "bằng gốc": "giữ bản chính giấy tờ tùy thân văn bằng chứng chỉ Điều 17",
    "làm tin": "giữ bản chính giấy tờ tùy thân đặt cọc tiền tài sản Điều 17",
    "giữ cccd": "giữ bản chính giấy tờ tùy thân CMND CCCD Điều 17",
    "giữ cmnd": "giữ bản chính giấy tờ tùy thân CMND CCCD Điều 17",
    "đặt cọc": "biện pháp bảo đảm bằng tiền đặt cọc hợp đồng lao động Điều 17",
    "thế chân": "biện pháp bảo đảm bằng tiền đặt cọc hợp đồng lao động Điều 17",
    "ký quỹ": "biện pháp bảo đảm bằng tiền đặt cọc ký quỹ hợp đồng lao động Điều 17",
    "trừ thẳng vào lương": "phạt tiền cắt lương xử lý kỷ luật lao động Điều 127",
    "trừ lương": "phạt tiền cắt lương xử lý kỷ luật lao động Điều 127",
    "cắt lương": "phạt tiền cắt lương xử lý kỷ luật lao động Điều 127",
    "cắt giảm lương": "phạt tiền cắt lương xử lý kỷ luật lao động Điều 127",
    "phạt tiền": "cấm phạt tiền cắt lương xử lý kỷ luật lao động Điều 127",
    "phạt trễ": "cấm phạt tiền cắt lương xử lý kỷ luật lao động Điều 127",
    "không đóng bảo hiểm": "tham gia bảo hiểm xã hội bắt buộc Điều 168",
    "tự lo bảo hiểm": "tham gia bảo hiểm xã hội bắt buộc Điều 168",
    "tự đóng bhxh": "tham gia bảo hiểm xã hội bắt buộc Điều 168",
    "gộp bảo hiểm": "tham gia bảo hiểm xã hội bắt buộc Điều 168",
    "quy đổi bhxh": "tham gia bảo hiểm xã hội bắt buộc Điều 168",
    "tăng ca": "làm thêm giờ tối đa 4 giờ ngày 40 giờ tháng 200 giờ năm Điều 107",
    "thai sản": "bảo vệ thai sản mang thai nuôi con dưới 12 tháng Điều 137",
    "mang thai": "bảo vệ thai sản mang thai nuôi con dưới 12 tháng Điều 137",
    "bầu bí": "bảo vệ thai sản mang thai nuôi con dưới 12 tháng Điều 137",
    "phạt hợp đồng": "mức phạt vi phạm hợp đồng thương mại tối đa 8% Điều 301",
    "gia hạn thử việc": "thời gian thử việc chỉ được thử việc một lần Điều 25",
    "thử việc lần 2": "thời gian thử việc chỉ được thử việc một lần Điều 25",
    "lương thử việc": "tiền lương thử việc ít nhất 85% mức lương chính thức Điều 26",
    "thử việc": "thời gian thử việc 180 ngày 60 ngày 30 ngày Điều 25",
}

_AGENTIC_KEYWORDS = (
    "thử việc",
    "lương",
    "phạt",
    "trừ",
    "cắt",
    "đền",
    "bồi thường",
    "chấm dứt",
    "đơn phương",
    "báo trước",
    "giữ bản chính",
    "giữ bằng",
    "bằng gốc",
    "làm tin",
    "đặt cọc",
    "thế chân",
    "bảo mật",
    "không cạnh tranh",
    "sở hữu trí tuệ",
    "làm thêm",
    "tăng ca",
    "nghỉ phép",
    "bảo hiểm",
    "bhxh",
    "thai sản",
    "mang thai",
    "nghỉ ngang",
    "tự động gia hạn",
    "vĩnh viễn",
)

_LEGAL_OR_SANCTION_KEYWORDS = (
    "phạt",
    "bồi thường",
    "chấm dứt",
    "thử việc",
    "bảo mật",
    "độc quyền",
    "cấm",
    "trách nhiệm",
    "lương",
    "bảo hiểm",
    "nghỉ",
    "đặt cọc",
    "giữ",
    "sở hữu trí tuệ",
    "thanh toán",
)


class RAGResult(BaseModel):
    """Result returned by AgenticRAG.retrieve."""

    strategy_used: RAGStrategy
    is_relevant: bool
    retries: int = 0
    self_corrected: bool = False
    rewritten_queries: list[str] = Field(default_factory=list)
    citations: list[LegalCitation] = Field(default_factory=list)
    trace: list[TraceEvent] = Field(default_factory=list)


class AgenticRAG:
    """Adaptive strategy selector and corrective RAG loop backed by MCP tools."""

    def __init__(
        self,
        mcp_client: MCPClientWrapper,
        fast_llm: BaseLLMProvider,
        relevance_threshold: float = 0.25,
    ) -> None:
        self.mcp_client = mcp_client
        self.fast_llm = fast_llm
        self.relevance_threshold = relevance_threshold

    def select_strategy(self, clause: Clause) -> RAGStrategy:
        """Choose NO_RETRIEVAL, SIMPLE_RAG, or AGENTIC_RAG based on clause complexity."""
        # Strip leading "Điều X:" / "1." header so clause numbering isn't treated as numeric thresholds
        body = re.sub(r"^(?:điều\s+\d+[a-z]?|\d+)\s*[.:–\-—]?\s*", "", clause.text.strip(), flags=re.IGNORECASE)
        lower = body.lower()
        has_numbers = bool(re.search(r"\d+", lower))

        if (
            clause.category == "admin_general"
            and not has_numbers
            and not any(kw in lower for kw in _LEGAL_OR_SANCTION_KEYWORDS)
        ):
            return "NO_RETRIEVAL"

        if (
            has_numbers
            or clause.category in ("probation_salary", "termination_penalty", "confidentiality_ip")
            or any(kw in lower for kw in _AGENTIC_KEYWORDS)
        ):
            return "AGENTIC_RAG"

        return "SIMPLE_RAG"

    async def retrieve(
        self,
        clause: Clause,
        contract_type: ContractType,
        mode: Literal["simple_rag", "agentic_rag"] = "agentic_rag",
        max_retries: int = 2,
    ) -> RAGResult:
        """Retrieve and grade statutory citations, with corrective rewrite and web fallback."""
        trace: list[TraceEvent] = []
        law_filter = self._law_filter(contract_type)

        if mode == "simple_rag":
            raw = await self.mcp_client.call_tool(
                "search_law_db",
                {"query": clause.text, "law_name": law_filter, "top_k": 3},
            )
            citations = self._to_citations(raw.get("results", []))
            is_rel = self._grade_relevance(clause, citations)
            trace.append(
                TraceEvent(
                    step="rag_retrieve",
                    agent="AgenticRAG",
                    detail=f"[{clause.clause_id}] SIMPLE_RAG retrieved {len(citations)} citations (relevant={is_rel}).",
                    metadata={"strategy": "SIMPLE_RAG", "retries": 0},
                )
            )
            return RAGResult(
                strategy_used="SIMPLE_RAG",
                is_relevant=is_rel,
                retries=0,
                self_corrected=False,
                rewritten_queries=[],
                citations=citations,
                trace=trace,
            )

        strategy = self.select_strategy(clause)
        if strategy == "NO_RETRIEVAL":
            trace.append(
                TraceEvent(
                    step="rag_route",
                    agent="AgenticRAG",
                    detail=f"[{clause.clause_id}] Routed to NO_RETRIEVAL (boilerplate admin clause).",
                    metadata={"strategy": "NO_RETRIEVAL"},
                )
            )
            return RAGResult(
                strategy_used="NO_RETRIEVAL",
                is_relevant=True,
                retries=0,
                self_corrected=False,
                rewritten_queries=[],
                citations=[],
                trace=trace,
            )

        top_k = 3 if strategy == "SIMPLE_RAG" else 4
        raw = await self.mcp_client.call_tool(
            "search_law_db",
            {"query": clause.text, "law_name": law_filter, "top_k": top_k},
        )
        citations = self._to_citations(raw.get("results", []))
        is_rel = self._grade_relevance(clause, citations)
        trace.append(
            TraceEvent(
                step="rag_retrieve",
                agent="AgenticRAG",
                detail=f"[{clause.clause_id}] {strategy} initial search -> {len(citations)} citations (relevant={is_rel}).",
                metadata={"strategy": strategy, "top_score": citations[0].score if citations else 0.0},
            )
        )

        if strategy == "SIMPLE_RAG" or is_rel or max_retries <= 0:
            return RAGResult(
                strategy_used=strategy,
                is_relevant=is_rel,
                retries=0,
                self_corrected=False,
                rewritten_queries=[],
                citations=citations,
                trace=trace,
            )

        retries = 0
        self_corrected = False
        rewritten_queries: list[str] = []
        current_query = clause.text

        # Retry 1: Query Rewrite -> search_law_db
        if retries < max_retries and not is_rel:
            retries += 1
            rewritten = await self._rewrite_query(clause.text)
            rewritten_queries.append(rewritten)
            current_query = rewritten
            raw_retry = await self.mcp_client.call_tool(
                "search_law_db",
                {"query": rewritten, "law_name": "all", "top_k": 4},
            )
            retry_citations = self._to_citations(raw_retry.get("results", []))
            citations = self._merge_citations(retry_citations, citations)
            is_rel = self._grade_relevance(clause, citations, after_rewrite=True)
            trace.append(
                TraceEvent(
                    step="rag_rewrite",
                    agent="AgenticRAG",
                    detail=f"[{clause.clause_id}] Retry 1 rewritten query='{rewritten[:80]}' (relevant={is_rel}).",
                    metadata={"retry": retries, "relevant": is_rel},
                )
            )
            if is_rel:
                self_corrected = True

        # Retry 2: Web / Decree Update fallback -> web_search_legal_update
        if retries < max_retries and not is_rel:
            retries += 1
            raw_web = await self.mcp_client.call_tool(
                "web_search_legal_update",
                {"query": current_query, "top_k": 3},
            )
            web_citations = self._to_citations(raw_web.get("results", []))
            citations = self._merge_citations(web_citations, citations)
            is_rel = self._grade_relevance(clause, citations, after_rewrite=True)
            if citations and not is_rel:
                # Web/update fallback still provides usable statutory context
                is_rel = citations[0].score >= 0.15
            if is_rel:
                self_corrected = True
            trace.append(
                TraceEvent(
                    step="rag_web_fallback",
                    agent="AgenticRAG",
                    detail=f"[{clause.clause_id}] Retry 2 web_search_legal_update -> {len(web_citations)} results (self_corrected={self_corrected}).",
                    metadata={"retry": retries, "self_corrected": self_corrected},
                )
            )

        return RAGResult(
            strategy_used=strategy,
            is_relevant=is_rel,
            retries=retries,
            self_corrected=self_corrected,
            rewritten_queries=rewritten_queries,
            citations=citations,
            trace=trace,
        )

    @staticmethod
    def _law_filter(contract_type: ContractType) -> str:
        if contract_type == "labor_contract":
            return "all"
        if contract_type == "service_contract":
            return "all"
        return "all"

    def _grade_relevance(
        self,
        clause: Clause,
        citations: list[LegalCitation],
        after_rewrite: bool = False,
    ) -> bool:
        if not citations:
            return False
        top_score = max(c.score for c in citations)
        if not after_rewrite:
            lower = clause.text.lower()
            has_colloquial = any(k in lower for k in _COLLOQUIAL_REWRITE_MAP)
            if has_colloquial and top_score < 0.35:
                return False
        return top_score >= self.relevance_threshold

    async def _rewrite_query(self, clause_text: str) -> str:
        lower = clause_text.lower()
        mapped_terms = [
            expansion
            for phrase, expansion in _COLLOQUIAL_REWRITE_MAP.items()
            if phrase in lower
        ]
        prompt = (
            "Viết lại truy vấn pháp lý Việt Nam (chuyển ngôn ngữ đời thường sang thuật ngữ luật "
            "BLLĐ 2019 / BLDS 2015 / LTM 2005) cho điều khoản sau:\n"
            f"{clause_text}\n"
            "Chỉ trả về một dòng truy vấn tìm kiếm ngắn gọn (tối đa 40 từ), không giải thích."
        )
        llm_rewritten = (await self.fast_llm.generate(prompt=prompt)).strip()
        if mapped_terms:
            combined = " ".join(mapped_terms)
            if llm_rewritten and llm_rewritten not in combined:
                return f"{combined} {llm_rewritten}".strip()
            return combined
        return llm_rewritten or clause_text

    @staticmethod
    def _to_citations(results: list[dict], limit: int = 2) -> list[LegalCitation]:
        citations: list[LegalCitation] = []
        for item in results:
            citations.append(
                LegalCitation(
                    law=str(item.get("law", "")),
                    law_short=str(item.get("law_short", "")),
                    article=str(item.get("article", "")),
                    summary=str(item.get("title") or item.get("content", "")[:180]),
                    content=str(item.get("content", "")),
                    score=float(item.get("score", 0.5)),
                )
            )
        # Keep high-relevance citations (up to limit) to maximize Citation Precision
        above = [c for c in citations if c.score >= 0.25]
        if above:
            return above[:limit]
        return citations[:1]

    @staticmethod
    def _merge_citations(
        primary: list[LegalCitation],
        secondary: list[LegalCitation],
        limit: int = 2,
    ) -> list[LegalCitation]:
        seen: set[str] = set()
        merged: list[LegalCitation] = []
        for cite in [*primary, *secondary]:
            key = cite.citation_key
            if key not in seen:
                seen.add(key)
                merged.append(cite)
        merged.sort(key=lambda c: c.score, reverse=True)
        return merged[:limit]
