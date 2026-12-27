# Technical Specifications — VN-ContractGuard

> **Vai trò tài liệu:** Đặc tả kỹ thuật chi tiết làm chuẩn duy nhất (Single Source of Truth) cho các thành viên `dev-core`, `dev-agents`, `tester`, và `reviewer`.

---

## 1. Tổng quan hệ thống & Tech Stack

- **Python Runtime:** Python `3.12` (quản lý bằng `uv`).
- **Core Frameworks:**
  - **Orchestration:** `langgraph` (`StateGraph`) + `langchain-core`
  - **Protocol:** `mcp` (`FastMCP` server + MCP client)
  - **Data Models:** `pydantic>=2.7`
  - **Document Parsing:** `pypdf` (PDF), `python-docx` (DOCX)
  - **Retrieval & Metrics:** `scikit-learn`, `numpy` (Vietnamese-aware TF-IDF + char-ngram hybrid BM25/cosine retriever, không phụ thuộc download model nặng, hỗ trợ pluggable embedding)
  - **CLI & Web UI:** `typer`, `rich`, `fastapi`, `uvicorn`, và `frontend/` (`React 19 + Vite + TypeScript + Tailwind CSS v4`)
  - **Testing:** `pytest`, `pytest-asyncio`, `ruff`

---

## 2. Cấu trúc thư mục chuẩn

```text
/home/cyme/tnisl/cs311/do_an_new/
├── README.md
├── pyproject.toml
├── .env.example
├── docs/
│   ├── problem.md
│   ├── SPECS.md
│   ├── REVIEW.md
│   └── Buổi 7_Agentic.pdf
├── frontend/                           # React 19 + Vite + TypeScript + Tailwind CSS UI
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── App.tsx
│       ├── api.ts
│       ├── types.ts
│       └── components/                 # InputPanel, LoadingPanel, VerdictBanner, ClauseItem, ProcessView, FollowUpChat, TechDetails
├── data/
│   └── laws/
│       ├── blld_2019.json              # Bộ luật Lao động 2019 (38 điều trọng tâm, gồm Điều 40)
│       ├── blds_2015_ltm_2005.json     # Bộ luật Dân sự 2015 & Luật Thương mại 2005
│       └── legal_updates.json          # NĐ 145/2020, NĐ 293/2025, NĐ 283/2026, LDN 2020
├── src/
│   └── vn_contractguard/
│       ├── __init__.py
│       ├── api.py                      # FastAPI backend + SPA static server
│       ├── config.py                   # Settings từ env (.env)
│       ├── models.py                   # Pydantic v2 schemas (Input, Clause, Finding, AuditReport, State)
│       ├── llm/
│       │   ├── __init__.py
│       │   ├── base.py                 # BaseLLMProvider interface
│       │   ├── providers.py            # Gemini (Semaphore=4 + retryDelay), OpenAI-compatible, Ollama
│       │   └── factory.py              # Model-tier factory (fast_llm vs reasoning_llm)
│       ├── parser/
│       │   ├── __init__.py
│       │   ├── pii_masker.py           # Ẩn danh CCCD, SĐT, Email, STK ngân hàng
│       │   ├── docx_reader.py          # Đọc DOCX: bảng + số thứ tự tự động của Word
│       │   └── document_parser.py      # Đọc PDF/TXT, chuẩn hóa Unicode, tách điều khoản theo cấu trúc
│       ├── mcp_server/
│       │   ├── __init__.py
│       │   ├── law_store.py            # Kho luật + Hybrid Retriever (BM25/TF-IDF + char-ngram)
│       │   ├── rules.py                # Local deterministic rule-based checkers (BLLĐ 2019, BLDS/LTM)
│       │   └── server.py               # FastMCP server (Tools, Resources, Prompts)
│       ├── mcp_client.py               # MCPClientWrapper (stdio & in-process discovery + call metrics)
│       ├── rag/
│       │   ├── __init__.py
│       │   └── agentic_rag.py          # Adaptive strategy + Corrective loop (Retrieve->Grade->Rewrite/Web)
│       ├── agents/
│       │   ├── __init__.py
│       │   ├── specialists.py          # Parallel Specialist Agents theo nhóm điều khoản
│       │   ├── debate.py               # Multi-Agent Debate (Advocate vs Counsel -> Judge)
│       │   ├── memory.py               # Session memory + Follow-up Q&A agent
│       │   └── graph.py                # LangGraph StateGraph Hybrid Orchestrator
│       ├── pipeline.py                 # High-level E2E ContractGuardPipeline facade
│       └── cli.py                      # CLI entrypoint (`vn-contractguard`)
├── tests/
│   ├── conftest.py
│   ├── test_parser_and_pii.py
│   ├── test_mcp_server_and_client.py
│   ├── test_rules.py
│   ├── test_agentic_rag.py
│   ├── test_debate_and_graph.py
│   ├── test_memory_and_cli.py
│   ├── test_api.py
│   ├── test_live_llm_prompts.py        # Spy LLM prompt tests & KB 17/17 coverage test
│   └── test_e2e.py
└── eval/
    ├── generate_dataset.py             # Script sinh & kiểm định bộ 200 mẫu chuẩn
    ├── dataset_200.json                # 200 mẫu (ILLEGAL, UNFAVORABLE, SAFE + mẫu gài)
    ├── metrics.py                      # Precision/Recall/F1, FPR, Citation Acc, Self-Correction, Latency
    ├── run_eval.py                     # Chạy 4 cấu hình Ablation Study trên 200 mẫu
    └── results/
        ├── eval_summary.json
        └── eval_report.md
```

