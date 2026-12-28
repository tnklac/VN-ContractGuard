# Kho luật VN-ContractGuard

Kho lưu văn bản theo điều để rà soát hợp đồng lao động, dịch vụ và các thỏa thuận liên quan. Tổng cộng có 3.311 điều trong 32 văn bản. Các mục trong bảng dẫn đến dữ liệu cục bộ và bản công bố của cơ quan nhà nước.

## Cách tra

- Dùng mã điều cụ thể như `search_law_db(query="BLLĐ 2019 - Điều 22")` hoặc `search_law_db(query="Điều 513", law_name="BLDS 2015")`. Nếu mã chính xác không tồn tại, kết quả rỗng.
- Tìm theo nội dung như `search_law_db(query="phụ lục gia hạn hợp đồng")`. Để lọc, dùng tên ở cột đầu tiên hoặc số hiệu văn bản gốc.
- Tìm bản cũ bằng mã rõ ràng như `search_law_db(query="Điều 85", law_name="Luật BHXH 2014")`. Ngày ký trong văn bản không tự động chọn bản luật. Cần xét riêng thời điểm giao kết, thay đổi và phát sinh tranh chấp.

## Giới hạn và cách kiểm tra

Các tệp trong `texts/` chứa phần điều khoản trích từ Công báo và Cổng Thông tin điện tử Chính phủ. Mỗi tệp ghi phiên bản, URL và SHA-256 của tài liệu nguồn. Trường `page` tính từ 1 trong PDF tương ứng, `source_index` mặc định là 0. Riêng Bộ luật Lao động 2012 lấy từ tệp Word. Phần tiêu đề chương, chú thích, chữ ký và phụ lục biểu mẫu hoặc danh sách địa bàn không thuộc phạm vi lập chỉ mục. Bảng được chuyển sang chữ, một số công thức đã được trình bày lại. Khi cần đối chiếu con số, xem bản công bố.

Đây là tập văn bản theo phiên bản nêu trong bảng. Danh sách mặc định không chứng nhận mọi khoản còn hiệu lực tại mọi thời điểm. Một số văn bản là bản ban hành ban đầu. Cần kiểm tra các sửa đổi, quy định chuyển tiếp và quy định ngành riêng trước khi kết luận. Mục `omitted_repealed` lưu các số điều đã bỏ qua theo bản hợp nhất. Luật Thương mại bỏ các điều 31, 33, 102–116, 242–247. Luật Sở hữu trí tuệ có cả số điều kèm chữ cái.

Các JSON ở thư mục gốc cung cấp từ khóa và dữ liệu tương thích với phiên bản trước. Khi trùng mã, MCP ưu tiên nội dung trong `texts/`. Mục riêng Điều 4 khoản 24 Luật Doanh nghiệp phục vụ kiểm tra thử việc và không cộng vào tổng số điều. Chạy `uv run pytest tests/test_law_store.py` để kiểm tra truy xuất. Khởi động lại tiến trình MCP sau khi thay tệp.

## Tra cứu mặc định · 24 văn bản · 2758 điều

