# Kết quả đánh giá các thành phần Non-LLM (0 LLM)

- **Dữ liệu:** 20 hợp đồng lao động PDF scan thực tế (`eval/hdld_raw_20`, 47 trang, 109 điều có nhãn, 130 đoạn tách).
- **Kho luật:** 3.311 điều từ 32 văn bản pháp luật Việt Nam (3.312 mục lập chỉ mục trong `LawStore`).
- **Hiệu năng:** Nạp & lập chỉ mục `LawStore` trong **`0.38s`**; OCR 20 PDF trong **`44.07s`** (~`2.20s/PDF`).

## 1. Kết quả tổng hợp các thành phần Non-LLM

| Thành phần | Metric | Trước Error Analysis | Sau Error Analysis | Ghi chú |
|---|---|---:|---:|---|
| **OCR & Tách điều** | `articles_not_found` | `0 / 109` | **`0 / 109`** | Đọc và tách đủ 100% Điều (130 đoạn tách) |
| **Nhận diện loại HĐ** | `contract_type_accuracy` | `20 / 20 (100.0%)` | **`20 / 20 (100.0%)`** | Nhận diện đúng 100% `labor_contract` |
| **PII Masker** | `pii_masked_total` | `36` | **`36`** | Che CCCD, SĐT, Email, STK trước khi gửi LLM |
| **Keyword Router** | `routing_accuracy` | `72.5%` | **`79.8%`** | `+7.3%` sau khi bổ sung từ khóa HĐ phổ thông & sửa ranh giới số-chữ |
| **Keyword Router** | `routing_exact_match` | `49.5%` | **`55.0%`** | `+5.5%` |
| **TF-IDF Pass 1** | Top-1 bị hijack bởi `Điều 1/2/3` | `72` | **`0`** | Xóa sạch 100% nhờ `_strip_clause_heading()` |
| **TF-IDF Pass 1** | `retrieval_recall@4` (toàn kho) | `0.0%` | **`8.7%`** | Đo riêng lần tra đầu (chưa qua LLM rewrite) |
| **RAG Grader (Pass 1)** | `rewrite_trigger_rate` (`AGENTIC_RAG`) | `0 / 123 (0.0%)` | **`15 / 123 (12.2%)`** | Cơ chế Corrective Rewrite đã thực sự kích hoạt |
| **MCP `check_labor_rules`** | `Precision / Recall / F1` (`ILLEGAL`) | `0% / 0% / 0%` | **`0% / 0% / 0%`** | 18 điều `ILLEGAL` trong bộ y tế thuộc nhóm lỗi ca giờ/báo trước 60 ngày/khoán tăng ca/HĐ >36 tháng chưa có regex cứng |

## 2. Kiểm thử tự động
- `uv run ruff check src/ tests/ eval/`: **All checks passed!**
- `uv run pytest -v`: **132/132 passed**.
