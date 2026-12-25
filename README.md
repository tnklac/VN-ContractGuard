# VN-ContractGuard

**Hệ thống Đa tác tử Rà soát Rủi ro Hợp đồng Việt Nam** (Hợp đồng Lao động & Hợp đồng Dịch vụ/Freelance) ứng dụng **Agentic RAG**, **LangGraph Hybrid Multi-Agent Debate**, và **Model Context Protocol (MCP)**.

---

## 1. Kiến trúc & 3 Kỹ thuật cốt lõi

1. **MCP Legal Server & Client (`src/vn_contractguard/mcp_server/`, `mcp_client.py`):**
   - `FastMCP("vn-contractguard-legal")` hỗ trợ cả `in_process` (nhanh cho đánh giá hàng loạt) và `stdio` subprocess chuẩn MCP.
   - **4 Tools:** `search_law_db`, `web_search_legal_update`, `check_labor_rules` (kiểm tra định lượng BLLĐ 2019 & LTM 2005), `export_review_report`.
   - **3 Resources:** `law://checklists/labor_contract`, `law://checklists/service_contract`, `law://templates/redline_clauses`.
   - **1 Prompt:** `prompt_clause_audit`.

2. **Adaptive & Corrective Agentic RAG (`src/vn_contractguard/rag/agentic_rag.py`):**
   - **Adaptive Strategy Router:** Tự động chọn `NO_RETRIEVAL` (điều khoản hành chính thuần túy), `SIMPLE_RAG`, hoặc `AGENTIC_RAG` (có số liệu, chế tài, bảo mật, hoặc ngôn ngữ đời thường).
   - **Corrective Loop (`max_retries = 2`):** Retrieve -> Grade Relevance -> Rewrite Query (chuyển ngôn ngữ đời thường như *"bắt đền nghỉ ngang"*, *"giữ bằng gốc làm tin"*, *"trừ thẳng vào lương"* sang thuật ngữ pháp lý) -> Web/Decree Fallback (`web_search_legal_update`).

3. **LangGraph Hybrid Multi-Agent Orchestration & Debate (`src/vn_contractguard/agents/`):**
   - `StateGraph`: `parse_and_mask` (ẩn danh PII: CCCD, SĐT, Email, STK) -> `parallel_specialist_analysis` (`asyncio.gather`) -> `selective_debate` (`AdvocateAgent` vs `CorporateCounselAgent` -> `JudgeAgent` với **Citation Guardrail** & gỡ bẫy hợp pháp như thử việc 180 ngày cho Giám đốc, lương thử việc 85%, phạt thương mại 8%) -> `synthesize_report`.
   - `SessionMemory` + `FollowUpAgent` hỗ trợ hỏi đáp tiếp theo dựa trên báo cáo và MCP.

---

## 2. Cài đặt với `uv`

```bash
uv sync --extra dev
```

Tuỳ chọn cấu hình LLM trong `.env` (mặc định `LLM_PROVIDER=heuristic` chạy hoàn toàn offline, không cần API key):

```env
LLM_PROVIDER=heuristic   # hoặc gemini | openai | ollama
FAST_MODEL=gemini-2.5-flash
REASONING_MODEL=gemini-2.5-pro
```

---

## 3. Sử dụng CLI

```bash
# Kiểm tra MCP Tools, Resources, Prompts
uv run vn-contractguard mcp-info

# Rà soát hợp đồng và xuất báo cáo Markdown
uv run vn-contractguard audit path/to/contract.pdf --role employee --contract-type auto --mode full --output report.md
```

---

## 4. Chạy Streamlit Web UI

```bash
uv run streamlit run app.py
```

---

## 5. Chạy MCP Server qua `stdio`

```bash
uv run python -m vn_contractguard.mcp_server.server
```

---

## 6. Kiểm thử & Đánh giá 200 mẫu (Ablation Study)

```bash
# Chạy unit & integration tests
uv run pytest -v

# Chạy đánh giá 4 cấu hình (zero_shot, simple_rag, agentic_rag, full) trên 200 mẫu
uv run python eval/run_eval.py
```
