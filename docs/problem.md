# Đề tài Đồ án: Hệ thống Trợ lý Đa tác tử Rà soát Rủi ro & Thẩm định Hợp đồng theo Luật Việt Nam (*VN-ContractGuard*)

> **Tài liệu tham khảo môn học:** `Buổi 7_Agentic.pdf` (Kỹ thuật lập trình Trí tuệ nhân tạo — Agentic AI).  
> **Phạm vi thực tế khuyến nghị cho đồ án:** Tập trung vào **Hợp đồng Lao động** và **Hợp đồng Dịch vụ / Freelance** đối chiếu với *Bộ luật Lao động 2019* và *Bộ luật Dân sự 2015* (dữ liệu luật công khai, có quy tắc rõ ràng để kiểm chứng đúng/sai).

---

## Ánh xạ 3 kỹ thuật cốt lõi từ `Buổi 7_Agentic.pdf`

1. **Agentic RAG (Corrective / Adaptive RAG)** *(Phần 4, trang 32–34)*: Truy hồi điều luật, tự chấm điểm bằng chứng (`Grade relevance`), tự viết lại truy vấn (`Rewrite query`) hoặc fallback sang Web Search khi gặp nghị định/thông tư cập nhật.
2. **Multi-Agent Orchestration — Mẫu Hybrid (Parallel + Multi-Agent Debate)** *(Phần 5, trang 40–44)*: Phân tích song song nhiều nhóm điều khoản (`Parallel`) và dùng cơ chế tranh luận (`Debate`) giữa các agent đối lập để đánh giá rủi ro khách quan, giảm ảo giác (hallucination) và thiên kiến.
3. **Model Context Protocol (MCP)** *(Phần 2, trang 18–20 & Phần 6, trang 47–50)*: Chuẩn hóa kết nối giữa hệ Agent với kho luật, công cụ tính toán pháp lý và trình xuất báo cáo thông qua **MCP Server** (`Tools`, `Resources`, `Prompts`).

---

## 1. Phân tích bài toán (Problem Statement)

Khi ký kết hợp đồng (lao động, thử việc, thuê nhà, gia công phần mềm), cá nhân (sinh viên mới ra trường, freelancer) và doanh nghiệp nhỏ (SME) thường gặp các vấn đề:
- **Điều khoản gài bẫy hoặc trái luật:** Ví dụ mức lương thử việc thấp hơn 85% lương chính thức, thời gian thử việc quá 60 ngày cho vị trí trình độ đại học, phạt vi phạm hợp đồng dân sự/thương mại vượt trần luật định, hoặc điều khoản không cạnh tranh (NDA/NCA) vô lý.
- **Liên kết chéo giữa các điều khoản:** Một rủi ro không nằm ở một câu đơn lẻ mà nằm ở sự mâu thuẫn giữa nhiều mục (VD: *Điều 3 - Thời gian làm việc* mâu thuẫn với *Điều 6 - Lương làm thêm giờ*).
- **Yêu cầu độ chính xác và trích dẫn cao:** Câu trả lời chung chung kiểu *"điều khoản này có vẻ bất lợi"* không đủ giá trị; hệ thống phải chỉ rõ **trái Điều/Khoản nào của Bộ luật nào** và **đề xuất câu chữ sửa đổi (redline)** cụ thể.

---

## 2. Động lực & Lý do cần Agentic AI (Motivation)

Theo nguyên tắc thiết kế ở **trang 11** (*"Dùng mức ít động nhất đủ giải quyết bài toán — code/workflow khi đủ, agent khi thực sự cần tự chủ"*), bài toán này **không thể** giải quyết tốt bằng code truyền thống hay RAG tĩnh:

