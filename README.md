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

### 3. Mở ứng dụng

```bash
uv run vn-contractguard serve --port 8000
```

Mở http://127.0.0.1:8000, bấm **Mẫu HĐ Lao động**, rồi bấm **Kiểm tra hợp đồng**. Nhấn `Ctrl + C` trong terminal để tắt.

Khi chưa cấu hình gì, ứng dụng chạy ở chế độ **offline**: có kết quả ngay và miễn phí, nhưng chỉ dò từ khóa và lời tranh luận là câu soạn sẵn. Muốn dùng AI thật, làm tiếp bước 4.

### 4. Dùng AI thật

Tạo file `.env` từ file mẫu:

```bash
cp .env.example .env
```

Mở `.env` và điền theo **một** trong hai cách:

**Gemini** (lấy key tại [Google AI Studio](https://aistudio.google.com/apikey), có gói miễn phí nhưng giới hạn số lượt gọi):

```env
LLM_PROVIDER=gemini
FAST_MODEL=gemini-3.5-flash-lite
REASONING_MODEL=gemini-3.5-flash-lite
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

Tắt server rồi chạy lại bước 3. Hợp đồng 5 điều ngắn mất khoảng 1 đến 2 phút. Hợp đồng dài nhiều trang có thể mất 5 phút hoặc hơn với Gemini miễn phí, do giới hạn số lượt gọi mỗi phút.

> Không đưa file `.env` lên GitHub và không gửi key vào nhóm chat. Git đã bỏ qua file này.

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
| AI báo lỗi model | Kiểm tra tên model trong `.env` khớp với `LLM_PROVIDER` |
| Gemini rất chậm hoặc báo lỗi 429 | Hết lượt miễn phí tạm thời, chờ vài phút hoặc dùng chế độ offline |

## Hợp đồng nào dùng được

- File Word (`.docx`), PDF có chữ, `.txt`, `.md`, hoặc dán văn bản. Đọc được cả bảng và số thứ tự tự động của Word.
- Nhận các kiểu tiêu đề `Điều 1`, `I.`, `1.`, `1/` và mục con `1.1`, `1.1.1`. Điều dài được tách theo mục con.
- **Chưa hỗ trợ:** PDF scan hoặc ảnh chụp, file `.doc` cũ, hợp đồng chỉ có tiếng Anh. Hợp đồng không đánh số vẫn chạy nhưng chỉ được chia theo độ dài.

## Hệ thống hoạt động thế nào

```text
Hợp đồng
  → Che thông tin cá nhân, tách từng điều        (không dùng AI)
  → Tra luật + công cụ kiểm tra số liệu           (Agentic RAG, MCP)
  → Chuyên viên AI gắn nhãn
  → Điều bị nghi ngờ thì tranh luận               (Advocate ↔ Counsel → Judge)
  → Báo cáo: điểm an toàn, căn cứ, câu sửa
```

- **Agentic RAG:** tự chọn cách tra luật. Kết quả chưa sát thì viết lại câu hỏi rồi tra lại, tối đa 2 lần.
- **5 chuyên viên AI:** mỗi điều giao cho một chuyên viên theo từ khóa. Cả năm dùng chung một mô hình, khác nhau ở phần hướng dẫn chuyên môn.
- **Debate có chọn lọc:** chỉ mở khi điều khoản bị gắn nhãn xấu hoặc AI chưa chắc chắn. Judge chỉ được trích điều luật có trong kho. Không có điều nào áp dụng trực tiếp thì không kết luận "trái luật".
- **MCP:** cung cấp 4 công cụ (tra luật, tra văn bản cập nhật, kiểm tra số liệu, xuất báo cáo), 3 tài nguyên và 1 prompt mẫu. Server chạy ở tiến trình riêng, mọi lượt gọi công cụ đều qua giao thức MCP (`stdio`).
- **Kho luật:** 63 mục trong `data/laws/`, gồm Bộ luật Lao động 2019, Bộ luật Dân sự 2015, Luật Thương mại 2005 và các văn bản liên quan.

Chi tiết thiết kế nằm trong [SPECS.md](SPECS.md), mô tả bài toán trong [problem.md](problem.md).

## Dành cho người phát triển

```text
src/vn_contractguard/   agents/ (chuyên viên, debate), rag/, mcp_server/, llm/, api.py, cli.py
frontend/               giao diện React + Vite + Tailwind
data/laws/              kho luật
docs/                   tài liệu đề tài (problem.md, SPECS.md, REVIEW.md, slide)
eval/                   bộ 200 câu và script đánh giá
tests/                  test tự động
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

**Đánh giá 4 chế độ** (`zero_shot`, `simple_rag`, `agentic_rag`, `full`) với LLM thật (`gemini`, `openai`, hoặc `ollama`):

```bash
# Chạy thử 20 câu phân tầng trước để kiểm tra chi phí & tốc độ
uv run python eval/run_eval.py --provider openai --limit 20 --output-suffix _thu

# Hoặc chạy với Gemini (có delay tránh giới hạn RPM gói miễn phí)
uv run python eval/run_eval.py --provider gemini --limit 20 --concurrency 1 --delay 2.5 --output-suffix _gemini20
```

Kết quả được lưu trong `eval/results/`. Chạy toàn bộ 200 câu với API trả phí sẽ tốn token, nên kiểm tra trước với `--limit 20`.