---

## 3. Đặc tả Data Models (`src/vn_contractguard/models.py`)

Tất cả các module phải dùng chung các Pydantic v2 models sau:

- `UserRole = Literal["employee", "freelancer", "employer"]`
- `ContractType = Literal["labor_contract", "service_contract", "auto"]`
- `Severity = Literal["LOW", "MEDIUM", "HIGH"]`
- `ViolationType = Literal["ILLEGAL", "UNFAVORABLE", "SAFE"]`
- `RAGStrategy = Literal["NO_RETRIEVAL", "SIMPLE_RAG", "AGENTIC_RAG"]`
- `ClauseCategory = Literal["probation_salary", "termination_penalty", "confidentiality_ip", "working_time_leave", "admin_general"]`

Các model chính:
1. `Clause(clause_id: str, title: str, text: str, category: ClauseCategory)`
2. `LegalCitation(law: str, article: str, summary: str, content: str = "", score: float = 1.0, law_short: str = "")`
   - **Chuẩn format `article`:** `"Điều 25"`, `"Điều 26"`, `"Điều 301"`...
   - **Chuẩn format `law`:** `"Bộ luật Lao động 2019"`, `"Bộ luật Dân sự 2015"`, `"Luật Thương mại 2005"`, `"Nghị định 145/2020/NĐ-CP"`, `"Nghị định 293/2025/NĐ-CP"`, `"Nghị định 283/2026/NĐ-CP"`...
   - **Chuẩn citation key để eval:** `f"{law_short} - {article}"` (VD: `"BLLĐ 2019 - Điều 25"`, `"BLDS 2015 - Điều 418"`, `"LTM 2005 - Điều 301"`).
   - **Property `prompt_text`:** Ghép `citation_key`, `summary` và toàn văn `content` để truyền đầy đủ nội dung điều luật cho các LLM agent.
3. `DebateSummary(advocate_view: str, counsel_view: str, judge_verdict: str, rounds: int)`
4. `ClauseFinding`:
   - `clause_id: str`
   - `original_text: str`
   - `category: ClauseCategory`
   - `severity: Severity`
   - `violation_type: ViolationType`
   - `legal_citations: list[LegalCitation]`
   - `debate_summary: DebateSummary | None = None`
   - `suggested_redline: str`
   - `confidence_score: float` (0.0–1.0)
   - `rag_strategy_used: RAGStrategy`
   - `self_corrected: bool = False`
5. `TraceEvent(step: str, agent: str, detail: str, metadata: dict[str, Any] = {})`
6. `AuditMetrics(latency_seconds: float, mcp_calls_total: int, mcp_calls_success: int, rag_retries_total: int, self_corrections: int, debate_triggered_count: int, estimated_tokens: int)`
7. `AuditReport`:
   - `contract_type: ContractType`
   - `user_role: UserRole`
   - `safety_score: int` (0–100)
   - `overall_risk: Severity`
   - `illegal_count: int`
   - `unfavorable_count: int`
   - `safe_count: int`
   - `findings: list[ClauseFinding]`
   - `missing_mandatory_clauses: list[str]` (đối chiếu với MCP resource checklist Điều 21 BLLĐ 2019)
   - `reasoning_trace: list[TraceEvent]`
   - `metrics: AuditMetrics`
   - `pii_masked_count: int = 0`