| Hạn chế của giải pháp cũ | Giải pháp bằng kỹ thuật trong bài giảng |
| :--- | :--- |
| **RAG tĩnh (Simple RAG):** Chỉ truy hồi top-K một lần bằng câu hỏi gốc $\rightarrow$ dễ bỏ sót điều luật liên quan hoặc lấy nhầm văn bản hết hiệu lực khi hợp đồng dùng ngôn ngữ đời thường thay vì thuật ngữ pháp lý. | **Agentic RAG:** Agent tự phân loại mức độ phức tạp, chấm điểm tài liệu truy hồi; nếu thiếu căn cứ sẽ tự viết lại query bằng thuật ngữ pháp lý hoặc gọi Web Search kiểm tra nghị định mới. |
| **Single LLM Prompt:** Một model duy nhất dễ bị thiên kiến (hoặc quá khắt khe báo lỗi giả - *False Positive*, hoặc quá dễ dãi bỏ sót rủi ro - *False Negative*). | **Multi-Agent Debate:** Cho 2 agent tranh luận từ 2 góc nhìn (*Bảo vệ người ký* vs *Pháp chế doanh nghiệp*) rồi *Judge Agent* chốt kết luận dựa trên bằng chứng luật $\rightarrow$ tăng độ tin cậy và giảm lỗi. |
| **Hard-code Tool Calling:** Tích hợp cứng các hàm tra luật, tính mức phạt, đọc file vào từng agent $\rightarrow$ khó bảo trì và mở rộng sang loại hợp đồng mới (vi phạm tính *Modularity*, trang 20). | **MCP Server:** Đóng gói toàn bộ công cụ và dữ liệu luật theo chuẩn MCP (`Tools`, `Resources`, `Prompts`). Agent tự *discover* qua manifest; sau này đổi LLM hay thêm bộ luật mới không cần sửa code điều phối. |

---

## 3. Input / Output

### Input
1. **Tài liệu hợp đồng:** File `.pdf`, `.docx`, `.txt`, `.md` hoặc văn bản thô.
2. **Ngữ cảnh người dùng (User Context):**
   - `user_role`: Vai trò người yêu cầu rà soát (`"employee"` / `"freelancer"` / `"employer"`).
   - `contract_type`: Loại hợp đồng (`"labor_contract"`, `"service_contract"`, hoặc `"auto"` để tự động nhận diện).
   - `mode`: Chế độ chạy pipeline (`"full"`, `"agentic_rag"`, `"simple_rag"`, `"zero_shot"`).

### Output
Một báo cáo thẩm định có cấu trúc (`AuditReport` — **Structured JSON** để hiển thị lên Streamlit UI và xuất file **Markdown/JSON**), gồm:
- **Executive Summary:** Điểm an toàn tổng thể (`safety_score`: `0–100`), mức độ rủi ro chung (`overall_risk`: `LOW` / `MEDIUM` / `HIGH`), thống kê `illegal_count` / `unfavorable_count` / `safe_count`, `pii_masked_count`, và danh sách điều khoản bắt buộc bị thiếu (`missing_mandatory_clauses`).
- **Danh sách phát hiện chi tiết (`findings[]` — chuẩn `ClauseFinding`):**
  ```json
  {
    "clause_id": "D4",
    "original_text": "Thời gian thử việc là 90 ngày với mức lương bằng 75% lương chính thức.",
    "category": "probation_salary",
    "severity": "HIGH",
    "violation_type": "ILLEGAL",
    "legal_citations": [
      {
        "law": "Bộ luật Lao động 2019",
        "law_short": "BLLĐ 2019",
        "article": "Điều 25",
        "summary": "Thử việc tối đa 60 ngày đối với công việc có chức danh nghề nghiệp cần trình độ chuyên môn, kỹ thuật từ cao đẳng trở lên.",
        "score": 1.0
      },
      {
        "law": "Bộ luật Lao động 2019",
        "law_short": "BLLĐ 2019",
        "article": "Điều 26",
        "summary": "Tiền lương của người lao động trong thời gian thử việc ít nhất phải bằng 85% mức lương của công việc đó.",
        "score": 1.0
      }
    ],
    "debate_summary": {
      "advocate_view": "Vi phạm trực tiếp quy định bắt buộc về trần thời gian và sàn lương thử việc.",
      "counsel_view": "Chỉ hợp lệ 180 ngày nếu là vị trí quản lý doanh nghiệp theo Luật Doanh nghiệp; mức 75% vẫn trái luật trong mọi trường hợp.",
      "judge_verdict": "Xác nhận ILLEGAL theo rule định lượng: BLLĐ 2019 - Điều 25.",
      "rounds": 1
    },
    "suggested_redline": "Thời gian thử việc tối đa 60 ngày với mức lương ít nhất bằng 85% mức lương chính thức.",
    "confidence_score": 0.95,
    "rag_strategy_used": "AGENTIC_RAG",
    "self_corrected": false
  }
  ```
