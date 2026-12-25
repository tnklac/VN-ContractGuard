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
1. **Tài liệu hợp đồng:** File `.pdf` hoặc `.docx` (hoặc văn bản thô).
2. **Ngữ cảnh người dùng (User Context):**
   - `user_role`: Vai trò người yêu cầu rà soát (VD: `"employee"` / `"freelancer"` / `"employer"`).
   - `contract_type`: Loại hợp đồng (VD: `"labor_contract"`, `"service_contract"` — có thể để `"auto"` để agent tự nhận diện).
   - `focus_areas` *(tùy chọn)*: Các mối quan tâm ưu tiên (VD: `["lương & thử việc", "chấm dứt hợp đồng", "bảo mật"]`).

### Output
Một báo cáo thẩm định có cấu trúc (**Structured JSON** để hiển thị lên Web UI và xuất file **Markdown/PDF**), gồm:
- **Executive Summary:** Điểm an toàn tổng thể (`0–100`), mức độ rủi ro chung (`LOW` / `MEDIUM` / `HIGH`), số lượng điều khoản vi phạm luật vs bất lợi thương mại.
- **Danh sách phát hiện chi tiết (`findings[]`):**
  ```json
  {
    "clause_id": "Điều 4.2",
    "original_text": "Thời gian thử việc là 90 ngày với mức lương bằng 75% lương chính thức.",
    "category": "Thử việc & Tiền lương",
    "severity": "HIGH",
    "violation_type": "ILLEGAL",
    "legal_citations": [
      {
        "law": "Bộ luật Lao động 2019",
        "article": "Điều 25 & Điều 26",
        "summary": "Thử việc tối đa 60 ngày (vị trí cần trình độ cao đẳng trở lên); lương thử việc ít nhất 85% mức lương chính thức."
      }
    ],
    "debate_summary": {
      "advocate_view": "Vi phạm trực tiếp quy định bắt buộc về trần thời gian và sàn lương thử việc.",
      "counsel_view": "Chỉ hợp lệ 180 ngày nếu là vị trí quản lý doanh nghiệp theo Luật Doanh nghiệp; mức 75% vẫn trái luật trong mọi trường hợp.",
      "judge_verdict": "Xác nhận vi phạm luật (HIGH). Cần sửa thời gian xuống <= 60 ngày và lương >= 85%."
    },
    "suggested_redline": "Thời gian thử việc là 60 ngày với mức lương bằng 85% mức lương chính thức.",
    "confidence_score": 0.94
  }
  ```
- **Reasoning Trace:** Nhật ký minh bạch các bước truy hồi luật, viết lại truy vấn (nếu có) và lập luận của các agent.

---

## 4. Đặc tả kỹ thuật (System Specs)

### 4.1. Kiến trúc hệ thống

```mermaid
flowchart TD
    U["User Input (PDF/DOCX + Role)"] --> P["Parser & Clause Splitter"]
    P --> R["Router / Orchestrator"]
    
    subgraph Parallel["Parallel Analysis (Theo nhóm điều khoản)"]
        W1["Agent Nhóm 1: Lương & Thử việc"]
        W2["Agent Nhóm 2: Chấm dứt & Phạt"]
        W3["Agent Nhóm 3: Bảo mật & SHTT"]
    end
    
    R --> W1 & W2 & W3
    
    subgraph RAG["Agentic RAG Loop"]
        RET["Retrieve Law Vector DB"] --> GR{"Grade Relevance?"}
        GR -- "Không đủ căn cứ" --> RW["Rewrite Query / Web Search"]
        RW --> RET
        GR -- "Đủ căn cứ" --> EV["Legal Evidence"]
    end
    
    W1 & W2 & W3 <--> MCP["MCP Server (Tools / Resources / Prompts)"]
    MCP <--> RAG
    MCP <--> CALC["Local Rule Tools (Tính lương/mức phạt)"]
    
    W1 & W2 & W3 --> FLAG{"Phát hiện điều khoản rủi ro?"}
    FLAG -- "Có" --> DEB
    FLAG -- "An toàn" --> AGG["Report Synthesizer"]
    
    subgraph DEB["Multi-Agent Debate (Cho điều khoản rủi ro)"]
        A1["Advocate Agent (Bảo vệ người ký)"] <--> A2["Corporate Counsel Agent (Pháp chế)"]
        A1 & A2 --> J["Judge Agent (Chốt mức rủi ro & Redline)"]
    end
    
    J --> AGG
    AGG --> OUT["Final Report (JSON + UI + PDF/MD)"]
```

