# VN-ContractGuard: rà soát hợp đồng theo luật Việt Nam

Đồ án môn CS311 (Kỹ thuật lập trình trí tuệ nhân tạo). Tài liệu này nói về **bài toán và cách giải**. Chi tiết kỹ thuật nằm trong [SPECS.md](SPECS.md), cách cài đặt nằm trong [README.md](../README.md).

**Phạm vi:** hợp đồng lao động và hợp đồng dịch vụ (freelance), đối chiếu với Bộ luật Lao động 2019, Bộ luật Dân sự 2015, Luật Thương mại 2005 và một số nghị định liên quan.

---

## 1. Bài toán

Người ký hợp đồng thường không rành luật, nên gặp ba khó khăn:

- **Khó nhận ra rủi ro:** dễ bỏ sót điều khoản bất lợi cho mình.
- **Có điều khoản trái luật nhưng nghe hợp lý:** ví dụ lương thử việc 70%, giữ bằng đại học gốc, đi muộn bị phạt tiền.
- **Cần căn cứ cụ thể:** câu trả lời "điều này có vẻ bất lợi" là chưa đủ. Người ký cần biết trái **điều luật nào** và nên **sửa thành gì**.

## 2. Vì sao cần Agentic AI

| Cách làm đơn giản | Vì sao chưa đủ | Hệ thống này làm |
|---|---|---|
| Tra luật một lần (RAG thường) | Hợp đồng dùng lời đời thường, luật dùng thuật ngữ, nên dễ tra không trúng | **Agentic RAG:** tự đánh giá kết quả, chưa sát thì viết lại câu hỏi và tra lại |
| Hỏi một AI duy nhất | Dễ báo oan hoặc bỏ sót | **Multi-Agent Debate:** hai agent phản biện, agent thứ ba phân xử |
| Để AI tự tính số liệu | AI có thể so sai con số | **MCP:** agent gọi công cụ kiểm tra số liệu viết bằng code, qua một giao thức chuẩn |

Ba kỹ thuật này lấy từ bài giảng `Buổi 7_Agentic.pdf`: Agentic RAG (trang 32–34), Multi-Agent (trang 40–44), MCP (trang 18–20 và 47–50).

## 3. Đầu vào và đầu ra

**Đầu vào**
- Hợp đồng: file `.pdf`, `.docx`, `.txt`, `.md` hoặc văn bản dán vào.
- Vai trò người dùng: người lao động, người làm tự do hoặc người sử dụng lao động.
- Loại hợp đồng: lao động, dịch vụ hoặc tự động nhận diện.

**Đầu ra** là một báo cáo gồm:
- **Tổng quan:** điểm an toàn 0–100, mức rủi ro, số điều khoản mỗi loại, nội dung bắt buộc còn thiếu.
- **Từng điều khoản:**

| Mục | Ví dụ |
|---|---|
| Nội dung | "Lương thử việc bằng 70% lương chính thức" |
| Nhãn | Trái luật (`ILLEGAL`). Hai nhãn còn lại: bất lợi (`UNFAVORABLE`), an toàn (`SAFE`) |
| Căn cứ | Điều 26 Bộ luật Lao động 2019 |
| Đề xuất sửa | Ít nhất 85% lương chính thức |
| Tranh luận | Ý kiến hai bên và lý do phân xử, nếu điều khoản được đưa ra tranh luận |

## 4. Hệ thống hoạt động thế nào

### 4.1. Kiến trúc hệ thống

```mermaid
flowchart TD
    IN["Hợp đồng + vai trò người dùng"] --> PRE["1. Tiền xử lý<br/>ẩn dữ liệu cá nhân, tách từng điều"]
    PRE --> ROUTE["Keyword Router<br/>phân điều khoản theo từ khóa"]
    ROUTE --> SPEC["2. Năm agent chuyên viên<br/>chạy song song, mỗi điều một lượt"]
    SPEC --> Q{"3. Có rủi ro hoặc<br/>tin cậy dưới 85%?"}
    Q -- "Không" --> REP["4. Báo cáo"]
    Q -- "Có" --> DEB["Tranh luận 2 vòng<br/>Advocate và Counsel"]
    DEB --> JUDGE["Judge phân xử"]
    JUDGE --> REP

    SPEC <-->|"tra luật (Agentic RAG),<br/>kiểm tra số liệu"| MCP
    JUDGE <-->|"danh mục điều luật"| MCP
    REP <-->|"nội dung bắt buộc"| MCP
    MCP["MCP Server, chạy ở tiến trình riêng"]
```

1. **Tiền xử lý:** ẩn CCCD, số điện thoại, email, số tài khoản trước khi gửi cho AI, rồi tách hợp đồng thành từng điều. Điều dài được tách tiếp theo mục con.
2. **Phân tích:** mỗi điều được phân về một agent chuyên viên. Agent nhận điều khoản, điều luật tra được và kết quả kiểm tra số liệu, rồi gắn nhãn.
3. **Tranh luận:** chỉ dành cho điều khoản có rủi ro hoặc agent chưa chắc chắn. Mỗi điều tranh luận riêng.
4. **Báo cáo:** tính điểm, ghi căn cứ, đề xuất sửa và nội dung còn thiếu. Người dùng có thể hỏi thêm dựa trên báo cáo.

### 4.2. Agentic RAG: tra luật và tự tra lại