- **Reasoning Trace & Audit Metrics:** Nhật ký minh bạch từng bước (`reasoning_trace`) cùng các chỉ số vận hành (`latency_seconds`, `mcp_calls_total`, `mcp_calls_success`, `rag_retries_total`, `self_corrections`, `debate_triggered_count`, `estimated_tokens`).

---

## 4. Đặc tả kỹ thuật (System Specs)

### 4.1. Kiến trúc hệ thống

```mermaid
flowchart TD
    U["User Input (PDF/DOCX/TXT + Role)"] --> P["Parser, PII Masker & Clause Splitter"]
    P --> R["Router / LangGraph Orchestrator"]
    
    subgraph Parallel["Parallel Analysis (On-demand theo 5 nhóm, N = số điều khoản)"]
        W1["ProbationSalarySpecialist"]
        W2["TerminationPenaltySpecialist"]
        W3["ConfidentialityIPSpecialist"]
        W4["WorkingTimeLeaveSpecialist"]
        W5["AdminGeneralSpecialist"]
    end
    
    R --> W1 & W2 & W3 & W4 & W5
    
    subgraph RAG["Agentic RAG Loop"]
        RET["Retrieve Law Store"] --> GR{"Grade Relevance?"}
        GR -- "Không đủ căn cứ" --> RW["Rewrite Query / Web Search"]
        RW --> RET
        GR -- "Đủ căn cứ" --> EV["Legal Evidence"]
    end
    
    W1 & W2 & W3 & W4 & W5 <--> MCP["MCP Server (Tools / Resources / Prompts)"]
    MCP <--> RAG
    MCP <--> CALC["Local Rule Tools (check_labor_rules)"]
    
    W1 & W2 & W3 & W4 & W5 --> FLAG{"Phát hiện điều khoản rủi ro?"}
    FLAG -- "Có / Confidence thấp" --> DEB
    FLAG -- "An toàn (SAFE)" --> AGG["Report Synthesizer & Checklist"]
    
    subgraph DEB["Selective Multi-Agent Debate (Tối đa 2 vòng)"]
        A1["Advocate Agent (Fast LLM)"] <--> A2["Corporate Counsel Agent (Fast LLM)"]
        A1 & A2 --> J["Judge Agent (Reasoning LLM + Citation Guardrail)"]
    end
    
    J --> AGG
    AGG --> MEM["Session Memory & Follow-up Q&A"]
    AGG --> OUT["Final Report (JSON + React/Vite UI + FastAPI + MD/CLI)"]
```

### 4.2. Đặc tả chi tiết 3 thành phần kỹ thuật

