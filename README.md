# VN-ContractGuard

Công cụ rà soát hợp đồng lao động và hợp đồng dịch vụ tại Việt Nam. Dán hợp đồng vào, hệ thống cho biết điều nào **trái luật**, điều nào **bất lợi**, kèm căn cứ pháp lý và câu nên sửa.

Đồ án môn CS311, sử dụng ba kỹ thuật: **Agentic RAG**, **Multi-Agent Debate** (LangGraph) và **MCP**.

## Chạy trên máy của bạn

### 1. Cài công cụ (chỉ làm một lần)

| Công cụ | Windows | macOS / Linux |
|---|---|---|
| [Git](https://git-scm.com/downloads) | `winget install Git.Git` | có sẵn hoặc cài qua trình quản lý gói |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | `winget install astral-sh.uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| [Node.js](https://nodejs.org/) bản LTS | `winget install OpenJS.NodeJS.LTS` | tải từ trang chủ |

Cài xong thì **mở lại terminal**. Không cần cài Python riêng, `uv` sẽ tự tải đúng phiên bản.

### 2. Tải code và cài thư viện

```bash
git clone https://github.com/tnklac/VN-ContractGuard.git
cd VN-ContractGuard
uv sync --extra dev
cd frontend
npm ci
npm run build
cd ..
```

### 3. Điền khóa AI

Ứng dụng cần một mô hình AI để chạy. Tạo file `.env` từ file mẫu:

```bash
cp .env.example .env
```

Mở `.env` và điền theo **một** trong hai cách:

**Gemini** (lấy key tại [Google AI Studio](https://aistudio.google.com/apikey), có gói miễn phí nhưng giới hạn số lượt gọi):

```env
LLM_PROVIDER=gemini
FAST_MODEL=gemini-3.5-flash-lite
REASONING_MODEL=gemini-3-flash-preview
GEMINI_API_KEY=key_của_bạn
```

**DeepSeek** (trả phí, cũng dùng được cho dịch vụ khác tương thích OpenAI):

```env
LLM_PROVIDER=openai
FAST_MODEL=deepseek-flash
REASONING_MODEL=deepseek-flash
OPENAI_API_KEY=key_của_bạn
OPENAI_BASE_URL=https://api.deepseek.com
```

> Không đưa file `.env` lên GitHub và không gửi key vào nhóm chat. Git đã bỏ qua file này.

### 4. Mở ứng dụng

```bash
uv run vn-contractguard serve --port 8000
```

Mở http://127.0.0.1:8000, bấm **Mẫu HĐ Lao động**, rồi bấm **Kiểm tra hợp đồng**. Nhấn `Ctrl + C` trong terminal để tắt. Sửa `.env` xong thì tắt server rồi chạy lại lệnh trên.

Hợp đồng 5 điều ngắn mất khoảng 1 đến 2 phút. Hợp đồng dài nhiều trang có thể mất 5 phút hoặc hơn với Gemini miễn phí, do giới hạn số lượt gọi mỗi phút.

### Cập nhật khi có code mới

```bash
git switch main
git pull
uv sync --extra dev
cd frontend
npm ci
npm run build
cd ..
```

### Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Không nhận lệnh `uv` hoặc `npm` | Mở lại terminal sau khi cài |
| PowerShell báo `running scripts is disabled` khi chạy `npm` | Dùng `npm.cmd` thay cho `npm` |
| Trang web báo `Not Found` | Chưa build giao diện: làm lại phần `frontend` ở bước 2 rồi khởi động lại server |
| Vẫn thấy giao diện cũ | Build lại giao diện rồi nhấn `Ctrl + F5` |
| Cổng 8000 đang bận | Đổi thành `--port 8001` và mở địa chỉ tương ứng |
| Kiểm tra hợp đồng báo lỗi, terminal ghi `..._API_KEY is required` | Chưa điền key ở bước 3, hoặc key không khớp với `LLM_PROVIDER` |
| Báo lỗi `Connection closed` | MCP server đã dừng: khởi động lại ứng dụng |
| AI báo lỗi model | Kiểm tra tên model trong `.env` khớp với `LLM_PROVIDER` |
| Gemini rất chậm hoặc báo lỗi 429 | Hết lượt miễn phí tạm thời, chờ vài phút hoặc đổi sang DeepSeek |

## Hợp đồng nào dùng được

- File Word (`.docx`), PDF có chữ, PDF scan, `.txt`, `.md`, hoặc dán văn bản. Đọc được cả bảng và số thứ tự tự động của Word.
- Nhận các kiểu tiêu đề `Điều 1`, `I.`, `1.`, `1/` và mục con `1.1`, `1.1.1`. Điều dài được tách theo mục con.
- **PDF scan** được nhận dạng chữ ngay trên máy, mất khoảng 5 đến 10 giây mỗi hợp đồng. Bản scan mờ có thể bị đọc sai chữ, nên hãy đối chiếu lại với bản gốc.
- **Chưa hỗ trợ:** ảnh chụp rời (`.jpg`, `.png`), file `.doc` cũ, hợp đồng chỉ có tiếng Anh. Hợp đồng không đánh số vẫn chạy nhưng chỉ được chia theo độ dài.

## Hệ thống hoạt động thế nào

```text
Hợp đồng
  → Che thông tin cá nhân, tách từng điều        (không dùng AI)
  → Phân điều khoản về 5 chuyên viên             (theo từ khóa, không dùng AI)
  → Tra luật, kiểm tra số liệu                   (Agentic RAG, gọi công cụ qua MCP)
  → Chuyên viên AI gắn nhãn
  → Điều bị nghi ngờ thì tranh luận               (Advocate ↔ Counsel → Judge)
  → Báo cáo: điểm an toàn, căn cứ, câu sửa
```

- **Agentic RAG:** tự chọn cách tra luật (`NO_RETRIEVAL`, `SIMPLE_RAG`, `AGENTIC_RAG`). Nếu kết quả lần đầu chưa sát, hệ thống viết lại câu hỏi bằng thuật ngữ pháp lý rồi tra lại tối đa một lần trên cùng kho luật cục bộ (không tìm kiếm web).
- **5 chuyên viên AI:** các điều khoản được phân theo từ khóa, một chuyên viên có thể nhận nhiều điều và xét từng điều riêng. Cả năm dùng chung một mô hình, khác nhau ở 5 hướng dẫn chuyên môn riêng (ở chế độ `full`) và cùng tuân theo quy tắc phân loại chuẩn (`LABEL_GUIDE`, trong đó điều khoản trái luật luôn là `ILLEGAL` kể cả với vai trò `employer`).
- **Debate có chọn lọc:** chỉ mở khi điều khoản bị gắn nhãn xấu hoặc AI chưa chắc chắn (độ tin cậy dưới 85%), mỗi điều tranh luận riêng 2 chiều (`Advocate ↔ Counsel → Judge`) trong 2 vòng. Judge chỉ được trích điều luật từ danh mục đóng lấy trong kho (tối đa 40 kết quả phù hợp). Không có điều nào áp dụng trực tiếp thì hạ từ "trái luật" xuống "bất lợi".
- **MCP:** giao thức (`stdio`) để 5 chuyên viên gọi 3 công cụ (`search_law_db`, `check_labor_rules`, `export_review_report`) và đọc 2 tài nguyên checklist từ một server chạy riêng.
- **[Kho luật](data/laws/README.md)** có 3.311 điều từ 32 văn bản: 24 văn bản mặc định (2.758 điều) và 8 văn bản lịch sử (553 điều), cộng 1 mục tương thích (`LDN 2020 - Điều 4 khoản 24`) thành 3.312 mục lập chỉ mục. Văn bản lịch sử cần được chỉ rõ tên khi tra, ví dụ `search_law_db(query="Điều 23", law_name="BLLĐ 2012")`. Hệ thống không tự chọn luật theo ngày ký.

Chi tiết thiết kế nằm trong [docs/SPECS.md](docs/SPECS.md), mô tả bài toán trong [docs/problem.md](docs/problem.md), biên bản kiểm tra trong [docs/REVIEW.md](docs/REVIEW.md).

## Dành cho người phát triển

```text
src/vn_contractguard/   agents/ (chuyên viên, debate), rag/, mcp_server/, llm/, api.py, cli.py
frontend/               giao diện React + Vite + Tailwind
data/laws/              kho luật (3.311 điều từ 32 văn bản, 3.312 mục lập chỉ mục)
docs/                   tài liệu đề tài (problem.md, SPECS.md, REVIEW.md, sơ đồ pipeline, bài giảng)
eval/                   bộ đánh giá (dataset_200.json, hdld_raw_20/) và script tính điểm
tests/                  112 test tự động (pytest)
```

**Sửa giao diện và thấy thay đổi ngay:** chạy hai terminal rồi mở http://localhost:5173.

```bash
# Terminal 1
uv run vn-contractguard serve --port 8000 --reload

# Terminal 2
cd frontend
npm run dev
```

**Kiểm tra trước khi tạo Pull Request:**

```bash
uv run pytest
uv run ruff check src tests eval
```

**Dùng bằng dòng lệnh:**

```bash
uv run vn-contractguard audit hop_dong.pdf --role employee --output report.md
uv run vn-contractguard mcp-info
uv run python -m vn_contractguard.mcp_server.server   # chạy MCP server qua stdio
```
