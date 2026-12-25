"""Streamlit Web UI for VN-ContractGuard."""

from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

import streamlit as st

from vn_contractguard.models import AuditReport
from vn_contractguard.parser.document_parser import parse_document
from vn_contractguard.pipeline import ContractGuardPipeline

st.set_page_config(
    page_title="VN-ContractGuard",
    page_icon="⚖️",
    layout="wide",
)


def _render_markdown_report(report: AuditReport) -> str:
    lines = [
        "# Báo cáo Rà soát Rủi ro Hợp đồng — VN-ContractGuard",
        "",
        f"- **Loại hợp đồng:** `{report.contract_type}`",
        f"- **Vai trò:** `{report.user_role}`",
        f"- **Điểm an toàn:** **{report.safety_score}/100**",
        f"- **Mức rủi ro:** `{report.overall_risk}`",
        f"- **ILLEGAL:** {report.illegal_count} | **UNFAVORABLE:** {report.unfavorable_count} | **SAFE:** {report.safe_count}",
        "",
        "## Chi tiết điều khoản",
    ]
    for f in report.findings:
        cites = ", ".join(c.citation_key for c in f.legal_citations) or "Không có"
        lines.extend(
            [
                f"### [{f.violation_type}] {f.clause_id} ({f.severity})",
                f"- **Nội dung:** {f.original_text}",
                f"- **Căn cứ pháp lý:** {cites}",
                f"- **Đề xuất sửa đổi:** {f.suggested_redline}",
                "",
            ]
        )
    return "\n".join(lines)


if "pipeline" not in st.session_state:
    st.session_state.pipeline = ContractGuardPipeline()
if "report" not in st.session_state:
    st.session_state.report = None
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []

st.title("⚖️ VN-ContractGuard — Rà soát Rủi ro Hợp đồng Việt Nam")
st.caption("Hybrid Multi-Agent (LangGraph) + Agentic RAG + Multi-Agent Debate + MCP Legal Tools")

with st.sidebar:
    st.header("Cấu hình rà soát")
    user_role = st.selectbox("Vai trò của bạn", ["employee", "freelancer", "employer"], index=0)
    contract_type = st.selectbox("Loại hợp đồng", ["auto", "labor_contract", "service_contract"], index=0)
    mode = st.selectbox("Chế độ Pipeline", ["full", "agentic_rag", "simple_rag", "zero_shot"], index=0)

uploaded = st.file_uploader("Tải lên hợp đồng (.pdf, .docx, .txt, .md)", type=["pdf", "docx", "txt", "md"])
pasted_text = st.text_area("Hoặc dán nội dung hợp đồng tại đây", height=220)

if st.button("🔍 Rà soát hợp đồng", type="primary"):
    contract_text = ""
    if uploaded is not None:
        suffix = Path(uploaded.name).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(uploaded.getvalue())
            tmp_path = Path(tmp.name)
        try:
            contract_text = parse_document(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)
    elif pasted_text.strip():
        contract_text = pasted_text.strip()

    if not contract_text:
        st.warning("Vui lòng tải file hoặc dán nội dung hợp đồng.")
    else:
        with st.spinner("Đang phân tích đa tác tử & truy xuất pháp lý qua MCP..."):
            report = asyncio.run(
                st.session_state.pipeline.audit_text(
                    text=contract_text,
                    user_role=user_role,
                    contract_type=contract_type,
                    mode=mode,
                )
            )
        st.session_state.report = report
        st.session_state.chat_messages = []

report: AuditReport | None = st.session_state.report
if report is not None:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Điểm an toàn", f"{report.safety_score}/100")
    c2.metric("Rủi ro tổng thể", report.overall_risk)
    c3.metric("ILLEGAL", report.illegal_count)
    c4.metric("UNFAVORABLE", report.unfavorable_count)
    c5.metric("SAFE", report.safe_count)

    dl1, dl2 = st.columns(2)
    dl1.download_button(
        "⬇️ Tải báo cáo Markdown",
        data=_render_markdown_report(report),
        file_name="vn_contractguard_report.md",
        mime="text/markdown",
    )
    dl2.download_button(
        "⬇️ Tải báo cáo JSON",
        data=json.dumps(report.model_dump(), ensure_ascii=False, indent=2),
        file_name="vn_contractguard_report.json",
        mime="application/json",
    )

    if report.missing_mandatory_clauses:
        st.info(
            "**Nội dung bắt buộc có thể đang thiếu (theo checklist MCP):** "
            + ", ".join(report.missing_mandatory_clauses)
        )

    st.subheader("Chi tiết từng điều khoản")
    for f in report.findings:
        badge = {"ILLEGAL": "🔴", "UNFAVORABLE": "🟡", "SAFE": "🟢"}.get(f.violation_type, "⚪")
        with st.expander(f"{badge} {f.clause_id} — {f.violation_type} ({f.severity}) | Conf: {f.confidence_score}"):
            st.markdown(f"**Nội dung điều khoản:** {f.original_text}")
            cites = ", ".join(c.citation_key for c in f.legal_citations) or "Không có"
            st.markdown(f"**Căn cứ pháp lý:** `{cites}` | **RAG Strategy:** `{f.rag_strategy_used}` | **Self-Corrected:** `{f.self_corrected}`")
            st.markdown(f"**Đề xuất sửa đổi (Redline):** {f.suggested_redline}")
            if f.debate_summary is not None:
                st.markdown("**Tranh luận đa tác tử (Multi-Agent Debate):**")
                st.write(f"- **AdvocateAgent:** {f.debate_summary.advocate_view}")
                st.write(f"- **CorporateCounselAgent:** {f.debate_summary.counsel_view}")
                st.write(f"- **JudgeAgent ({f.debate_summary.rounds} vòng):** {f.debate_summary.judge_verdict}")

    with st.expander("🧭 Reasoning Trace & Metrics"):
        st.json(report.metrics.model_dump())
        for ev in report.reasoning_trace:
            st.text(f"[{ev.step}] ({ev.agent}) {ev.detail}")

    st.subheader("💬 Hỏi đáp tiếp theo (Follow-up Q&A)")
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_q = st.chat_input("Đặt câu hỏi về các điều khoản hoặc cách thương lượng lại hợp đồng...")
    if user_q:
        st.session_state.chat_messages.append({"role": "user", "content": user_q})
        ans = asyncio.run(st.session_state.pipeline.ask_followup(user_q))
        st.session_state.chat_messages.append({"role": "assistant", "content": ans})
        st.rerun()