#### A. MCP Server (`vn-contractguard-legal`) & Client
Triển khai độc lập bằng Python (`mcp` SDK), hỗ trợ cả 2 transport: **`in_process`** (tốc độ cao cho eval hàng loạt) và **`stdio`** (giao thức MCP thực tế qua subprocess), cung cấp đủ **3 primitives** (trang 48):
- **Tools (4 công cụ):**
  - `search_law_db(query: str, law_name: str, top_k: int)`: Truy vấn kho luật Việt Nam (*BLLĐ 2019* — 38 điều bao gồm Điều 40, *BLDS 2015* & *LTM 2005*) bằng Hybrid TF-IDF word + char-ngram cosine retriever; trả về đầy đủ `title` và toàn văn `content` (đưa vào LLM qua `LegalCitation.prompt_text`).
  - `web_search_legal_update(query: str)`: Tìm kiếm nghị định/thông tư mới nhất (Tavily API hoặc fallback kho `legal_updates.json`: NĐ 145/2020, NĐ 283/2026, NĐ 293/2025, LDN 2020).
  - `check_labor_rules(...)`: *Local tool* kiểm tra định lượng chính xác bằng logic rule-based (thử việc 6/30/60/180 ngày, lương thử việc $\ge 85\%$, giờ làm/OT 4h/40h/200h/300h, cấm phạt tiền Điều 127, cấm giữ bản chính Điều 17, phạt thương mại $\le 8\%$ LTM Điều 301 vs dân sự BLDS Điều 418...).
  - `export_review_report(report_json: str, output_path: str, fmt: str)`: Xuất báo cáo ra Markdown/JSON.
- **Resources (3 tài nguyên):**
  - `law://checklists/labor_contract`: Checklist các điều khoản bắt buộc theo Điều 21 BLLĐ 2019.
  - `law://checklists/service_contract`: Checklist hợp đồng dịch vụ theo BLDS 2015.
  - `law://templates/redline_clauses`: Mẫu điều khoản chuẩn thay thế.
- **Prompts (1 mẫu prompt):**
  - `prompt_clause_audit`: Mẫu prompt chuẩn hóa cho việc rà soát điều khoản kèm trích dẫn.

#### B. Agentic RAG Pipeline
- **Chiến lược Adaptive (trang 33):** Điều khoản hành chính cơ bản (`admin_general` không có số liệu/chế tài) $\rightarrow$ `NO_RETRIEVAL`; điều khoản tiêu chuẩn $\rightarrow$ `SIMPLE_RAG`; điều khoản có số liệu, chế tài, chấm dứt, bảo mật hoặc ngôn ngữ đời thường $\rightarrow$ `AGENTIC_RAG`.
- **Vòng lặp tự sửa lỗi (Corrective Loop, trang 32):** Giới hạn cứng `max_rag_retries = 2`. Bộ chấm điểm liên quan (`_grade_relevance`, chạy deterministic theo ngưỡng điểm cosine và độ khớp khái niệm pháp lý) đánh giá kết quả truy hồi (`relevant` / `irrelevant`). Nếu `irrelevant`:
  - Lần 1: `Rewrite Query` (kết hợp từ điển ánh xạ thuật ngữ pháp lý + `fast_llm`) chuyển ngôn ngữ đời thường sang thuật ngữ pháp lý (VD: *"bắt đền tiền nghỉ ngang"* $\rightarrow$ *"đơn phương chấm dứt hợp đồng lao động trái pháp luật bồi thường chi phí đào tạo Điều 35 Điều 62"*).
  - Lần 2: Gọi `web_search_legal_update` kiểm tra nghị định/thông tư cập nhật.

#### C. Multi-Agent Hybrid Orchestration & Model Tiering
- **Parallel Analysis (On-demand Task Decomposition):**
  - Hệ thống định nghĩa **5 loại vai trò chuyên môn cố định** (`ProbationSalarySpecialist`, `TerminationPenaltySpecialist`, `ConfidentialityIPSpecialist`, `WorkingTimeLeaveSpecialist`, `AdminGeneralSpecialist`).
  - Lúc thực thi (`asyncio.gather`), chỉ những Specialist tương ứng với điều khoản thực có trong hợp đồng mới được kích hoạt (**số tác vụ song song động $N = \text{len(clauses)}$**), giúp giảm mạnh độ trễ và tránh lãng phí token.
  - Điều khoản bắt buộc bị bỏ trống vẫn được phát hiện ở bước `synthesize_report` thông qua đối chiếu MCP Resource `law://checklists/...`.
