# VN-ContractGuard: rà soát hợp đồng theo luật Việt Nam

Đồ án môn CS311 (Kỹ thuật lập trình trí tuệ nhân tạo). Tài liệu này nói về **bài toán và cách giải**. Chi tiết kỹ thuật nằm trong [SPECS.md](SPECS.md), cách cài đặt nằm trong [README.md](../README.md).

**Phạm vi:** hợp đồng lao động và hợp đồng dịch vụ (freelance), đối chiếu với kho luật gồm 32 văn bản pháp luật Việt Nam (trọng tâm là Bộ luật Lao động 2019, Bộ luật Dân sự 2015, Luật Thương mại 2005 và các luật, nghị định liên quan).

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
| Để agent tự nhớ luật và tự tính số liệu | AI có thể nhớ sai luật, so sai con số | **MCP:** giao thức chung để 5 agent lấy kết quả tra luật và kiểm tra số liệu |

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
| Nhãn | Trái luật (`ILLEGAL`), bất lợi (`UNFAVORABLE`) hoặc an toàn (`SAFE`). Điều khoản trái luật bắt buộc luôn là `ILLEGAL` kể cả với vai trò người sử dụng lao động; diễn đạt mập mờ hoặc thiếu phụ lục chưa đính kèm được xếp `UNFAVORABLE`, không tự suy đoán `ILLEGAL` |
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

    SPEC <-->|"giao thức MCP"| SERVER
    subgraph SERVER["1 MCP Server"]
        LAW["Tra luật<br/>(dùng trong Agentic RAG)"]
        RULE["Kiểm tra số liệu"]
    end
```

1. **Tiền xử lý:** ẩn CCCD, số điện thoại, email, số tài khoản trước khi gửi cho AI, rồi tách hợp đồng thành từng điều. Điều dài được tách tiếp theo mục con.
2. **Phân tích:** mỗi điều được phân về một agent chuyên viên. Agent nhận điều khoản, điều luật tra được và kết quả kiểm tra số liệu, rồi gắn nhãn.
3. **Tranh luận:** chỉ dành cho điều khoản có rủi ro hoặc agent chưa chắc chắn. Mỗi điều tranh luận riêng.
4. **Báo cáo:** tính điểm, ghi căn cứ, đề xuất sửa và nội dung còn thiếu. Người dùng có thể hỏi thêm dựa trên báo cáo.

### 4.2. Agentic RAG: tra luật và tự tra lại

- Điều khoản hành chính đơn giản thì không cần tra luật. Các điều còn lại đều được tra.
- Kết quả chưa sát thì viết lại câu hỏi bằng thuật ngữ pháp lý rồi tra lại một lần. Ví dụ "nghỉ ngang bị bắt đền tiền" thành "đơn phương chấm dứt hợp đồng, bồi thường chi phí đào tạo".
- Không tìm luật trên web. Căn cứ chỉ lấy từ kho luật đã chuẩn bị (bộ luật và nghị định); thiếu luật nào thì bổ sung vào kho.
- Mọi lần tra luật đều gọi công cụ qua MCP.

### 4.3. MCP: giao thức giữa 5 agent với phần tra luật và kiểm tra số liệu

Năm agent không tự nhớ luật và không tự tính số liệu. Khi xét một điều khoản, hệ thống gửi yêu cầu **qua giao thức MCP** tới **một MCP server duy nhất** chạy riêng, nơi giữ kho luật và bộ kiểm tra số liệu, rồi đưa kết quả về cho agent.

```text
                                            ┌─ Tra luật          (search_law_db)
5 agent ◄── giao thức MCP ──► 1 MCP server ─┤
                                            └─ Kiểm tra số liệu  (check_labor_rules)
