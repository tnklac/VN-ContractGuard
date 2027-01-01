# Kết quả trên hợp đồng hoàn chỉnh

- Dữ liệu: 20 hợp đồng scan, 109 điều.
- Mô hình: `gpt-4.1-mini` và `gpt-5.4-mini`.
- Nhãn do AI đề xuất, nên điểm là **mức khớp với nhãn này**, không phải độ đúng về pháp lý.
- Mỗi điều lấy nhãn nặng nhất trong các khoản. Điều không đọc được tính là SAFE.

## 1. End-to-End Results

| Mode | Accuracy | Macro-F1 | ILLEGAL P | ILLEGAL R | ILLEGAL F1 | SAFE FPR | Citation P | Citation R | Hallucinated % | Missing | Tokens | Time |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `zero_shot` | 53.2% | 44.2% | 28.6% | 11.1% | 16.0% | 30.0% | 0.0% | 0.0% | 0.0% | 0 | 112,169 | 136.4s |
| `simple_rag` | 46.8% | 38.3% | 25.0% | 11.1% | 15.4% | 20.0% | 0.0% | 0.0% | 0.0% | 0 | 170,893 | 173.7s |
| `agentic_rag` | 48.6% | 44.8% | 45.5% | 27.8% | 34.5% | 25.0% | 28.6% | 26.1% | 0.0% | 0 | 173,960 | 123.0s |
| `full` | 47.7% | 45.2% | 46.2% | 33.3% | 38.7% | 27.5% | 33.3% | 34.8% | 0.0% | 0 | 771,944 | 414.3s |

## 2. Pipeline Component Diagnostics

| Mode | Contract Acc | Routing Acc | RAG Recall | Rewrite % | Self-Correct % | MCP Success | Debate Trigger % | Debate Flip % | PII Masked |
|---|---|---|---|---|---|---|---|---|---|
| `zero_shot` | 25.0% | 79.8% | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% | 36 |
| `simple_rag` | 30.0% | 79.8% | 8.7% | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% | 36 |
| `agentic_rag` | 45.0% | 79.8% | 39.1% | 10.8% | 92.9% | 100.0% | 0.0% | 0.0% | 36 |
| `full` | 60.0% | 79.8% | 39.1% | 10.8% | 92.9% | 100.0% | 54.6% | 29.6% | 36 |