- **Selective Multi-Agent Debate & Citation Guardrail:**
  - Chỉ kích hoạt tranh luận (`max_debate_rounds = 2`) cho điều khoản bị gắn cờ (`violation_type != "SAFE"` hoặc `confidence_score < 0.85`).
  - Cả 3 bên (`AdvocateAgent`, `CorporateCounselAgent`, `JudgeAgent`) đều nhận chung `shared_context` gồm **toàn văn điều luật truy xuất được** (`prompt_text`) và kết quả từ công cụ định lượng `check_labor_rules`.
  - Tranh luận 2 chiều thực sự: `AdvocateAgent` (bảo vệ `user_role`; khi `user_role == "employer"` thì cảnh báo rủi ro phạt hành chính / điều khoản vô hiệu) $\leftrightarrow$ `CorporateCounselAgent` (kiểm tra ngoại lệ pháp lý); từ vòng 2 trở đi, `AdvocateAgent` nhận trực tiếp `counsel_view` vòng trước để phản pháo, và toàn bộ biên bản 2 vòng (`debate_transcript`) được giữ nguyên cho `JudgeAgent`.
  - `JudgeAgent` tổng hợp phán quyết theo `LABEL_GUIDE` chung, chọn trích dẫn từ `law_catalog` đóng (chống bịa điều luật), giữ nguyên `suggested_redline` do AI viết, chỉ bác cảnh báo công cụ định lượng khi `tool_error` hợp lệ (lọc sentinel `"Không có"`/`"None"` và có trích dẫn khớp điều khoản gốc), và áp dụng **Citation Guardrail** (mọi cảnh báo `ILLEGAL` bắt buộc có $\ge 1$ `LegalCitation` xác thực; điều khoản `SAFE`/`UNFAVORABLE` xóa trích dẫn thừa).
- **Model Tiering (Tách Code Deterministic, Fast LLM & Deep Reasoning, trang 11 & 16–17):**
  - **Tầng Deterministic Code (0 LLM):** Đọc file (`pypdf`, `docx_reader.py` đọc bảng Word & auto-numbering), `PIIMasker`, `split_clauses` (chia điều dài `D3-1`/`D3-2`), `detect_contract_type`, `classify_clause_category`, RAG `_grade_relevance`, MCP `check_labor_rules`, và tính `safety_score` (trừ tối đa 1 lần/điều gốc).
  - **Tầng Fast / Execution (`fast_llm`):** RAG Query Rewrite (`agentic_rag.py`), Specialist Agents (`specialists.py`), Advocate & Corporate Counsel Agents (`debate.py`) — VD: `gemini-3.5-flash-lite`, `gpt-4.1-mini` / `deepseek-flash`, `qwen2.5:7b`.
  - **Tầng Deep Reasoning (`reasoning_llm`):** `JudgeAgent` (`debate.py`) và `FollowUpAgent` (`memory.py`) — VD: `gemini-3-flash-preview`, `gpt-5.4-mini` / `deepseek-v4-pro`, `deepseek-r1:14b`.
  - Hệ thống chạy thuần LLM thật (`gemini`, `openai`, `ollama`, đã gỡ bỏ hoàn toàn chế độ offline heuristic trong `src/`); unit test dùng `StubLLMProvider` cô lập trong `tests/conftest.py`.

### 4.3. Yêu cầu chức năng & Phi chức năng

