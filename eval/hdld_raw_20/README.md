# Đánh giá rủi ro trên 20 PDF gốc

Đầu vào chỉ gồm các tệp trong raw/. Không chuyển nhãn, tên nguồn, lý do hoặc số trang cho mô hình. Các bản scan có dữ liệu cá nhân. Dùng OCR cục bộ nếu cần. Trang bằng chứng đánh số từ 1 trong từng PDF.

Mỗi tệp có một nhãn chính theo góc nhìn người lao động. Nhãn do AI đề xuất, chưa được chuyên gia xác nhận. Trường ground_truth_label lặp lại label để thuận tiện khi đối chiếu với eval/metrics.py. Các nhãn phản ánh rủi ro nổi bật trên văn bản, không xác định hiệu lực toàn bộ hợp đồng.

- ILLEGAL / HIGH khi điều khoản thể hiện xung đột với quy định bắt buộc theo cách đọc thông thường.
- UNFAVORABLE / MEDIUM khi có bất lợi, xung đột nội bộ hoặc điều khoản thiếu rõ ràng có thể ảnh hưởng quyền lợi.
- SAFE / LOW khi chưa thấy rủi ro đáng kể trong phạm vi nêu ở notes.

Ưu tiên ILLEGAL, sau đó UNFAVORABLE rồi SAFE. Đối chiếu theo thời điểm giao kết hoặc sửa đổi. Với needs_review=True, cần bổ sung dữ kiện hoặc rà soát cách hiểu trước khi dùng để chấm. Các ca còn lại cũng là nhãn sơ bộ. Không dùng tập con thiếu lớp để báo cáo macro F1 đại diện cho cả ba lớp. Nhiều hợp đồng cùng mẫu, nên chia nhóm theo hồ sơ nguồn nếu tách tập.

labels.csv dùng để đối chiếu dự đoán theo file. manifest.json chứa căn cứ, số trang và lý do. clause_labels.csv chứa nhãn từng khoản, dùng cho run_eval.py.

Nguồn đối chiếu gồm [BLLĐ 2012](https://vanban.chinhphu.vn/?docid=163542&pageid=27160) và [BLLĐ 2019](https://vanban.chinhphu.vn/?docid=198540&lang=vi&pageid=27160).

## Tạo PDF đầu vào trên máy

Từ thư mục gốc của dự án, cài phụ thuộc rồi chạy lệnh sau.

```bash
uv run python eval/hdld_raw_20/restore_pdfs.py
```

Script tải bốn hồ sơ công khai từ các Sở Y tế, kiểm tra SHA-256 trước khi tách 47 trang thành 20 PDF trong `raw/` và bỏ qua tệp đã tồn tại. Nếu nguồn thay đổi, kiểm tra lại số trang trước khi cập nhật mã băm. Giữ các bản scan có thông tin cá nhân trên máy, tránh đưa chúng vào Git.

## Chấm điểm

```bash
uv run python eval/run_eval.py --contracts HD05 HD14
uv run python eval/run_eval.py
```

Lệnh đầu chạy thử hai hợp đồng, lệnh sau chạy cả 20. Script đọc PDF scan, rà soát trọn hợp đồng rồi so từng điều với `clause_labels.csv`. Kết quả nằm trong `eval/results/`. Mỗi hợp đồng dùng khoảng 55.000 token.

- Một điều có nhiều khoản thì lấy nhãn nặng nhất ở cả hai phía, vì hệ thống và nhãn chia khoản khác nhau. Tổng cộng có 109 điều. Phụ lục của HD08 không có số điều nên không tính.
- Điều hệ thống không đọc được tính là SAFE.
- Mặc định chỉ chạy chế độ `full`. Thêm `--modes zero_shot simple_rag agentic_rag full` để so sánh các kỹ thuật.
- Nhãn do AI đề xuất, nên điểm là mức khớp với nhãn, không phải độ đúng về pháp lý.