| Mã tra cứu | Chủ đề | Phiên bản | Số điều | Bản công bố |
|---|---|---|---:|---|
| [Luật ATVSLĐ 2015](texts/atvsld_2015.json) | Luật An toàn, vệ sinh lao động 2015 | 84/2015/QH13 | 93 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2015/6/15356/10353-1-2015871-872-842015qh13pdf) |
| [Luật BHXH 2024](texts/bhxh_2024.json) | Luật Bảo hiểm xã hội 2024 | 41/2024/QH15 | 141 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/6/42576/51466-1-2024987-98841-2024-qh15.pdf) |
| [Luật BHYT 2008](texts/bhyt_2008.json) | Luật Bảo hiểm y tế 2008 | 25/2008/QH12 · 40/VBHN-VPQH (2026) | 57 | [Nguồn 1](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/31/469125-1774925137_v1_1774926278_signed.pdf) |
| [BLDS 2015](texts/blds_2015.json) | Bộ luật Dân sự 2015 | 91/2015/QH13 | 689 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2015/11/18397/12965-1-912015qh1313017pdf) · [Nguồn 2](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2015/11/18397/12968-1-912015qh1313019pdf) |
| [BLLĐ 2019](texts/blld_2019.json) | Bộ luật Lao động 2019 | 45/2019/QH14 · 18/VBHN-VPQH (2026) | 220 | [Nguồn 1](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/5/468971-1772684381_v1_1772690833_signed.pdf) |
| [Luật BVDLCN 2025](texts/bvdlcn_2025.json) | Luật Bảo vệ dữ liệu cá nhân 2025 | 91/2025/QH15 | 39 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/6/45578/57730-1-2025971-97291-2025-qh15.pdf) |
| [Luật BVQLNTD 2023](texts/bvqlntd_2023.json) | Luật Bảo vệ quyền lợi người tiêu dùng 2023 | 19/2023/QH15 | 80 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2023/6/39843/45917-1-2023865-86619-2023-qh15.pdf) |
| [Luật Công đoàn 2024](texts/cong_doan_2024.json) | Luật Công đoàn 2024 | 50/2024/QH15 · 90/VBHN-VPQH (2025) | 37 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/8/45984/58552-1-20251247-124890-vbhn-vpqh.pdf) |
| [Luật GDĐT 2023](texts/gd_dt_2023.json) | Luật Giao dịch điện tử 2023 | 20/2023/QH15 | 53 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2023/6/39848/45939-1-2023867-86820-2023-qh15.pdf) |
| [LDN 2020](texts/ldn_2020.json) | Luật Doanh nghiệp 2020 | 59/2020/QH14 · 67/VBHN-VPQH (2025) | 218 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/8/45865/58269-1-20251105-110667-vbhn-vpqh.pdf) · [Nguồn 2](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/8/45865/58272-1-20251107-110867-vbhn-vpqh.pdf) |
| [LTM 2005](texts/ltm_2005.json) | Luật Thương mại 2005 | 36/2005/QH11 · 113/VBHN-VPQH (2025) | 301 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/8/46050/58677-1-20251293-1294113-vbhn-vpqh.pdf) |
| [NĐ 135/2020/NĐ-CP](texts/nd_135_2020.json) | Tuổi nghỉ hưu | 135/2020/NĐ-CP | 9 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2020/11/32525/33432-1-20201117-1118135-2020-nd-cp.pdf) |
| [NĐ 145/2020/NĐ-CP](texts/nd_145_2020.json) | Điều kiện và quan hệ lao động | 145/2020/NĐ-CP | 115 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2020/12/32732/33806-1-20201203-1204145-2020-nd-cp.pdf) · [Nguồn 2](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2020/12/32732/33809-1-20201205-1206145-2020-nd-cp.pdf) |
| [NĐ 158/2025/NĐ-CP](texts/nd_158_2025.json) | BHXH bắt buộc | 158/2025/NĐ-CP | 45 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/6/45240/57069-1-2025851-852158-2025-nd-cp.pdf) |
| [NĐ 188/2025/NĐ-CP](texts/nd_188_2025.json) | Bảo hiểm y tế | 188/2025/NĐ-CP | 72 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/7/45593/57770-1-2025977-978188-2025-nd-cp.pdf) · [Nguồn 2](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/7/45593/57784-1-2025979-980188-2025-nd-cp.pdf) |
| [NĐ 219/2025/NĐ-CP](texts/nd_219_2025.json) | Người lao động nước ngoài tại Việt Nam | 219/2025/NĐ-CP | 36 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/8/45798/58141-1-20251073-1074219-2025-nd-cp.pdf) |
| [NĐ 283/2026/NĐ-CP](texts/nd_283_2026.json) | Xử phạt trong lĩnh vực lao động và BHXH | 283/2026/NĐ-CP | 68 | [Nguồn 1](https://congbaocdn.chinhphu.vn/180507251028987904/2026/7/28/470103-1785229247_v1_1785229756_signed.pdf) |
| [NĐ 293/2025/NĐ-CP](texts/nd_293_2025.json) | Lương tối thiểu vùng | 293/2025/NĐ-CP | 5 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/11/46568/59713-1-20251591-1592293-2025-nd-cp.pdf) |
| [NĐ 337/2025/NĐ-CP](texts/nd_337_2025.json) | Hợp đồng lao động điện tử | 337/2025/NĐ-CP | 30 | [Nguồn 1](https://congbaocdn.chinhphu.vn/180507251028987904/2026/1/15/337signed-17684414983722122196465.pdf) |
| [NĐ 356/2025/NĐ-CP](texts/nd_356_2025.json) | Bảo vệ dữ liệu cá nhân | 356/2025/NĐ-CP | 42 | [Nguồn 1](https://congbaocdn.chinhphu.vn/180507251028987904/2026/1/17/356signed-1768638052103952849513.pdf) |
| [NĐ 374/2025/NĐ-CP](texts/nd_374_2025.json) | Bảo hiểm thất nghiệp | 374/2025/NĐ-CP | 46 | [Nguồn 1](https://congbaocdn.chinhphu.vn/180507251028987904/2026/1/27/374signed-1769487531624346303243.pdf) |
| [Luật SHTT 2005](texts/shtt_2005.json) | Luật Sở hữu trí tuệ 2005 | 50/2005/QH11 · 67/VBHN-VPQH (2026) | 225 | [Nguồn 1](https://congbaocdn.chinhphu.vn/180507251028987904/2026/4/10/469197-1775632354_v1_1775783230_signed.pdf) |
| [Luật TTTM 2010](texts/tttm_2010.json) | Luật Trọng tài thương mại 2010 | 54/2010/QH12 | 82 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2010/6/2994/1218-1-2010564-565-542010qh12pdf) |
| [Luật Việc làm 2025](texts/viec_lam_2025.json) | Luật Việc làm 2025 | 74/2025/QH15 | 55 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/6/45562/57700-1-2025967-96874-2025-qh15.pdf) |

## Tra cứu lịch sử · 8 văn bản · 553 điều

| Mã tra cứu | Chủ đề | Phiên bản | Số điều | Bản công bố |
|---|---|---|---:|---|
| [Luật BHXH 2014](texts/bhxh_2014.json) | Luật Bảo hiểm xã hội 2014 | 58/2014/QH13 | 125 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2014/11/15355/10505-1-201411631164-582014qh13pdf) |
| [BLLĐ 2012](texts/blld_2012.json) | Bộ luật Lao động 2012 | 10/2012/QH13 | 242 | [Nguồn 1](https://datafiles.chinhphu.vn/cpp/files/vbpq/2012/09/10_laodong.doc) |
| [NĐ 12/2022/NĐ-CP](texts/nd_12_2022.json) | Xử phạt trong lĩnh vực lao động và BHXH | 12/2022/NĐ-CP | 64 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2022/1/36716/39686-1-2022199-20012-2022-nd-cp.pdf) |
| [NĐ 13/2023/NĐ-CP](texts/nd_13_2023.json) | Bảo vệ dữ liệu cá nhân | 13/2023/NĐ-CP | 44 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2023/4/39228/44543-1-2023685-68613-2023-nd-cp.pdf) |
| [NĐ 38/2022/NĐ-CP](texts/nd_38_2022.json) | Lương tối thiểu vùng | 38/2022/NĐ-CP | 5 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2022/6/37348/40840-1-2022447-44838-2022-nd-cp.pdf) |
| [NĐ 74/2024/NĐ-CP](texts/nd_74_2024.json) | Lương tối thiểu vùng | 74/2024/NĐ-CP | 5 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/6/42170/50687-1-2024787-78874-2024-nd-cp.pdf) |
| [NĐ 90/2019/NĐ-CP](texts/nd_90_2019.json) | Lương tối thiểu vùng | 90/2019/NĐ-CP | 6 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2019/11/29995/28642-1-2019919-92090-2019-nd-cp.pdf) |
| [Luật Việc làm 2013](texts/viec_lam_2013.json) | Luật Việc làm 2013 | 38/2013/QH13 | 62 | [Nguồn 1](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2013/11/3071/6800-1-201310031004-382013qh13pdf) |
