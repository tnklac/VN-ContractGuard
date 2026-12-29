# Kết quả trên hợp đồng hoàn chỉnh

- Dữ liệu: 20 hợp đồng scan, 109 điều.
- Mô hình: `deepseek-flash` và `deepseek-flash`.
- Nhãn do AI đề xuất, nên điểm là **mức khớp với nhãn này**, không phải độ đúng về pháp lý.
- Mỗi điều lấy nhãn nặng nhất trong các khoản. Điều không đọc được tính là SAFE.

| Chế độ | Khớp nhãn | Macro-F1 | ILLEGAL P | ILLEGAL R | ILLEGAL F1 | Báo nhầm SAFE | Trích dẫn P | Trích dẫn R | Điều không đọc được | Token |
|---|---|---|---|---|---|---|---|---|---|---|
| `zero_shot` | 59.6% | 61.3% | 83.3% | 55.6% | 66.7% | 30.0% | 0.0% | 0.0% | 0 | 337,187 |
| `full` | 63.3% | 63.6% | 90.0% | 50.0% | 64.3% | 22.5% | 16.7% | 13.0% | 0 | 2,215,646 |