### 4.2. Đặc tả chi tiết 3 thành phần kỹ thuật

#### A. MCP Server (`legal-mcp-server`)
Triển khai độc lập bằng Python (`FastMCP` / MCP SDK), cung cấp đủ **3 primitives** (trang 48):
- **Tools:**
  - `search_law_db(query: str, law_name: str, top_k: int)`: Truy vấn Vector DB chứa các bộ luật đã chia chunk theo Điều/Khoản.
  - `web_search_legal_update(query: str)`: Tìm kiếm nghị định/thông tư mới nhất (qua Tavily/DuckDuckGo) khi DB nội bộ không đủ căn cứ.
  - `check_labor_rules(probation_days: int, salary_ratio: float, job_level: str)`: *Local tool* kiểm tra định lượng chính xác bằng logic rule-based (tránh LLM tính toán sai số học).
  - `export_review_report(report_json: dict, format: str)`: Xuất file Markdown/PDF.
- **Resources:**
  - `law://checklists/labor_contract`: Danh mục kiểm tra chuẩn (checklist) các điều khoản bắt buộc theo Điều 21 BLLĐ 2019.
  - `law://templates/redline_clauses`: Mẫu điều khoản chuẩn thay thế.
- **Prompts:**
  - `prompt_clause_audit`: Mẫu prompt chuẩn hóa cho việc rà soát điều khoản kèm trích dẫn.

#### B. Agentic RAG Pipeline
- **Chiến lược Adaptive (trang 33):** Điều khoản hành chính cơ bản (tên công ty, địa chỉ) $\rightarrow$ *Không truy hồi*; điều khoản tiêu chuẩn $\rightarrow$ *Simple RAG*; điều khoản có số liệu, chế tài hoặc xung đột $\rightarrow$ *Agentic RAG*.
- **Vòng lặp tự sửa lỗi (Corrective Loop, trang 32):** Giới hạn `max_retries = 2`. Grader LLM chấm điểm tài liệu (`relevant` / `irrelevant`). Nếu `irrelevant`, Agent viết lại truy vấn theo thuật ngữ pháp lý (VD: *"bắt đền tiền nghỉ việc ngang"* $\rightarrow$ *"bồi thường chi phí đào tạo và đơn phương chấm dứt hợp đồng lao động trái pháp luật"*) rồi truy hồi lại hoặc gọi `web_search_legal_update`.

#### C. Multi-Agent Hybrid Orchestration
- **Parallel Execution:** Chạy đồng thời các Specialist Agents theo nhóm điều khoản để giảm độ trễ tổng thể.
- **Selective Debate (Tối ưu chi phí & tốc độ):** Chỉ kích hoạt vòng `Multi-Agent Debate` (tối đa **1–2 vòng phản biện**) cho các điều khoản bị gắn cờ nghi ngờ (`MEDIUM`/`HIGH`), tránh lãng phí token cho các điều khoản bình thường.
- **Model Selection (trang 16–17):** Áp dụng chiến lược phân tầng mô hình — dùng model nhỏ/nhanh (VD: `gpt-4o-mini` / `gemini-2.5-flash` / `Qwen2.5-7B`) cho bước phân loại, chấm điểm RAG; dùng model mạnh hơn cho `Judge Agent` để đảm bảo chất lượng lập luận và tổng hợp.

### 4.3. Yêu cầu chức năng & Phi chức năng

