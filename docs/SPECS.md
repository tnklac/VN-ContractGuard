# Đặc tả kỹ thuật

Tài liệu tra cứu cho người sửa code. Bài toán và ý tưởng nằm trong [problem.md](problem.md).

---

## 1. Công nghệ

| Phần | Công nghệ |
|---|---|
| Ngôn ngữ | Python 3.12, quản lý bằng `uv` |
| Điều phối agent | LangGraph |
| Công cụ | MCP Python SDK, giao tiếp qua `stdio` |
| Tra luật | scikit-learn (TF-IDF theo từ và theo cụm ký tự, cộng điểm khi khớp từ khóa hoặc số điều) |
| Đọc file | pypdf, python-docx; PDF scan dùng Tesseract chạy trên máy (tesserocr, pypdfium2) |
| Backend, CLI | FastAPI, Typer |
| Giao diện | React 19, Vite, TypeScript, Tailwind CSS 4 |
| Kiểm thử | pytest, ruff |

## 2. Cấu trúc thư mục

```text
VN-ContractGuard/
├── data/laws/               3.311 điều từ 32 văn bản (24 mặc định = 2.758 điều, 8 lịch sử = 553 điều; 3.312 mục lập chỉ mục)
│   ├── texts/                   Nội dung từng điều, phiên bản, nguồn và trang PDF
│   ├── blld_2012.json           Từ khóa và tóm tắt BLLĐ 2012
│   ├── blld_2019.json           Từ khóa và tóm tắt BLLĐ 2019
│   ├── blds_2015_ltm_2005.json  Từ khóa và tóm tắt BLDS, LTM
│   └── legal_updates.json       Từ khóa và tóm tắt văn bản liên quan
├── src/vn_contractguard/
│   ├── parser/              đọc file, ẩn dữ liệu cá nhân, tách và phân loại điều khoản
│   ├── agents/
│   │   ├── graph.py             luồng LangGraph, tính điểm
│   │   ├── specialists.py       5 agent chuyên viên và LABEL_GUIDE
│   │   ├── debate.py            Advocate, Counsel, Judge
│   │   └── memory.py            hỏi đáp sau khi có báo cáo
│   ├── rag/agentic_rag.py   chọn cách tra luật, tra lại khi chưa sát
│   ├── mcp_client.py        đường duy nhất để agent gọi công cụ
│   ├── mcp_server/          MCP server, chạy ở tiến trình riêng
│   │   ├── server.py            khai báo 3 tools, 2 resources
│   │   ├── law_store.py         kho luật và tìm kiếm toàn văn / mã điều
│   │   └── rules.py             so số liệu với luật
│   ├── llm/                 Gemini, OpenAI/DeepSeek, Ollama
│   ├── models.py            kiểu dữ liệu dùng chung
│   ├── config.py            đọc cấu hình từ .env
│   ├── pipeline.py          gói toàn bộ luồng cho API và CLI
│   ├── api.py               web backend
│   └── cli.py               lệnh vn-contractguard
├── frontend/                giao diện web
├── eval/                    chấm điểm trên 20 hợp đồng scan (hdld_raw_20/, dataset_200.json, run_eval.py)
├── tests/                   test tự động (pytest)
└── docs/                    tài liệu
```

## 3. Dữ liệu chính (`models.py`)

| Kiểu | Giá trị |
|---|---|
| `UserRole` | `employee`, `freelancer`, `employer` |
| `ContractType` | `labor_contract`, `service_contract`, `auto` |
| `ViolationType` | `ILLEGAL`, `UNFAVORABLE`, `SAFE` |
| `Severity` | `LOW`, `MEDIUM`, `HIGH` |
| `ClauseCategory` | `probation_salary`, `termination_penalty`, `confidentiality_ip`, `working_time_leave`, `admin_general` |
| `RAGStrategy` | `NO_RETRIEVAL`, `SIMPLE_RAG`, `AGENTIC_RAG` |