---

## 4. Đặc tả 3 kỹ thuật cốt lõi

### 4.1. MCP Server (`src/vn_contractguard/mcp_server/server.py`) & Client (`mcp_client.py`)
- Dùng `mcp.server.fastmcp.FastMCP("vn-contractguard-legal")`.
- **4 Tools:**
  1. `search_law_db(query: str, law_name: str = "all", top_k: int = 4) -> dict`: Trả về `{"results": [{"law", "law_short", "article", "title", "content", "score"}], "query": query}`.
  2. `web_search_legal_update(query: str) -> dict`: Nếu có `TAVILY_API_KEY` thì gọi web API, ngược lại tra cứu kho `data/laws/legal_updates.json` (Nghị định 145/2020/NĐ-CP, Nghị định 293/2025/NĐ-CP lương tối thiểu vùng, Nghị định 283/2026/NĐ-CP xử phạt vi phạm lao động) để đảm bảo chạy ổn định offline.
  3. `check_labor_rules(...) -> dict`: Local deterministic rule-based checker trả về danh sách vi phạm định lượng (`violations: list[dict]`) với đúng `law_short` & `article`:
     - Thử việc (`Điều 25 BLLĐ 2019`): >180 ngày (quản lý doanh nghiệp), >60 ngày (cao đẳng trở lên), >30 ngày (trung cấp/công nhân kỹ thuật), >6 ngày (công việc khác). **Lưu ý mẫu gài:** Nếu `job_level == "enterprise_manager"` và `probation_days <= 180` thì HỢP LỆ!
     - Lương thử việc (`Điều 26 BLLĐ 2019`): `< 85%` lương chính thức -> `ILLEGAL`.
     - Giờ làm việc / làm thêm (`Điều 105, 107 BLLĐ 2019`): >8h/ngày hoặc >48h/tuần bình thường; làm thêm >4h/ngày hoặc >40h/tháng hoặc >200h/năm (trừ ngành đặc thù 300h) -> `ILLEGAL`.
     - Phạt tiền / cắt lương thay xử lý kỷ luật (`Điều 127 BLLĐ 2019`): Cấm phạt tiền, cắt lương -> `ILLEGAL`.
     - Giữ bản chính giấy tờ tùy thân / văn bằng / bắt đặt cọc tiền (`Điều 17 BLLĐ 2019`): Cấm -> `ILLEGAL`.
     - Báo trước đơn phương chấm dứt HĐLĐ (`Điều 35, 36 BLLĐ 2019`): Không xác định thời hạn >= 45 ngày; xác định thời hạn 12–36 tháng >= 30 ngày; dưới 12 tháng >= 3 ngày làm việc.
     - Phạt vi phạm hợp đồng thương mại (`Điều 301 LTM 2005`): > 8% phần nghĩa vụ bị vi phạm -> `ILLEGAL` (trong HĐ thương mại/dịch vụ B2B).
     - Nghỉ phép năm (`Điều 113 BLLĐ 2019`): < 12 ngày/năm (điều kiện bình thường) -> `ILLEGAL`.
     - Bảo hiểm xã hội (`Điều 168 BLLĐ 2019` / Luật BHXH): Thỏa thuận không đóng BHXH bắt buộc cho HĐLĐ >= 1 tháng -> `ILLEGAL`.
     - Lao động nữ mang thai / nuôi con nhỏ dưới 12 tháng (`Điều 137 BLLĐ 2019`): Cấm sa thải/đơn phương chấm dứt vì lý do kết hôn, mang thai, nghỉ thai sản, nuôi con dưới 12 tháng -> `ILLEGAL`.
  4. `export_review_report(report_json: str, output_path: str, fmt: str = "markdown") -> dict`: Xuất báo cáo ra `.md` hoặc `.json`.
- **3 Resources:**
  - `law://checklists/labor_contract`
  - `law://checklists/service_contract`
  - `law://templates/redline_clauses`