| Loại | Đặc tả cụ thể |
| :--- | :--- |
| **Functional (FR)** | - Upload và trích xuất cấu trúc điều khoản từ `.pdf`, `.docx`, `.txt`, `.md` tiếng Việt.<br>- Tự động phân loại 3 nhóm: **Trái luật (`ILLEGAL`)**, **Bất lợi thương mại (`UNFAVORABLE`)**, và **An toàn (`SAFE`)**.<br>- Bắt buộc đính kèm trích dẫn Điều/Khoản cụ thể cho mọi cảnh báo `ILLEGAL` (Citation Guardrail).<br>- Hiển thị **Reasoning Trace**, lịch sử tranh luận giữa các agent và danh sách điều khoản bắt buộc bị thiếu.<br>- Hỗ trợ hỏi đáp tiếp (follow-up Q&A) dựa trên **SessionMemory** của phiên rà soát hiện tại. |
| **Non-Functional (NFR)** | - **Độ trễ:** Tối ưu nhờ chạy Parallel + Selective Debate; hỗ trợ giới hạn `--concurrency` & `--delay` khi chạy benchmark hàng loạt để tránh rate-limit (429).<br>- **Tính chống lặp vô hạn:** Giới hạn cứng `max_rag_retries = 2`, `max_debate_rounds = 2`.<br>- **Tính mô-đun:** Có thể thêm bộ luật mới vào MCP Server mà không phải sửa code của Agent Orchestrator.<br>- **An toàn dữ liệu:** Ẩn danh hóa (masking) CCCD/CMND, SĐT, email, số tài khoản ngân hàng trước khi gửi ra LLM API ngoài; API key luôn truyền qua HTTP header (không qua URL). |

### 4.4. Tech Stack triển khai
- **Runtime & Packaging:** Python `3.12` quản lý bằng `uv` (`pyproject.toml`).
- **Orchestration Framework:** `LangGraph` (`StateGraph`) + `langchain-core`.
- **Protocol:** `MCP Python SDK` (`mcp`, hỗ trợ `in_process` và `stdio`).
- **Retrieval & Metrics:** Hybrid TF-IDF word + char-ngram cosine retriever (`scikit-learn`, `numpy`), dễ mở rộng sang Vector DB (`ChromaDB`/`Qdrant`).
- **Giao diện & CLI:** `Typer` + `Rich` (`vn-contractguard audit`, `vn-contractguard mcp-info`, `vn-contractguard serve`), Backend `FastAPI` (`src/vn_contractguard/api.py`), và Frontend `React + Vite + TypeScript + Tailwind CSS` (`frontend/`).
- **Kiểm thử & Lint:** `pytest`, `pytest-asyncio`, `ruff`.

### 4.5. Kế hoạch đánh giá (Evaluation Specs — 4 tầng & 200 mẫu)

#### A. Tập dữ liệu kiểm thử (`eval/dataset_200.json`)
Gồm **200 điều khoản mẫu** (`S001`–`S200`, sinh tự động và kiểm định không trùng lặp bởi `eval/generate_dataset.py`), bao phủ cả Hợp đồng Lao động và Hợp đồng Dịch vụ:
- **70 mẫu `ILLEGAL`:** gồm 42 mẫu vi phạm trực diện + **28 mẫu gài ngôn ngữ đời thường/lách luật (`colloquial_illegal`)** để kiểm thử khả năng *Query Rewrite* của Agentic RAG.
- **50 mẫu `UNFAVORABLE`:** hợp pháp nhưng bất lợi thương mại (NCA 2–3 năm không trợ cấp, chuyển giao SHTT sản phẩm cá nhân ngoài giờ, thanh toán 90–120 ngày, tự động gia hạn...).
- **80 mẫu `SAFE`:** gồm 50 mẫu hợp pháp chuẩn + **30 mẫu gài hợp lệ (`safe_trap`)** dễ gây báo lỗi oan (thử việc 180 ngày cho Giám đốc doanh nghiệp theo LDN 2020, lương thử việc 85%, phạt 8% thương mại, tăng ca 300h/năm ngành đặc thù, phạt dân sự BLDS Điều 418...).