```

| Qua MCP | Gửi đi | Nhận về |
|---|---|---|
| **Tra luật** | Nội dung điều khoản, hoặc câu hỏi đã viết lại | Các điều luật gần nhất, kèm toàn văn |
| **Kiểm tra số liệu** | Nội dung điều khoản, loại hợp đồng, chức danh | Các vi phạm tìm thấy, kèm điều luật |

**Ví dụ** với điều khoản "lương thử việc bằng 70% lương chính thức":
1. Agent "Thử việc và lương" được giao điều khoản này.
2. Qua MCP, phần tra luật trả về Điều 26 Bộ luật Lao động 2019.
3. Qua MCP, phần kiểm tra số liệu trả về: 70% thấp hơn mức tối thiểu 85%.
4. Agent dựa vào hai kết quả đó để gắn nhãn "trái luật" và viết câu đề xuất sửa.

**Vì sao dùng MCP:**
- **Dùng chung:** cả 5 agent dùng cùng một kho luật và một bộ kiểm tra, theo cùng một cách gọi.
- **Tách rời:** thêm luật hoặc sửa cách kiểm tra ở server mà không phải sửa agent.
- **An toàn:** mất kết nối thì hệ thống dừng và báo lỗi, không trả báo cáo thiếu căn cứ.

**Vòng lặp Agentic RAG nằm ở đâu?** Phần quyết định có tra lại hay không và phần viết lại câu hỏi nằm ở chương trình chính. Mỗi lần cần tìm trong kho luật, vòng lặp đó gọi qua MCP server này.

Ngoài hai phần chính trên, server còn có công cụ xuất báo cáo và danh sách nội dung bắt buộc của hợp đồng. Chi tiết trong [SPECS.md](SPECS.md).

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
- **Advocate** bảo vệ quyền lợi người dùng (với vai trò người sử dụng lao động thì cảnh báo rủi ro pháp lý, nguy cơ điều khoản vô hiệu hoặc bị xử phạt hành chính).
- **Counsel** tìm ngoại lệ hợp pháp để tránh báo oan.
- **Judge** đọc cả hai vòng tranh luận rồi kết luận.

**Hai ràng buộc với Judge:**
- Chỉ được dẫn điều luật từ danh mục đóng lấy trong kho luật (tối đa 40 kết quả phù hợp). Không có điều luật nào áp dụng trực tiếp thì "trái luật" bị hạ xuống "bất lợi".
- Muốn bác kết quả của công cụ kiểm tra số liệu thì phải chỉ ra đúng cụm từ bị đọc nhầm có trong điều khoản.

### 4.5. Phần nào dùng AI, phần nào là code

| Dùng AI | Chỉ dùng code |
|---|---|
| Gắn nhãn điều khoản | Đọc file, ẩn dữ liệu cá nhân, tách điều |
| Viết lại câu hỏi tra luật | Phân điều khoản theo từ khóa |
| Tranh luận và phân xử | Tra kho luật và đánh giá độ sát của kết quả |
| Trả lời câu hỏi thêm | Kiểm tra số liệu, tính điểm an toàn |

## 5. Hạn chế và hướng phát triển

- **Phân điều khoản bằng từ khóa có thể nhầm nhóm.** Để giảm ảnh hưởng, mọi agent đều được dặn xét cả nội dung ngoài chuyên môn, và công cụ kiểm tra số liệu chạy cho mọi điều khoản.
- **Chưa phát hiện mâu thuẫn giữa hai điều khoản**, vì mỗi điều được xét riêng. Có thể thêm một bước đối chiếu chéo trước khi làm báo cáo.
- **Phạm vi áp dụng luật** cần được đối chiếu theo thời điểm. [Kho luật](../data/laws/README.md) có 3.311 điều từ 32 văn bản, phân biệt 24 văn bản mặc định (2.758 điều) với 8 văn bản lịch sử (553 điều).
- **PDF scan** đọc được nhưng có thể sai chữ khi bản scan mờ. Chưa đọc được ảnh chụp rời và hợp đồng tiếng Anh.
- **Nhãn đánh giá do AI đề xuất**, nên điểm đo mức khớp với nhãn, chưa phải độ đúng về pháp lý.
- **Kết quả chỉ để tham khảo**, không thay thế tư vấn của luật sư.