- **1 Prompt:**
  - `prompt_clause_audit`
- **MCPClientWrapper (`mcp_client.py`):** Hỗ trợ chế độ `in_process` (gọi trực tiếp qua MCP FastMCP tool/resource registry với kiểm tra schema chuẩn, cực nhanh cho 200 mẫu eval) VÀ chế độ `stdio` (spawn subprocess MCP server thật qua `mcp.client.stdio` để chứng minh giao thức MCP thực tế trong test & production). Tự động đếm `mcp_calls_total`, `mcp_calls_success`.

### 4.2. Agentic RAG (`src/vn_contractguard/rag/agentic_rag.py`)
- **Adaptive Strategy Router:**
  - `admin_general` không chứa từ khóa chế tài/số liệu -> `NO_RETRIEVAL`.
  - Điều khoản tiêu chuẩn, rõ nghĩa -> `SIMPLE_RAG` (1 lần `search_law_db`).
  - Điều khoản có số liệu, chế tài, chấm dứt, bảo mật, hoặc ngôn ngữ đời thường -> `AGENTIC_RAG`.
- **Corrective Loop (`max_retries = 2`):**
  1. Gọi MCP tool `search_law_db(query)`.
  2. `Grade Relevance`: Kiểm tra điểm liên quan và sự khớp khái niệm pháp lý (`relevant` vs `irrelevant`).
  3. Nếu `irrelevant` và `retry < max_retries`:
     - Lần 1: `Rewrite Query` — chuyển ngôn ngữ đời thường sang thuật ngữ pháp lý (VD: *"bắt đền tiền nghỉ ngang"* -> *"đơn phương chấm dứt hợp đồng lao động trái pháp luật bồi thường chi phí đào tạo"*, *"giữ bằng đại học"* -> *"giữ bản chính giấy tờ tùy thân văn bằng chứng chỉ Điều 17"*).
     - Lần 2: Gọi MCP tool `web_search_legal_update(rewritten_query)` để bổ sung Nghị định/Thông tư.
  4. Ghi lại `self_corrected = True` nếu bước rewrite/web search nâng trạng thái từ `irrelevant` lên `relevant`.

### 4.3. Multi-Agent Hybrid Orchestration (`src/vn_contractguard/agents/`)
- **LangGraph `StateGraph`** với các node:
  1. `parse_and_mask`: Tách điều khoản & ẩn danh PII.
  2. `parallel_specialist_analysis`: Chạy song song (`asyncio.gather`) các Specialist Agents theo nhóm điều khoản, kết hợp Agentic RAG + MCP `check_labor_rules`.
  3. `selective_debate`: Chỉ kích hoạt với điều khoản bị gắn cờ (`violation_type != "SAFE"` hoặc `confidence_score < 0.85`). Chạy đủ `max_debate_rounds = 2` với `shared_context` (toàn văn điều luật `prompt_text` + kết quả `check_labor_rules`), giữ trọn `debate_transcript` qua các vòng:
     - `AdvocateAgent` (bảo vệ quyền lợi `user_role`; với `employer` thì cảnh báo rủi ro phạt hành chính/vô hiệu; từ vòng 2 nhận trực tiếp `counsel_view` vòng 1 để phản biện)
     - `CorporateCounselAgent` (kiểm tra ngoại lệ pháp lý tổng quát, thông lệ thị trường — giúp **gỡ lỗi oan / giảm False Positive**)
     - `JudgeAgent` (tầng Reasoning LLM): Chốt `violation_type`, `severity`, `suggested_redline` theo `LABEL_GUIDE` chung; chọn trích dẫn từ `law_catalog` đóng của MCP; chỉ bác bỏ cảnh báo rule tool khi `tool_error` hợp lệ (`_normalize_tool_error` lọc sentinel và kiểm chứng trích dẫn khớp điều khoản); bắt buộc áp dụng **Citation Guardrail**.
  4. `synthesize_report`: Tổng hợp `AuditReport`, đối chiếu checklist từ MCP resource `law://checklists/...`, tính `safety_score` (mỗi Điều chỉ trừ điểm một lần, theo phần nặng nhất).