#### B. 4 tầng độ đo (Metrics)
1. **Tầng 1 — Phân loại & Kháng bẫy (`scikit-learn`):** `ILLEGAL Precision / Recall / F1`, `Macro-F1` (3 lớp), `SAFE FPR`, **`Tricky SAFE Trap FPR`** (đo hiệu quả gỡ lỗi oan của Debate), **`Colloquial Illegal Recall`** (đo hiệu quả viết lại query của Agentic RAG), và `Severity Accuracy`.
2. **Tầng 2 — Trích dẫn & Tự sửa lỗi:** `Citation Precision / Recall / Exact Match` (đối chiếu chính xác `BLLĐ 2019 - Điều XX`, chống bịa luật), `Self-Correction Rate` và `Self-Correction Gain` (mức tăng `Macro-F1` so với `simple_rag`).
3. **Tầng 3 — Chất lượng lập luận & Redline (đánh giá định tính / mở rộng):** Kiểm tra chất lượng câu chữ sửa đổi (`suggested_redline`) và tính khách quan của tranh luận bằng *LLM-as-a-Judge* hoặc chấm mẫu thủ công (các tầng 1, 2, 4 được tính tự động hoàn toàn trong `eval/run_eval.py`).
4. **Tầng 4 — Hiệu năng & Chi phí hệ thống:** `Avg Latency (ms/sample)`, `MCP Tool Success Rate`, `LLM Calls`, `Prompt/Completion Tokens` và ước tính chi phí USD.

#### C. Thực nghiệm Ablation Study (4 cấu hình)
Chạy cùng tập dữ liệu trên 4 cấu hình (`eval/run_eval.py --provider <gemini|openai|ollama>`) để tách bạch đóng góp của từng kỹ thuật:
1. **`zero_shot`:** Chỉ 1 LLM, không RAG, không MCP rules, không Debate.
2. **`simple_rag`:** RAG 1 bước (top-K), không tự đánh giá/viết lại truy vấn, không Debate.
3. **`agentic_rag`:** Agentic RAG đầy đủ (Adaptive + Grade + Rewrite + Web fallback), không Debate/MCP rules.
4. **`full`:** Full Hybrid System (Agentic RAG + Parallel Specialists + Selective Multi-Agent Debate + MCP Local Rule Tools).

### 4.6. Hạn chế kiến trúc & Hướng phát triển (Limitations & Future Work)
- **Điều khoản gộp nhiều chủ đề:** Mỗi điều khoản hiện được gán 1 `category` chính khi tách; hệ thống bù đắp bằng việc chạy Agentic RAG trên toàn bộ kho luật và MCP `check_labor_rules` toàn diện ở mọi nhánh.
- **Mâu thuẫn chéo giữa nhiều điều khoản (Cross-clause conflict):** Do các nhánh Parallel Specialist xử lý từng điều khoản độc lập, việc phát hiện mâu thuẫn chéo giữa Điều A và Điều B (VD: quy định giờ làm ở Điều 3 mâu thuẫn với lương OT ở Điều 8) là hướng mở rộng tự nhiên bằng cách bổ sung node `CrossClauseChecker` sau bước fan-in ở `synthesize_report`.
- **Mở rộng bộ luật & Embedding:** Có thể cắm thêm *Luật Nhà ở 2023*, *Luật Sở hữu trí tuệ* vào MCP Server và nâng cấp retriever sang Dense Embedding (`bge-m3` / `text-embedding-3-small`) mà không cần sửa kiến trúc LangGraph.

---

## Phụ lục: Hướng thay thế (Lĩnh vực Kỹ thuật Phần mềm / DevOps)

Nếu muốn làm thuần về **Kỹ thuật Phần mềm (DevOps/SE)** thay vì Pháp lý, có thể giữ nguyên bộ 3 kỹ thuật trên (*Agentic RAG + Multi-Agent Debate + MCP*) cho bài toán **Tự động Điều tra Sự cố & Gợi ý Bản vá (Autonomous Bug Triage & PR Reviewer)**:
- **MCP Server:** Kết nối với GitHub/Git local và Log hệ thống.
- **Agentic RAG:** Tìm kiếm codebase & tài liệu kiến trúc có chấm điểm và viết lại truy vấn.
- **Multi-Agent Debate:** Tranh luận giữa các agent chuyên môn về nguyên nhân gốc (Root Cause) và rủi ro bảo mật/hiệu năng của bản vá.