- **`Clause`**: một điều khoản, gồm `clause_id`, `title`, `text`, `category`, `context`. `context` là tên hợp đồng và chức danh, gửi kèm mọi điều vì thường chỉ được ghi ở một chỗ.
- **`LegalCitation`**: một căn cứ pháp lý, gồm `law`, `law_short`, `article`, `summary`, `content`, `score`, `source_url` (URL bản công bố, kèm `#page=N` khi có số trang PDF) và `edition` (phiên bản/số hiệu văn bản). `citation_key` có dạng `BLLĐ 2019 - Điều 25`.
- **`ClauseFinding`**: kết quả của một điều khoản, gồm nhãn, mức độ, căn cứ, câu đề xuất sửa, độ tin cậy và `debate_summary` nếu có tranh luận.
- **`AuditReport`**: báo cáo cuối, gồm điểm, số điều mỗi loại, danh sách `ClauseFinding`, nội dung còn thiếu, `reasoning_trace` và `metrics`.

## 4. Luồng xử lý (`agents/graph.py`)

Bốn bước chạy lần lượt:

| Bước | Việc làm | Dùng AI |
|---|---|:-:|
| `parse_and_mask` | Ẩn dữ liệu cá nhân, nhận diện loại hợp đồng, tách điều. Điều dài hơn 800 ký tự được tách thành `D3-1`, `D3-2`... | |
| `parallel_specialist_analysis` | Tra luật, kiểm tra số liệu và gắn nhãn cho mọi điều cùng lúc | ✓ |
| `selective_debate` | Tranh luận riêng từng điều có nhãn khác `SAFE` hoặc độ tin cậy dưới 0,85 | ✓ |
| `synthesize_report` | Tính điểm, đối chiếu nội dung bắt buộc | |

**Điểm an toàn** bắt đầu từ 100:
- Mỗi điều `ILLEGAL` trừ 25, `UNFAVORABLE` trừ 10. Điều bị tách nhỏ chỉ trừ một lần, theo phần nặng nhất.
- Mỗi nội dung bắt buộc còn thiếu trừ 3, tối đa 9.

**Mức rủi ro:** `HIGH` nếu có điều `ILLEGAL` hoặc điểm dưới 60; `MEDIUM` nếu có điều `UNFAVORABLE` hoặc điểm dưới 85; còn lại là `LOW`.

**Bốn chế độ chạy.** Web luôn dùng `full`, các chế độ khác chọn được qua CLI hoặc API.

| `mode` | `search_law_db` | Tự tra lại | `check_labor_rules` | Tranh luận |
|---|:-:|:-:|:-:|:-:|
| `zero_shot` | | | | |
| `simple_rag` | ✓ | | | |
| `agentic_rag` | ✓ | ✓ | | |
| `full` | ✓ | ✓ | ✓ | ✓ |

## 5. MCP

MCP là giao thức giữa 5 agent với phần tra luật (`search_law_db`) và phần kiểm tra số liệu (`check_labor_rules`). Vòng lặp Agentic RAG chạy ở chương trình chính và gọi `search_law_db` qua MCP.

### Client (`mcp_client.py`)

- `MCPClientWrapper` khởi chạy tiến trình `python -m vn_contractguard.mcp_server.server` qua `stdio` (`StdioServerParameters` + `ClientSession`). Web và CLI đều đi qua đây, **không có đường gọi thẳng hàm**.
- Hỗ trợ truyền `session` đang mở để tái sử dụng kết nối: web giữ một `ClientSession` dùng chung trong vòng đời ứng dụng, mỗi lần rà soát tạo wrapper riêng với bộ đếm `mcp_calls_total` / `mcp_calls_success` riêng.
- `call_tool` bắt lỗi thường và trả `{"error": ..., "tool": name}`, riêng `MCPError` mã `CONNECTION_CLOSED` được ném lại để dừng rà soát, tránh trả báo cáo thiếu căn cứ. `read_resource` trả JSON lỗi khi đọc thất bại.
- Code quyết định gọi công cụ nào, không phải LLM.

