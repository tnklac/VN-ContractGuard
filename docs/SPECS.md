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
| Đọc file | pypdf, python-docx |
| Backend, CLI | FastAPI, Typer |
| Giao diện | React 19, Vite, TypeScript, Tailwind CSS 4 |
| Kiểm thử | pytest, ruff |

## 2. Cấu trúc thư mục

```text
VN-ContractGuard/
├── data/laws/               3.311 điều từ 32 văn bản
│   ├── texts/                   Nội dung từng điều, phiên bản, nguồn và trang PDF
│   ├── blld_2012.json           Từ khóa và tóm tắt BLLĐ 2012
│   ├── blld_2019.json           Từ khóa và tóm tắt BLLĐ 2019
│   ├── blds_2015_ltm_2005.json  Từ khóa và tóm tắt BLDS, LTM
│   └── legal_updates.json       Từ khóa và tóm tắt văn bản liên quan
├── src/vn_contractguard/
│   ├── parser/              đọc file, ẩn dữ liệu cá nhân, tách và phân loại điều khoản
│   ├── agents/
│   │   ├── graph.py             luồng LangGraph, tính điểm
│   │   ├── specialists.py       5 agent chuyên viên
│   │   ├── debate.py            Advocate, Counsel, Judge
│   │   └── memory.py            hỏi đáp sau khi có báo cáo
│   ├── rag/agentic_rag.py   chọn cách tra luật, tra lại khi chưa sát
│   ├── mcp_client.py        đường duy nhất để agent gọi công cụ
│   ├── mcp_server/          MCP server, chạy ở tiến trình riêng
│   │   ├── server.py            khai báo tools, resources, prompt
│   │   ├── law_store.py         kho luật và tìm kiếm
│   │   └── rules.py             so số liệu với luật
│   ├── llm/                 Gemini, OpenAI/DeepSeek, Ollama
│   ├── models.py            kiểu dữ liệu dùng chung
│   ├── config.py            đọc cấu hình từ .env
│   ├── pipeline.py          gói toàn bộ luồng cho API và CLI
│   ├── api.py               web backend
│   └── cli.py               lệnh vn-contractguard
├── frontend/                giao diện web
├── eval/                    script tính điểm
├── tests/                   test tự động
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
- **`LegalCitation`**: một căn cứ pháp lý. `citation_key` có dạng `BLLĐ 2019 - Điều 25`.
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

- `MCPClientWrapper` khởi động server ở tiến trình riêng và giao tiếp qua `stdio`. Web và CLI đều đi qua đây, **không có đường gọi thẳng hàm**.
- Web giữ một kết nối dùng chung. Mỗi lần rà soát có bộ đếm lượt gọi riêng.
- Mất kết nối thì dừng rà soát và báo lỗi.
- Code quyết định gọi công cụ nào, không phải LLM.

### Server (`mcp_server/server.py`)

**3 tools**

| Tool | Tham số chính | Dùng khi |
|---|---|---|
| `search_law_db` | `query`, `law_name`, `top_k` | Tra luật, lấy danh mục điều luật cho Judge, hỏi đáp thêm |
| `check_labor_rules` | `clause_text`, `contract_type`, `contract_context` | Kiểm tra mọi điều khoản ở chế độ `full` |
| `export_review_report` | `report_json`, `output_path`, `fmt` | Xuất báo cáo `.md` hoặc `.json` |

**3 resources, 1 prompt**

| Tên | Trạng thái |
|---|---|
| `law://checklists/labor_contract`, `law://checklists/service_contract` | Dùng để tìm nội dung bắt buộc còn thiếu |
| `law://templates/redline_clauses`, `prompt_clause_audit` | Có sẵn cho MCP client khác, hệ thống chưa dùng tới |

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

**Tra lại (tối đa 1 lần):** kết quả có điểm cao nhất dưới 0,25 bị coi là chưa sát. Với điều khoản dùng lời đời thường, ngưỡng của lần tra đầu là 0,35.
Khi đó hệ thống viết lại câu hỏi bằng từ điển thuật ngữ và `fast_llm`, rồi gọi lại `search_law_db`. Không tìm trên web: căn cứ pháp lý chỉ lấy từ kho luật.

## 7. Agents

**Chuyên viên (`specialists.py`):** `classify_clause_category` đếm từ khóa để phân nhóm, không khớp thì vào `admin_general`. Cả 5 agent dùng `fast_llm`. Ở chế độ `full`, mỗi agent có hướng dẫn riêng trong `_SPECIALIST_SYSTEM_PROMPTS`; các chế độ khác dùng chung một prompt.

**Tranh luận (`debate.py`):**

| Agent | Mô hình | Vai trò |
|---|---|---|
| Advocate | `fast_llm` | Bảo vệ người dùng. Với `employer` thì cảnh báo nguy cơ bị phạt hoặc điều khoản vô hiệu |
| Counsel | `fast_llm` | Tìm ngoại lệ hợp pháp |
| Judge | `reasoning_llm` | Đọc biên bản đủ 2 vòng rồi kết luận |

**Ràng buộc sau khi Judge kết luận:**
- Công cụ đã báo vi phạm thì giữ `ILLEGAL`, trừ khi Judge chỉ ra đúng cụm từ bị đọc nhầm (`tool_error`).
- Công cụ không báo vi phạm thì Judge chọn từ tối đa 40 kết quả phù hợp do MCP trả về; điều không có trong kho bị loại.
- `ILLEGAL` mà không có căn cứ thì hạ xuống `UNFAVORABLE`.

## 8. Cấu hình (`.env`)

| Biến | Ý nghĩa |
|---|---|
| `LLM_PROVIDER` | `gemini`, `openai` (gồm DeepSeek, OpenRouter) hoặc `ollama` |
| `FAST_MODEL` | Mô hình cho chuyên viên, Advocate, Counsel và viết lại câu hỏi |
| `REASONING_MODEL` | Mô hình cho Judge và hỏi đáp thêm |
| `GEMINI_API_KEY`, `OPENAI_API_KEY` | Bắt buộc có key ứng với `LLM_PROVIDER` |
| `OPENAI_BASE_URL`, `OLLAMA_BASE_URL` | Địa chỉ dịch vụ |
| `MAX_DEBATE_ROUNDS` | Số vòng tranh luận, mặc định là 2 |

## 9. Kiểm thử

Test trong `tests/` dùng `StubLLMProvider` thay cho AI thật nên không tốn tiền. Phần gọi công cụ vẫn chạy qua MCP server thật.
