# Biên bản kiểm tra

Kiểm tra ngày 28/12/2026 trên `main @ de56bd1`. Biên bản của các phiên bản trước nằm trong lịch sử Git.

| Hạng mục | Kết quả | Cách kiểm tra |
|---|---|---|
| Test tự động | 87/87 đạt | `uv run pytest` |
| Kiểm tra code | Không lỗi | `uv run ruff check src tests eval` |
| Giao diện | Build thành công | `npm run build` trong `frontend/` |
| MCP | 16/16 lượt gọi thành công khi rà hợp đồng demo | Mọi lượt gọi đều qua server thật (`stdio`) |
| Hợp đồng demo | Bắt đủ 4 lỗi đã gài, 12/100 điểm | Chạy qua web với `gemini-3.1-flash-lite` |
| Kho luật | Đủ mọi điều luật mà bộ 200 câu cần dẫn | Có test kiểm tra |

## Còn lại

- **Chưa có số đánh giá cho phiên bản này.** Các file trong `eval/results/` là của phiên bản cũ. Nên chạy thử 20 câu trước, sau đó mới chạy đủ 200 câu.
- **`estimated_tokens` trong báo cáo là số ước lượng** theo độ dài văn bản, chưa dùng số token thật mà LLM trả về.