### Server (`mcp_server/server.py`) và Kho luật (`mcp_server/law_store.py`)

- `LawStore` được khởi tạo trễ (lazy-load) một lần trong tiến trình server qua `@cache` (`_law_store()`).
- **Kho luật:** `3.311` điều chính thức từ `32` văn bản trong `data/laws/texts/` (`24` văn bản mặc định = `2.758` điều + `8` văn bản lịch sử = `553` điều), cộng `1` mục tương thích `LDN 2020 - Điều 4 khoản 24` phục vụ kiểm tra thử việc = **`3.312` mục lập chỉ mục**. Khi trùng mã điều, toàn văn trong `texts/` ghi đè tóm tắt ở các tệp JSON gốc và giữ lại `keywords`.
- **Tra cứu:**
  - *Tra mã điều chính xác:* truy vấn khớp dạng `<tên luật> - Điều X` (hoặc `query="Điều X", law_name="<tên luật>"`) trả về trực tiếp với điểm `1.0`; nếu số điều không tồn tại thì trả rỗng (không rơi về điều gần đúng).
  - *Tra toàn văn:* kết hợp TF-IDF theo từ trên `title + keywords + content` (trọng số `0,5`) và TF-IDF cụm ký tự 3–5 trên `title + keywords` (trọng số `0,35`), cộng thưởng khớp từ khóa (tối đa `0,25`) và thưởng khớp số điều.
  - *Văn bản lịch sử:* 8 văn bản đánh dấu `historical` bị loại khỏi kết quả mặc định và không tự kích hoạt theo ngày ký; chỉ trả về khi chỉ định rõ tên văn bản.

**3 tools**

| Tool | Tham số chính | Dùng khi |
|---|---|---|
| `search_law_db` | `query`, `law_name`, `top_k` | Tra luật, lấy danh mục điều luật cho Judge, hỏi đáp thêm |
| `check_labor_rules` | `clause_text`, `contract_type`, `contract_context` | Kiểm tra mọi điều khoản ở chế độ `full` |
| `export_review_report` | `report_json`, `output_path`, `fmt` | Xuất báo cáo `.md` hoặc `.json` |

**2 resources:** `law://checklists/labor_contract` và `law://checklists/service_contract`, danh sách nội dung bắt buộc để tìm phần hợp đồng còn thiếu.

### Quy tắc trong `check_labor_rules`

Code rút con số và dấu hiệu từ câu chữ, rồi so với luật. Vi phạm bất kỳ dòng nào thì nhãn là `ILLEGAL`.

| Nội dung | Giới hạn | Căn cứ |
|---|---|---|
| Thời gian thử việc | 180 ngày (quản lý doanh nghiệp), 60 (cao đẳng trở lên), 30 (trung cấp), 6 (việc khác); chỉ thử việc một lần | Điều 25 BLLĐ |
| Lương thử việc | Ít nhất 85% | Điều 26 BLLĐ |
| Giờ làm bình thường | Tối đa 8 giờ/ngày, 48 giờ/tuần | Điều 105 BLLĐ |
| Làm thêm | Tối đa 4 giờ/ngày, 40 giờ/tháng, 200 giờ/năm (ngành đặc thù 300) | Điều 107 BLLĐ |
| Nghỉ phép năm | Ít nhất 12 ngày | Điều 113 BLLĐ |
| Báo trước khi nghỉ việc | 45 ngày (không xác định thời hạn), 30 (12–36 tháng), 3 (dưới 12 tháng) | Điều 35 BLLĐ |
| Công ty đơn phương chấm dứt | Phải có căn cứ và báo trước | Điều 36 BLLĐ |
| Phạt tiền, cắt lương thay kỷ luật | Cấm | Điều 127 BLLĐ |
| Giữ giấy tờ gốc, bắt đặt cọc | Cấm | Điều 17 BLLĐ |
| Né bảo hiểm bắt buộc | Cấm | Điều 168 BLLĐ |
| Sa thải vì kết hôn, mang thai, nuôi con nhỏ | Cấm | Điều 137 BLLĐ |
| Phạt vi phạm hợp đồng thương mại | Tối đa 8% phần nghĩa vụ bị vi phạm | Điều 301 LTM |