- Điều khoản hành chính đơn giản thì không cần tra luật. Các điều còn lại đều được tra.
- Kết quả chưa sát thì sửa tối đa 2 lần:
  1. Viết lại câu hỏi bằng thuật ngữ pháp lý. Ví dụ "nghỉ ngang bị bắt đền tiền" thành "đơn phương chấm dứt hợp đồng, bồi thường chi phí đào tạo".
  2. Tra thêm văn bản cập nhật.
- Mọi lần tra luật đều gọi công cụ qua MCP.

### 4.3. MCP: cách agent dùng công cụ

Công cụ không nằm trong code của agent. Chúng nằm ở một **MCP server chạy riêng**, và agent chỉ dùng được bằng cách gửi yêu cầu qua giao thức MCP. Hệ thống không có đường gọi thẳng hàm.

| Công cụ | Việc làm |
|---|---|
| `search_law_db` | Tra kho luật |
| `web_search_legal_update` | Tra văn bản cập nhật |
| `check_labor_rules` | So số liệu và hành vi bị cấm với luật, bằng code |
| `export_review_report` | Xuất báo cáo |

- **Lợi ích:** thêm luật hoặc sửa công cụ ở server mà không phải sửa agent.
- **Ai quyết định gọi công cụ nào:** code điều phối, không phải AI. Nhờ vậy điều khoản nào cũng được kiểm tra số liệu.
- **Mất kết nối với server:** hệ thống dừng và báo lỗi, không trả báo cáo thiếu căn cứ.

### 4.4. Multi-Agent: chuyên viên và tranh luận

**Năm agent chuyên viên** có hướng dẫn chuyên môn riêng và dùng chung một mô hình AI:

| Agent | Phụ trách |
|---|---|
| Thử việc và lương | Thử việc, lương, bảo hiểm, đặt cọc, giữ giấy tờ gốc |
| Chấm dứt và phạt | Nghỉ việc, sa thải, kỷ luật, phạt tiền, bồi thường |
| Bảo mật và sở hữu trí tuệ | Bảo mật, không cạnh tranh, bản quyền |
| Giờ làm và nghỉ phép | Giờ làm, tăng ca, nghỉ lễ, thai sản |
| Hành chính chung | Đổi nội dung hợp đồng, gia hạn, miễn trách nhiệm, hiệu lực |

Code đếm từ khóa để phân điều khoản. Một agent có thể nhận nhiều điều hoặc không nhận điều nào.

**Ba agent tranh luận:**
- **Advocate** bảo vệ người dùng.
- **Counsel** tìm ngoại lệ hợp pháp để tránh báo oan.
- **Judge** đọc cả hai vòng tranh luận rồi kết luận.

**Hai ràng buộc với Judge:**
- Chỉ được dẫn điều luật có trong kho. Không có điều luật nào áp dụng thì "trái luật" bị hạ xuống "bất lợi".
- Muốn bác kết quả của công cụ kiểm tra số liệu thì phải chỉ ra cụm từ bị đọc nhầm.

### 4.5. Phần nào dùng AI, phần nào là code

| Dùng AI | Chỉ dùng code |
|---|---|
| Gắn nhãn điều khoản | Đọc file, ẩn dữ liệu cá nhân, tách điều |
| Viết lại câu hỏi tra luật | Phân điều khoản theo từ khóa |
| Tranh luận và phân xử | Tra kho luật và đánh giá độ sát của kết quả |
| Trả lời câu hỏi thêm | Kiểm tra số liệu, tính điểm an toàn |

## 5. Đánh giá

**Bộ dữ liệu:** 200 điều khoản trong `eval/dataset_200.json`.

| Nhãn | Số mẫu | Trong đó |
|---|---|---|
| Trái luật | 70 | 28 mẫu viết bằng lời đời thường, để thử khả năng viết lại câu hỏi |
| Bất lợi | 50 | |
| An toàn | 80 | 30 mẫu dễ bị báo oan, ví dụ thử việc 180 ngày cho giám đốc |

**So sánh 4 cấu hình** để thấy đóng góp của từng kỹ thuật:

| Cấu hình | Tra luật | Tự tra lại | Kiểm tra số liệu | Tranh luận |
|---|:-:|:-:|:-:|:-:|
| `zero_shot` | | | | |
| `simple_rag` | ✓ | | | |
| `agentic_rag` | ✓ | ✓ | | |
| `full` | ✓ | ✓ | ✓ | ✓ |

**Chỉ số chính:** F1 của nhãn "trái luật", Macro-F1 của 3 nhãn, tỷ lệ báo oan và độ chính xác của trích dẫn.

> Kết quả đang lưu trong `eval/results/` là của phiên bản cũ. Cần chạy lại trước khi dùng làm số liệu cho bản hiện tại.

## 6. Hạn chế và hướng phát triển

- **Phân điều khoản bằng từ khóa có thể nhầm nhóm.** Để giảm ảnh hưởng, mọi agent đều được dặn xét cả nội dung ngoài chuyên môn, và công cụ kiểm tra số liệu chạy cho mọi điều khoản.
- **Chưa phát hiện mâu thuẫn giữa hai điều khoản**, vì mỗi điều được xét riêng. Có thể thêm một bước đối chiếu chéo trước khi làm báo cáo.
- **Kho luật còn nhỏ** (63 mục). Có thể bổ sung luật vào MCP server.
- **Chưa đọc được** PDF scan, ảnh chụp và hợp đồng tiếng Anh.
- **Kết quả chỉ để tham khảo**, không thay thế tư vấn của luật sư.
