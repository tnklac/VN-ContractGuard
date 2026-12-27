# VN-ContractGuard

**Hệ thống Đa tác tử Rà soát Rủi ro Hợp đồng Việt Nam** (Hợp đồng Lao động & Hợp đồng Dịch vụ/Freelance) ứng dụng **Agentic RAG**, **LangGraph Hybrid Multi-Agent Debate**, và **Model Context Protocol (MCP)**.

---

## 1. Kiến trúc & 3 Kỹ thuật cốt lõi

1. **MCP Legal Server & Client (`src/vn_contractguard/mcp_server/`, `mcp_client.py`):**
   - `FastMCP("vn-contractguard-legal")` hỗ trợ cả `in_process` (nhanh cho đánh giá hàng loạt) và `stdio` subprocess chuẩn MCP.
   - **Kho luật (`data/laws/`):** 38 điều trọng tâm BLLĐ 2019 (bao gồm Điều 40), 18 điều BLDS 2015 & LTM 2005, cùng các văn bản cập nhật 2025–2026 (NĐ 145/2020/NĐ-CP, NĐ 293/2025/NĐ-CP lương tối thiểu vùng 2026, NĐ 283/2026/NĐ-CP xử phạt lao động, LDN 2020).
   - **4 Tools:** `search_law_db`, `web_search_legal_update`, `check_labor_rules` (kiểm tra định lượng BLLĐ 2019 & LTM 2005), `export_review_report`.
   - **3 Resources:** `law://checklists/labor_contract`, `law://checklists/service_contract`, `law://templates/redline_clauses`.
   - **1 Prompt:** `prompt_clause_audit`.

2. **Adaptive & Corrective Agentic RAG (`src/vn_contractguard/rag/agentic_rag.py`):**
   - **Adaptive Strategy Router:** Tự động chọn `NO_RETRIEVAL` (điều khoản hành chính thuần túy), `SIMPLE_RAG`, hoặc `AGENTIC_RAG` (có số liệu, chế tài, bảo mật, hoặc ngôn ngữ đời thường).
   - **Full Statutory Context & Corrective Loop (`max_retries = 2`):** Truyền toàn văn điều luật (`LegalCitation.prompt_text`) vào LLM; tự chấm điểm liên quan, viết lại truy vấn ngắn gọn (`Rewrite Query`) hoặc fallback sang `web_search_legal_update`.

3. **LangGraph Hybrid Multi-Agent Orchestration & Debate (`src/vn_contractguard/agents/`):**
   - `StateGraph`: `parse_and_mask` (deterministic, 0 LLM — ẩn danh PII: CCCD, SĐT, Email, STK) $\rightarrow$ `parallel_specialist_analysis` (`asyncio.gather` on-demand theo 5 nhóm chuyên môn) $\rightarrow$ `selective_debate` (`AdvocateAgent` $\leftrightarrow$ `CorporateCounselAgent` có phản biện vòng 2 và chia sẻ toàn văn luật $\rightarrow$ `JudgeAgent` tầng Reasoning LLM với cơ chế `tool_error` & **Citation Guardrail**) $\rightarrow$ `synthesize_report`.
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

## 4. Chạy Web UI (React + Vite + Tailwind + FastAPI)

### Cách 1 — Chạy gộp 1 port duy nhất (Khuyên dùng khi demo)
```bash
cd frontend && npm install && npm run build && cd ..
uv run vn-contractguard serve --port 8000
# Mở trình duyệt tại http://127.0.0.1:8000
```

### Cách 2 — Chạy chế độ phát triển (Hot Reload)
```bash
# Terminal 1: FastAPI backend (port 8000)
uv run vn-contractguard serve --port 8000 --reload

# Terminal 2: Vite React dev server (port 5173, tự proxy /api -> 8000)
cd frontend && npm run dev
```

---

## 5. Chạy MCP Server qua `stdio`

```bash
uv run python -m vn_contractguard.mcp_server.server
```

---

## 6. Kiểm thử & Đánh giá 200 mẫu (Ablation Study)

```bash
# Chạy toàn bộ 40 unit, integration, API & Spy LLM tests
uv run pytest -v
uv run ruff check src/ tests/ eval/

# Chạy đánh giá 4 cấu hình (zero_shot, simple_rag, agentic_rag, full) offline trên 200 mẫu
uv run python eval/run_eval.py --provider heuristic

# Hoặc chạy với LLM thật (hỗ trợ --limit, --concurrency, --delay, --output-suffix)
uv run python eval/run_eval.py --provider openai --fast-model gpt-4.1-mini --reasoning-model gpt-5.4-mini --limit 40 --concurrency 8 --output-suffix _openai
```