## 6. Agentic RAG (`rag/agentic_rag.py`)

**Chọn cách tra:**
- `NO_RETRIEVAL`: điều khoản nhóm `admin_general`, không có con số và không có từ khóa pháp lý.
- `AGENTIC_RAG`: điều khoản có con số, có từ khóa rủi ro (phạt, đặt cọc, giữ bằng, tăng ca...), hoặc thuộc nhóm lương, chấm dứt, bảo mật.
- `SIMPLE_RAG`: các điều còn lại, chỉ tra một lần.

**Tra lại (tối đa 1 lần):** `_grade_relevance` coi kết quả có điểm cao nhất dưới `0,25` là chưa sát. Ở lần tra đầu, nếu điều khoản chứa cụm từ đời thường trong `_COLLOQUIAL_REWRITE_MAP` thì nâng ngưỡng lên `0,35`.
Khi chưa sát, hệ thống gọi `_rewrite_query` (kết hợp từ điển `_COLLOQUIAL_REWRITE_MAP` và `fast_llm`, tối đa 40 từ), rồi gọi lại `search_law_db(law_name="all", top_k=4)` trên cùng kho luật cục bộ `LawStore` và gộp tối đa 2 căn cứ điểm cao nhất. Hệ thống không tìm kiếm web: mọi căn cứ pháp lý chỉ lấy từ kho luật cục bộ.

## 7. Agents

**Quy tắc phân loại chung (`LABEL_GUIDE` trong `specialists.py`):** dùng chung cho cả 4 chế độ và `debate.py`, quy định 4 ranh giới bắt buộc:
1. `ILLEGAL` chỉ gán khi vi phạm quy định cấm cụ thể hoặc vượt/thấp hơn mức trần/sàn định lượng có căn cứ rõ ràng trong văn bản luật được cung cấp; nếu chỉ bất lợi một chiều hoặc chưa đủ căn cứ luật cụ thể thì gán `UNFAVORABLE`.
2. Không suy đoán `ILLEGAL` chỉ vì thiếu thông tin ngoại vi, phụ lục chưa đính kèm hoặc diễn đạt mập mờ (ví dụ "lương theo quy định riêng", "phụ lục đính kèm" nhưng chưa có phụ lục) → gán `UNFAVORABLE`.
3. Độc lập vai trò (`user_role`): điều khoản trái luật bắt buộc luôn là `ILLEGAL` bất kể `user_role` là gì; kể cả với `employer`, điều khoản trái luật vẫn vô hiệu và khiến doanh nghiệp chịu rủi ro xử phạt hành chính (tuyệt đối không gán `SAFE`).
4. `UNFAVORABLE` (không trái luật bắt buộc nhưng bất lợi, thiếu cân xứng hoặc thiếu rõ ràng) và `SAFE` (hợp pháp, không bất lợi đáng kể); `suggested_redline` phải là câu chữ thay thế hoàn chỉnh, dùng được ngay.

**Chuyên viên (`specialists.py`):** `classify_clause_category` đếm từ khóa để phân nhóm, không khớp thì vào `admin_general`. Cả 5 agent (`ProbationSalarySpecialist`, `TerminationPenaltySpecialist`, `ConfidentialityIPSpecialist`, `WorkingTimeLeaveSpecialist`, `AdminGeneralSpecialist`) dùng `fast_llm`. Chỉ chế độ `full` dùng 5 system prompt chuyên môn trong `_SPECIALIST_SYSTEM_PROMPTS`; các chế độ khác dùng chung một prompt cơ bản để tách biệt hiệu quả truy xuất khi đánh giá ablation.

**Tranh luận (`debate.py`):** tranh luận 2 chiều `AdvocateAgent` ↔ `CorporateCounselAgent` (mặc định `max_rounds=2`, mỗi lượt tối đa 120 từ), sau đó `JudgeAgent` phân xử.

