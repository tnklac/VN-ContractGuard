# Biên bản kiểm tra

Kiểm tra ngày 29/12/2026 trên `main @ 8a63113`. Biên bản của các phiên bản trước nằm trong lịch sử Git.

| Hạng mục | Kết quả | Cách kiểm tra |
|---|---|---|
| Test tự động | 112/112 đạt | `uv run pytest` (gồm MCP `stdio` thật, `LawStore`, RAG, debate, rules, parser, API, CLI) |
| Kiểm tra code | Không lỗi | `uv run ruff check src tests eval` |
| Giao diện | Build thành công | `npm run build` (`tsc -b && vite build`) trong `frontend/` |
| Kho luật | 3.311 điều từ 32 văn bản (24 mặc định = 2.758, 8 lịch sử = 553; 3.312 mục lập chỉ mục) | `LawStore()` và `tests/test_law_store.py` |
| Bộ dữ liệu đánh giá | `dataset_200.json` (200 ĐK: 70/50/80) và `hdld_raw_20/` (20 HĐ: 12/8/0; 159 ĐK: 19/70/70) | Kiểm đếm trực tiếp trên JSON/CSV |

## Còn lại

- **`estimated_tokens` trong báo cáo là số ước lượng** theo độ dài văn bản và số điều khoản/tranh luận, chưa dùng số token thật mà LLM trả về.
- **`eval/run_eval.py` hiện đánh giá theo từng điều khoản (`dataset_200.json`)**, chưa đọc trực tiếp 20 PDF scan trong `eval/hdld_raw_20/raw/`.
