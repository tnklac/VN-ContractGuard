# Kết quả trên hợp đồng hoàn chỉnh

- Dữ liệu: 20 hợp đồng scan, 109 điều.
- Mô hình: `deepseek-flash` và `deepseek-flash`.

| Chế độ | Khớp nhãn | Macro-F1 | ILLEGAL P | ILLEGAL R | ILLEGAL F1 | Báo nhầm SAFE | Trích dẫn P | Trích dẫn R | Điều không đọc được | 
|---|---|---|---|---|---|---|---|---|---|
| `zero_shot` | 59.6% | 61.3% | 83.3% | 55.6% | 66.7% | 30.0% | 0.0% | 0.0% | 0 | 
| `full` | 63.3% | 63.6% | 90.0% | 50.0% | 64.3% | 22.5% | 16.7% | 13.0% | 0 | 