- **Pipeline Modes (cho Ablation Study trong Eval):**
  - `mode="zero_shot"`: Chỉ 1 LLM cơ bản + `LABEL_GUIDE`, không RAG, không Debate, không MCP local rules.
  - `mode="simple_rag"`: Simple RAG 1 bước (top-3, không grade/rewrite), không Debate, không MCP local rules.
  - `mode="agentic_rag"`: Agentic RAG đầy đủ (adaptive + grade + rewrite + web fallback), không Debate, không MCP local rules.
  - `mode="full"`: Full Hybrid System (Agentic RAG + Parallel + Multi-Agent Debate + MCP Local Rule Tools).

---

## 5. Đặc tả LLM Provider (`src/vn_contractguard/llm/`)

- Cấu hình qua `.env` (chỉ hỗ trợ LLM thật, không còn chế độ offline heuristic trong `src/`):
  - `LLM_PROVIDER`: `"gemini"` (mặc định), `"openai"` (OpenAI / DeepSeek / OpenRouter qua `OPENAI_BASE_URL`), hoặc `"ollama"`.
  - `FAST_MODEL`: VD `"gemini-3.5-flash-lite"` / `"gpt-4.1-mini"` / `"deepseek-flash"` / `"qwen2.5:7b"`.
  - `REASONING_MODEL`: VD `"gemini-3-flash-preview"` / `"gpt-5.4-mini"` / `"deepseek-v4-pro"` / `"deepseek-r1:14b"`.
- Kiểm thử tự động (`pytest`): sử dụng `StubLLMProvider` cô lập hoàn toàn trong `tests/conftest.py` (0 dòng code giả lập trong `src/`).

---

## 6. Đặc tả Testing & 200-Sample Evaluation (`tests/`, `eval/`)

1. **Unit & Integration Tests (`pytest`):**
   - Parser & PII masking (CCCD, phone, bank account, email, PDF/DOCX/TXT).
   - MCP Server & Client (cả `in_process` và `stdio` transport thật, kiểm tra đủ Tools, Resources, Prompts).
   - Local rules checker (đủ edge cases bao gồm mẫu gài hợp lệ).
   - Agentic RAG (adaptive routing, corrective rewrite loop, web search fallback, max_retries guard).
   - Multi-Agent Debate & LangGraph pipeline (parallel execution, selective debate, citation guardrail, memory follow-up Q&A).
   - CLI & Full E2E test.
2. **Dataset 200 mẫu (`eval/dataset_200.json`):**
   - Tổng đúng **200 mẫu** (`id`: `S001`..`S200`), đa dạng ngữ cảnh (HĐ Lao động + HĐ Dịch vụ/Freelance), phân bố:
     - **70 mẫu `ILLEGAL`** (gồm cả mẫu trực diện và mẫu gài dùng ngôn ngữ đời thường/lách luật để test Query Rewrite của Agentic RAG).
     - **50 mẫu `UNFAVORABLE`** (hợp pháp nhưng bất lợi thương mại: NDA/NCA quá rộng không trợ cấp, thanh toán 90–120 ngày, tự động gia hạn, chuyển giao cả sản phẩm cá nhân ngoài giờ...).
     - **80 mẫu `SAFE`** (trong đó có **ít nhất 25 mẫu gài hợp lệ / tricky safe cases**: VD thử việc 180 ngày cho Giám đốc công ty theo Luật Doanh nghiệp, lương thử việc đúng 85%, làm thêm giờ có sự đồng ý và trả 150%/200%/300%, phạt vi phạm thương mại 8%, báo trước 45 ngày với HĐ không xác định thời hạn, đào tạo có cam kết hoàn trả chi phí hợp lý có hóa đơn...).
3. **Evaluation Script (`eval/run_eval.py`):**
   - Chạy cả 4 cấu hình (`zero_shot`, `simple_rag`, `agentic_rag`, `full`) trên toàn bộ 200 mẫu.
   - Tính đầy đủ các chỉ số: `Precision`, `Recall`, `F1 (ILLEGAL)`, `Macro-F1 (3 classes)`, `False Positive Rate (trên SAFE)`, `Citation Precision / Recall / Exact Match`, `Self-Correction Gain`, `Latency (ms/sample)`, `MCP Tool Success Rate`.
   - Xuất bảng Markdown hoàn chỉnh ra `eval/results/eval_report.md` và JSON ra `eval/results/eval_summary.json`.