| Loại | Đặc tả cụ thể |
| :--- | :--- |
| **Functional (FR)** | - Upload và trích xuất cấu trúc điều khoản từ PDF/DOCX tiếng Việt.<br>- Tự động phát hiện 2 nhóm vấn đề: **Trái luật (`ILLEGAL`)** và **Bất lợi thương mại (`UNFAVORABLE`)**.<br>- Bắt buộc đính kèm trích dẫn Điều/Khoản cụ thể cho mọi cảnh báo `ILLEGAL` (không có trích dẫn $\rightarrow$ hạ độ tin cậy hoặc yêu cầu truy hồi lại).<br>- Hiển thị **Reasoning Trace** và lịch sử tranh luận giữa các agent trên giao diện.<br>- Cho phép người dùng hỏi đáp tiếp (follow-up Q&A) dựa trên **Memory** của phiên rà soát hiện tại. |
| **Non-Functional (NFR)** | - **Độ trễ:** $\le 45\text{s}$ cho một hợp đồng tiêu chuẩn 5–8 trang (nhờ chạy Parallel + Selective Debate).<br>- **Tính chống lặp vô hạn:** Giới hạn cứng `max_rag_retries = 2`, `max_debate_rounds = 2`.<br>- **Tính mô-đun:** Có thể thêm bộ luật mới (VD: *Luật Nhà ở 2023*) vào MCP Server mà không phải sửa code của Agent Orchestrator.<br>- **An toàn dữ liệu:** Ẩn danh hóa (masking) thông tin cá nhân (CCCD, số tài khoản, SĐT) trước khi gửi ra LLM API ngoài. |

### 4.4. Tech Stack gợi ý
- **Orchestration Framework:** `LangGraph` (được giới thiệu ở trang 12 — rất phù hợp vì kiểm soát luồng đồ thị rõ ràng cho vòng lặp Agentic RAG và nhánh Debate).
- **Protocol:** `MCP Python SDK` (`fastmcp`) chạy qua `stdio` hoặc `SSE`.
- **Vector Database:** `ChromaDB` hoặc `Qdrant` (local, nhẹ, dễ đóng gói Docker) + Embedding hỗ trợ tiếng Việt tốt (VD: `bge-m3` hoặc `text-embedding-3-small`).
- **UI Demo:** `Streamlit` hoặc `Chainlit` (hỗ trợ hiển thị streaming reasoning trace và highlight điều khoản rất nhanh).

### 4.5. Kế hoạch đánh giá cho báo cáo đồ án (Evaluation Specs)
Xây dựng một **Benchmark nhỏ gồm 15–20 hợp đồng mẫu** (từ mẫu thực tế, cài cắm 30–50 lỗi vi phạm luật đã biết trước đáp án *ground truth*) và so sánh **3 cấu hình**:
1. **Baseline 1:** Single LLM (Zero-shot prompt, không RAG).
2. **Baseline 2:** Simple RAG (truy hồi top-K một lần + 1 LLM).
3. **Proposed System:** Agentic RAG + Multi-Agent Debate + MCP.

**Các độ đo (Metrics):**
- **Precision / Recall / F1-score** trong việc phát hiện điều khoản sai luật.
- **Citation Accuracy:** Tỷ lệ trích dẫn đúng số Điều/Khoản (không bịa luật).
- **False Positive Rate:** Tỷ lệ báo lỗi nhầm (kỳ vọng giảm rõ rệt nhờ *Multi-Agent Debate*).
- **Latency & Token Cost:** Phân tích đánh đổi giữa chi phí/thời gian và độ chính xác.

---

## Phụ lục: Hướng thay thế (Lĩnh vực Kỹ thuật Phần mềm / DevOps)

Nếu muốn làm thuần về **Kỹ thuật Phần mềm (DevOps/SE)** thay vì Pháp lý, có thể giữ nguyên bộ 3 kỹ thuật trên (*Agentic RAG + Multi-Agent Debate + MCP*) cho bài toán **Tự động Điều tra Sự cố & Gợi ý Bản vá (Autonomous Bug Triage & PR Reviewer)**:
- **MCP Server:** Kết nối với GitHub/Git local và Log hệ thống.
- **Agentic RAG:** Tìm kiếm codebase & tài liệu kiến trúc có chấm điểm và viết lại truy vấn.
- **Multi-Agent Debate:** Tranh luận giữa các agent chuyên môn về nguyên nhân gốc (Root Cause) và rủi ro bảo mật/hiệu năng của bản vá.