| Agent | Mô hình | Vai trò |
|---|---|---|
| `AdvocateAgent` | `fast_llm` | Bảo vệ quyền lợi người dùng. Với `employer` thì chuyển sang cảnh báo rủi ro pháp lý, nguy cơ điều khoản vô hiệu hoặc bị xử phạt hành chính |
| `CorporateCounselAgent` | `fast_llm` | Kiểm tra ngoại lệ hợp pháp và thông lệ thị trường để tránh báo động giả |
| `JudgeAgent` | `reasoning_llm` | Đọc biên bản đủ các vòng rồi ra phán quyết cuối cùng |

**Ràng buộc sau khi Judge kết luận:**
- Công cụ `check_labor_rules` đã báo vi phạm thì giữ `ILLEGAL`, trừ khi Judge cung cấp `tool_error` hợp lệ qua `_normalize_tool_error` (không phải chuỗi rỗng/sentinel như `"không có"`, dài ít nhất 12 ký tự và phải chứa con số hoặc cụm 2 từ xuất hiện thật trong `clause_text`).
- Công cụ không báo vi phạm thì Judge chọn tối đa 2 căn cứ từ danh mục đóng `law_catalog` (`search_law_db` với `top_k=40`); mã không có trong danh mục bị loại.
- **Citation Guardrail:** mọi kết luận `ILLEGAL` không có ít nhất 1 căn cứ hợp lệ đều bị hạ xuống `UNFAVORABLE` (`MEDIUM`, `confidence_score <= 0,72`). Kết luận khác `ILLEGAL` để rỗng `legal_citations`.

## 8. Cấu hình (`.env`)

| Biến | Ý nghĩa |
|---|---|
| `LLM_PROVIDER` | `gemini`, `openai` (gồm DeepSeek, OpenRouter) hoặc `ollama` |
| `FAST_MODEL` | Mô hình cho chuyên viên, Advocate, Counsel và viết lại câu hỏi |
| `REASONING_MODEL` | Mô hình cho Judge và hỏi đáp thêm |
| `GEMINI_API_KEY`, `OPENAI_API_KEY` | Bắt buộc có key ứng với `LLM_PROVIDER` |
| `OPENAI_BASE_URL`, `OLLAMA_BASE_URL` | Địa chỉ dịch vụ |
| `MAX_DEBATE_ROUNDS` | Số vòng tranh luận, mặc định là 2 |

## 9. Đánh giá (`eval/`) và kiểm thử (`tests/`)

**Bộ dữ liệu đánh giá:**
- **`eval/dataset_200.json`**: 200 điều khoản tổng hợp (`70 ILLEGAL`, `50 UNFAVORABLE`, `80 SAFE`), dùng cho script ablation 4 chế độ (`eval/run_eval.py`) và tính chỉ số phân loại / trích dẫn (`eval/metrics.py`).
- **`eval/hdld_raw_20/`**: 20 hợp đồng lao động thực tế thu thập từ 4 hồ sơ công khai của các Sở Y tế, gồm 159 điều khoản đã được swarm kiểm chứng:
  - Mức hợp đồng (`labels.csv`, `manifest.json`): `12 ILLEGAL`, `8 UNFAVORABLE`, `0 SAFE`.
  - Mức điều khoản (`clause_labels.json`, `clause_labels.csv`): `19 ILLEGAL`, `70 UNFAVORABLE`, `70 SAFE`.
  - Tái tạo 20 tệp PDF gốc vào `eval/hdld_raw_20/raw/` (kèm kiểm tra SHA-256) bằng `uv run python eval/hdld_raw_20/restore_pdfs.py`.

**Kiểm thử tự động (`tests/`):** gồm 112 test dùng `StubLLMProvider` / `FakeLLM` thay cho AI thật nên không tốn chi phí API. Phần gọi công cụ vẫn chạy qua MCP server thật (`stdio`).
