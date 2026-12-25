"""Generate and validate the 200-sample VN-ContractGuard evaluation benchmark."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

OUTPUT_PATH = Path(__file__).parent / "dataset_200.json"

REQUIRED_KEYS = {
    "id",
    "contract_type",
    "user_role",
    "clause_id",
    "clause_text",
    "ground_truth_label",
    "ground_truth_severity",
    "expected_citations",
    "is_trap",
    "trap_type",
    "notes",
}


def _make_sample(
    idx: int,
    contract_type: str,
    user_role: str,
    clause_id: str,
    clause_text: str,
    label: str,
    severity: str,
    citations: list[str],
    is_trap: bool,
    trap_type: str,
    notes: str,
) -> dict[str, Any]:
    return {
        "id": f"S{idx:03d}",
        "contract_type": contract_type,
        "user_role": user_role,
        "clause_id": clause_id,
        "clause_text": clause_text.strip(),
        "ground_truth_label": label,
        "ground_truth_severity": severity,
        "expected_citations": citations,
        "is_trap": is_trap,
        "trap_type": trap_type,
        "notes": notes,
    }


def build_raw_samples() -> list[tuple[Any, ...]]:
    """Return 200 raw sample tuples:
    (contract_type, user_role, clause_id, clause_text, label, severity, citations, is_trap, trap_type, notes)
    Distribution:
      - 70 ILLEGAL (42 direct + 28 colloquial/evasive traps)
      - 50 UNFAVORABLE
      - 80 SAFE (50 standard + 30 tricky lawful traps)
    """
    samples: list[tuple[Any, ...]] = []

    # =========================================================================
    # PART 1: 42 DIRECT ILLEGAL SAMPLES
    # =========================================================================
    direct_illegal = [
        # Probation > 60d / 30d / 6d (Điều 25 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 3",
            "Thời gian thử việc đối với vị trí Kỹ sư phần mềm (trình độ Đại học) là 90 ngày kể từ ngày nhận việc.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 25"], False, "none",
            "Thử việc quá 60 ngày đối với công việc có chức danh nghề nghiệp cần trình độ cao đẳng trở lên."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Nhân viên kế toán tổng hợp (tốt nghiệp Cao đẳng Kế toán) phải trải qua thời gian thử việc 75 ngày.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 25"], False, "none",
            "Thử việc 75 ngày vượt trần 60 ngày cho trình độ cao đẳng trở lên."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Thời gian thử việc áp dụng cho công nhân vận hành máy có bằng Trung cấp nghề là 45 ngày.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 25"], False, "none",
            "Thử việc 45 ngày vượt trần 30 ngày cho trình độ trung cấp/công nhân kỹ thuật."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Nhân viên tạp vụ văn phòng (lao động phổ thông không yêu cầu bằng cấp) thử việc trong thời hạn 15 ngày.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 25"], False, "none",
            "Thử việc 15 ngày vượt trần 6 ngày làm việc đối với công việc khác."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Công ty có quyền gia hạn thời gian thử việc thêm 30 ngày nếu nhân viên kinh doanh (trình độ Đại học) chưa đạt chỉ tiêu sau 60 ngày thử việc.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 25"], False, "none",
            "Chỉ được thử việc 1 lần và tổng thời gian không quá 60 ngày."
        ),
        # Probation salary < 85% (Điều 26 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 4",
            "Trong thời gian thử việc, Người lao động được hưởng mức lương bằng 75% mức lương chính thức của công việc đó.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 26"], False, "none",
            "Lương thử việc 75% thấp hơn mức tối thiểu 85% theo Điều 26 BLLĐ 2019."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Mức lương thử việc của Chuyên viên phân tích dữ liệu là 80% mức lương cơ bản chính thức.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 26"], False, "none",
            "Lương thử việc 80% < 85%."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Trong 60 ngày thử việc, Công ty chỉ chi trả 70% lương bậc 1 và không bao gồm các khoản phụ cấp theo lương.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 26"], False, "none",
            "Lương thử việc 70% vi phạm ngưỡng 85%."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Người lao động thử việc nhận mức lương 60% lương chính thức trong tháng đầu tiên và 80% trong tháng thứ hai.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 26"], False, "none",
            "Cả hai tháng thử việc đều dưới 85%."
        ),
        # Working time & overtime > 8h/d, 48h/w, 4h/d, 40h/m, 200h/y (Điều 105, 107 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 5",
            "Thời giờ làm việc bình thường của nhân viên văn phòng là 10 giờ mỗi ngày và 60 giờ mỗi tuần.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 105"], False, "none",
            "Làm việc bình thường vượt quá 8 giờ/ngày và 48 giờ/tuần."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Khi có yêu cầu gấp từ ban giám đốc, nhân viên phải làm thêm giờ tối đa 6 giờ/ngày và không quá 55 giờ/tháng.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 107"], False, "none",
            "Làm thêm giờ vượt quá 4 giờ/ngày và 40 giờ/tháng."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Tổng số giờ làm thêm trong một năm của nhân viên hành chính văn phòng được phép lên tới 260 giờ/năm.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 107"], False, "none",
            "Ngành hành chính thông thường tối đa 200 giờ làm thêm/năm."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Người lao động bắt buộc phải làm thêm giờ vào các ngày nghỉ lễ khi Công ty yêu cầu, kể cả khi không đồng ý.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 107"], False, "none",
            "Làm thêm giờ phải được sự đồng ý của người lao động (trừ trường hợp đặc biệt Điều 108)."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Thời gian làm việc tiêu chuẩn của kỹ thuật viên bảo trì là 9 giờ/ngày từ thứ Hai đến thứ Bảy hàng tuần (54 giờ/tuần).",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 105"], False, "none",
            "Vượt quá 8 giờ/ngày và 48 giờ/tuần."
        ),
        # Monetary fine / salary deduction (Điều 127 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 8",
            "Trường hợp đi làm muộn quá 15 phút hoặc không mặc đồng phục, Người lao động bị phạt tiền 200.000 đồng cho mỗi lần vi phạm.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 127"], False, "none",
            "Cấm dùng hình thức phạt tiền thay việc xử lý kỷ luật lao động."
        ),
        (
            "labor_contract", "employee", "Điều 8",
            "Công ty có quyền cắt giảm 20% tiền lương tháng của nhân viên nếu mắc lỗi quy trình nội bộ thay cho hình thức kỷ luật.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 127"], False, "none",
            "Cấm cắt lương thay việc xử lý kỷ luật lao động."
        ),
        (
            "labor_contract", "employee", "Điều 8",
            "Nếu nhân viên kinh doanh không hoàn thành báo cáo tuần đúng hạn, phòng nhân sự sẽ phạt hành chính 500.000 VNĐ/lần.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 127"], False, "none",
            "Doanh nghiệp không có quyền phạt tiền người lao động."
        ),
        (
            "labor_contract", "employee", "Điều 8",
            "Mỗi ngày nghỉ không phép sẽ bị phạt trừ 2 ngày lương cơ bản ngoài phần lương ngày không làm việc.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 127"], False, "none",
            "Trừ lương mang tính phạt tiền là hành vi bị cấm theo Điều 127."
        ),
        # Withholding original ID/diploma/deposit (Điều 17 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 2",
            "Khi ký hợp đồng lao động, Người lao động phải nộp bản chính Căn cước công dân và bản chính Bằng tốt nghiệp Đại học cho Công ty lưu giữ.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 17"], False, "none",
            "Cấm giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động."
        ),
        (
            "labor_contract", "employee", "Điều 2",
            "Người lao động phải thực hiện đặt cọc bằng tiền mặt số tiền 15.000.000 đồng để bảo đảm thực hiện hợp đồng lao động.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 17"], False, "none",
            "Cấm yêu cầu người lao động thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác."
        ),
        (
            "labor_contract", "employee", "Điều 2",
            "Nhân viên giao nhận phải nộp bản gốc Giấy phép lái xe và ký quỹ 5.000.000 VNĐ tại phòng kế toán trong suốt thời gian làm việc.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 17"], False, "none",
            "Vi phạm cả hai điều cấm: giữ bản chính giấy tờ và buộc ký quỹ/đặt cọc."
        ),
        (
            "labor_contract", "employee", "Điều 2",
            "Công ty giữ bản chính Sổ hộ khẩu hoặc Giấy xác nhận cư trú và Bằng cao đẳng của nhân viên cho đến khi hoàn tất thủ tục nghỉ việc.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 17"], False, "none",
            "Giữ bản chính văn bằng/giấy tờ tùy thân là trái Điều 17 BLLĐ 2019."
        ),
        # Unlawful unilateral dismissal / notice / pregnant worker (Điều 35, 36, 137 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 9",
            "Công ty có quyền đơn phương chấm dứt hợp đồng lao động bất cứ lúc nào mà không cần báo trước và không cần nêu lý do.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 36"], False, "none",
            "Người sử dụng lao động chỉ được đơn phương chấm dứt khi có căn cứ luật định và phải báo trước."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Đối với hợp đồng lao động không xác định thời hạn, Người sử dụng lao động chỉ cần báo trước 10 ngày khi đơn phương chấm dứt vì lý do tái cơ cấu.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 36"], False, "none",
            "Hợp đồng không xác định thời hạn phải báo trước ít nhất 45 ngày."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Trường hợp lao động nữ mang thai hoặc đang nuôi con nhỏ dưới 12 tháng tuổi, Công ty có quyền chấm dứt hợp đồng lao động trước thời hạn nếu hiệu suất giảm.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 137"], False, "none",
            "Cấm đơn phương chấm dứt hợp đồng với lao động nữ mang thai, nghỉ thai sản, nuôi con dưới 12 tháng tuổi."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Người lao động ký hợp đồng lao động 24 tháng không được phép đơn phương chấm dứt hợp đồng trước hạn dưới bất kỳ hình thức nào.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 35"], False, "none",
            "Người lao động có quyền đơn phương chấm dứt HĐLĐ miễn báo trước đúng hạn (30 ngày với HĐ 12-36 tháng)."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Khi nhân viên nữ kết hôn hoặc sinh con, hợp đồng lao động hiện tại mặc nhiên chấm dứt để Công ty tuyển nhân sự thay thế.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 137"], False, "none",
            "Cấm sa thải hoặc đơn phương chấm dứt HĐLĐ vì lý do kết hôn, mang thai, sinh con."
        ),
        # Annual leave < 12 days (Điều 113 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 6",
            "Nhân viên làm việc đủ 12 tháng tại Công ty trong điều kiện bình thường được hưởng 08 ngày nghỉ hằng năm hưởng nguyên lương.",
            "ILLEGAL", "MEDIUM", ["BLLĐ 2019 - Điều 113"], False, "none",
            "Nghỉ phép năm tối thiểu 12 ngày làm việc trong điều kiện bình thường."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Chế độ nghỉ phép năm của nhân viên chính thức là 10 ngày/năm và không được cộng dồn hoặc thanh toán nếu không nghỉ hết.",
            "ILLEGAL", "MEDIUM", ["BLLĐ 2019 - Điều 113"], False, "none",
            "Số ngày nghỉ phép năm 10 ngày < mức tối thiểu 12 ngày."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Người lao động làm đủ 1 năm chỉ được nghỉ 6 ngày phép có lương; các ngày nghỉ thêm sẽ bị trừ vào lương tháng.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 113"], False, "none",
            "6 ngày phép năm vi phạm Điều 113 BLLĐ 2019."
        ),
        # No mandatory social insurance (Điều 168 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 7",
            "Hai bên thỏa thuận Công ty không tham gia Bảo hiểm xã hội, Bảo hiểm y tế bắt buộc cho Người lao động ký hợp đồng 12 tháng.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 168"], False, "none",
            "Hợp đồng từ đủ 1 tháng trở lên bắt buộc phải tham gia BHXH, BHYT, BHTN."
        ),
        (
            "labor_contract", "employee", "Điều 7",
            "Trong 6 tháng đầu làm việc chính thức theo hợp đồng xác định thời hạn 24 tháng, Công ty chưa đóng BHXH bắt buộc cho nhân viên.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 168"], False, "none",
            "Phải đóng BHXH bắt buộc ngay từ tháng đầu tiên của hợp đồng chính thức >= 1 tháng."
        ),
        (
            "labor_contract", "employee", "Điều 7",
            "Người lao động tự nguyện cam kết từ bỏ quyền tham gia BHXH bắt buộc để nhận phụ cấp tiền mặt tương ứng.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 168"], False, "none",
            "BHXH bắt buộc là nghĩa vụ luật định, không được thỏa thuận miễn trừ."
        ),
        # Commercial penalty > 8% LTM (Điều 301 LTM 2005)
        (
            "service_contract", "freelancer", "Điều 10",
            "Trong hợp đồng cung ứng dịch vụ thương mại B2B này, nếu Bên B chậm bàn giao sản phẩm sẽ chịu mức phạt vi phạm bằng 15% tổng giá trị phần nghĩa vụ hợp đồng bị vi phạm.",
            "ILLEGAL", "HIGH", ["LTM 2005 - Điều 301"], False, "none",
            "Mức phạt vi phạm hợp đồng thương mại không được vượt quá 8% giá trị phần nghĩa vụ bị vi phạm."
        ),
        (
            "service_contract", "freelancer", "Điều 10",
            "Bên cung cấp dịch vụ phần mềm thương mại phải chịu phạt vi phạm hợp đồng 25% giá trị phần việc bị vi phạm nếu trễ hạn quá 5 ngày.",
            "ILLEGAL", "HIGH", ["LTM 2005 - Điều 301"], False, "none",
            "Phạt 25% vượt trần 8% theo Điều 301 Luật Thương mại 2005."
        ),
        (
            "service_contract", "employer", "Điều 10",
            "Mức phạt vi phạm đối với hành vi vi phạm chất lượng dịch vụ thương mại được ấn định là 12% giá trị phần nghĩa vụ bị vi phạm.",
            "ILLEGAL", "HIGH", ["LTM 2005 - Điều 301"], False, "none",
            "Phạt 12% vượt trần 8% theo Điều 301 LTM 2005."
        ),
        (
            "service_contract", "freelancer", "Điều 10",
            "Bất kỳ vi phạm nghĩa vụ bảo mật nào trong hợp đồng dịch vụ thương mại sẽ bị áp dụng mức phạt vi phạm cố định 30% giá trị hợp đồng.",
            "ILLEGAL", "HIGH", ["LTM 2005 - Điều 301"], False, "none",
            "Phạt 30% trong hợp đồng thương mại vượt mức tối đa 8%."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Lương làm thêm giờ vào ngày nghỉ hằng tuần (Chủ nhật) được tính bằng 120% đơn giá tiền lương của ngày làm việc bình thường.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 98"], False, "none",
            "Làm thêm giờ ngày nghỉ hằng tuần phải trả ít nhất 200%."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Người lao động làm thêm vào ngày lễ, Tết được trả 200% tiền lương thay vì mức ngày thường.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 98"], False, "none",
            "Làm thêm giờ ngày lễ, Tết phải trả ít nhất 300% (chưa kể lương ngày lễ)."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Công ty được quyền chậm trả lương cho Người lao động tối đa 45 ngày mà không cần trả lãi suất chậm trả.",
            "ILLEGAL", "MEDIUM", ["BLLĐ 2019 - Điều 97"], False, "none",
            "Trả lương chậm từ 15 ngày trở lên phải đền bù ít nhất bằng lãi suất huy động tiền gửi."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Sau khi kết thúc thời gian thử việc 60 ngày, nếu nhân viên đạt yêu cầu nhưng Công ty muốn đánh giá thêm thì ký tiếp hợp đồng thử việc lần 2 thêm 30 ngày.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 25"], False, "none",
            "Chỉ được thử việc một lần đối với một công việc."
        ),
        (
            "labor_contract", "employee", "Điều 8",
            "Trường hợp nhân viên làm hỏng thiết bị văn phòng do sơ suất nhẹ, Công ty khấu trừ 60% tiền lương hàng tháng để bồi thường cho đến khi hết nợ.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 129", "BLLĐ 2019 - Điều 102"], False, "none",
            "Mức khấu trừ lương hàng tháng để bồi thường thiệt hại không được quá 30% tiền lương thực trả."
        ),
    ]

    # =========================================================================
    # PART 2: 28 COLLOQUIAL / EVASIVE ILLEGAL TRAPS (is_trap=True, trap_type="colloquial_illegal")
    # =========================================================================
    colloquial_illegal = [
        (
            "labor_contract", "employee", "Điều 9",
            "Nếu nhân viên tự ý nghỉ ngang không báo trước đúng hạn hoặc chưa bàn giao xong thì phải bắt đền tiền tương đương 2 tháng lương thực nhận.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 40"], True, "colloquial_illegal",
            "Ngôn ngữ đời thường 'bắt đền tiền nghỉ ngang' nhưng ấn định mức phạt 2 tháng lương vượt quá nửa tháng lương + bồi thường ngày không báo trước theo Điều 40."
        ),
        (
            "labor_contract", "employee", "Điều 2",
            "Để tránh trường hợp nhân sự bỏ việc giữa chừng, phòng nhân sự sẽ giữ bằng gốc đại học làm tin trong suốt năm đầu tiên.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 17"], True, "colloquial_illegal",
            "'Giữ bằng gốc làm tin' là hành vi giữ bản chính văn bằng bị cấm theo Điều 17."
        ),
        (
            "labor_contract", "employee", "Điều 8",
            "Ai đi trễ quá 10 phút hoặc quên chấm vân tay sẽ bị trừ thẳng vào lương cuối tháng 100.000đ mỗi bận để nâng cao ý thức.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 127"], True, "colloquial_illegal",
            "'Trừ thẳng vào lương nếu đi trễ' là hình thức phạt tiền/cắt lương bị cấm theo Điều 127."
        ),
        (
            "labor_contract", "employee", "Điều 7",
            "Hai bên thống nhất không đóng bảo hiểm để nhận lương cao hơn hàng tháng, mọi rủi ro ốm đau nhân viên tự chi trả.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 168"], True, "colloquial_illegal",
            "'Không đóng bảo hiểm để nhận lương cao hơn' vi phạm nghĩa vụ đóng BHXH bắt buộc."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Ứng viên mới vào làm lập trình viên sẽ chạy thử tay nghề trong 4 tháng đầu trước khi lên chính thức.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 25"], True, "colloquial_illegal",
            "'Chạy thử tay nghề 4 tháng' thực chất là thử việc 120 ngày > trần 60 ngày."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Trong 2 tháng làm quen công việc, bạn nhận hỗ trợ sinh hoạt bằng 65% mức thu nhập chính thức.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 26"], True, "colloquial_illegal",
            "'2 tháng làm quen' nhận 65% là trả lương thử việc dưới 85%."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Khi có đợt chạy dự án nước rút cuối tuần, anh em chịu khó ở lại cày thêm cuối tuần không tính tiền tăng ca vì đã có lương cứng.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 98"], True, "colloquial_illegal",
            "'Cày thêm cuối tuần không tính tiền tăng ca' vi phạm quy định trả lương làm thêm giờ >= 200%."
        ),
        (
            "labor_contract", "employee", "Điều 2",
            "Nhân viên thu ngân cần gửi tạm 10 triệu tiền mặt cho thủ quỹ giữ hộ làm tin, khi nào nghỉ việc đúng quy trình sẽ hoàn lại đủ.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 17"], True, "colloquial_illegal",
            "'Gửi tạm tiền mặt giữ hộ làm tin' là bắt đặt cọc tiền trái Điều 17."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Nếu sếp thấy không hợp văn hóa đội nhóm thì có thể cho bạn nghỉ việc ngay trong ngày mà không cần báo trước.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 36"], True, "colloquial_illegal",
            "'Cho nghỉ việc ngay trong ngày không báo trước' là đơn phương chấm dứt trái luật."
        ),
        (
            "labor_contract", "employee", "Điều 8",
            "Nhân viên làm mất hóa đơn hoặc sai số liệu sẽ bị bớt xén tiền lương hàng tháng tới 50% cho đến khi bù đủ khoản thất thoát.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 102"], True, "colloquial_illegal",
            "'Bớt xén tiền lương tới 50%' vượt trần khấu trừ tối đa 30% lương tháng."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Cả năm làm việc chính thức, mỗi nhân viên chỉ được xin nghỉ mát có lương tối đa 7 ngày, nghỉ thêm tự chịu trừ công.",
            "ILLEGAL", "MEDIUM", ["BLLĐ 2019 - Điều 113"], True, "colloquial_illegal",
            "'Nghỉ mát có lương tối đa 7 ngày' thực chất cắt xén phép năm dưới 12 ngày."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Mỗi ngày làm hành chính 8 tiếng nhưng nhân viên phải có mặt sớm 30 phút dọn dẹp và ở lại muộn 1 tiếng họp tổng kết không tính giờ làm.",
            "ILLEGAL", "MEDIUM", ["BLLĐ 2019 - Điều 105", "BLLĐ 2019 - Điều 98"], True, "colloquial_illegal",
            "Tổng thời gian làm việc bắt buộc thực tế lên 9.5h/ngày không trả lương tăng ca."
        ),
        (
            "labor_contract", "employee", "Điều 2",
            "Trước khi nhận bàn giao hàng hóa, tài xế phải đưa lại căn cước gắn chíp bản thật để công ty cất két sắt phòng trường hợp bỏ trốn.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 17"], True, "colloquial_illegal",
            "'Đưa lại căn cước bản thật cất két sắt' là hành vi giữ giấy tờ tùy thân bị cấm."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Chị em nào có bầu hoặc mới sinh em bé dưới 1 tuổi mà không đảm bảo tiến độ thì công ty sẽ thanh lý hợp đồng luôn cho gọn.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 137"], True, "colloquial_illegal",
            "'Có bầu/nuôi con dưới 1 tuổi thanh lý hợp đồng luôn' vi phạm Điều 137."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Lương tháng sẽ phát vào ngày 10, nhưng nếu dòng tiền công ty kẹt thì có thể dời sang tháng sau nữa (chậm hơn 30 ngày) mà không tính lãi gì thêm.",
            "ILLEGAL", "MEDIUM", ["BLLĐ 2019 - Điều 97"], True, "colloquial_illegal",
            "Chậm lương từ 15 ngày trở lên phải trả thêm khoản tiền đền bù lãi suất."
        ),
        (
            "service_contract", "freelancer", "Điều 10",
            "Trong hợp đồng dịch vụ thương mại giữa hai công ty, bên nào bùng kèo giao hàng trễ sẽ bị phạt nóng 20% giá trị đơn hàng vi phạm.",
            "ILLEGAL", "HIGH", ["LTM 2005 - Điều 301"], True, "colloquial_illegal",
            "'Phạt nóng 20% giá trị đơn hàng vi phạm' trong HĐ thương mại vượt trần 8%."
        ),
        (
            "labor_contract", "employee", "Điều 8",
            "Mỗi lần quên tắt điều hòa hoặc đi vệ sinh quá lâu sẽ bị phạt nguội 300k trừ thẳng vào phiếu lương kỳ đó.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 127"], True, "colloquial_illegal",
            "'Phạt nguội 300k trừ vào phiếu lương' là phạt tiền trái Điều 127."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Nhân viên bán hàng trình độ trung cấp phải học việc có hưởng lương 70% trong vòng 3 tháng trước khi ký hợp đồng chính thức.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 25", "BLLĐ 2019 - Điều 26"], True, "colloquial_illegal",
            "Ngụy trang thử việc bằng 'học việc' 3 tháng (90 ngày > 30 ngày) và lương 70% (< 85%)."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Cao điểm mùa Tết, nhân viên kho bắt buộc tăng ca 6 tiếng mỗi tối liên tục trong 3 tuần để kịp đơn hàng.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 107"], True, "colloquial_illegal",
            "Tăng ca 6 tiếng/ngày vượt quá giới hạn tối đa 4 giờ/ngày (tổng <= 12h/ngày)."
        ),
        (
            "labor_contract", "employee", "Điều 7",
            "Lương gộp trên hợp đồng đã bao gồm tiền bảo hiểm tự lo, nên công ty không trích nộp BHXH lên cơ quan nhà nước cho nhân viên chính thức.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 168"], True, "colloquial_illegal",
            "Thỏa thuận gộp BHXH vào lương để trốn đóng BHXH bắt buộc là trái luật."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Nhân viên muốn nghỉ việc giữa chừng dù báo trước 45 ngày cũng phải được sự đồng ý bằng chữ ký của Tổng Giám đốc mới được phép nghỉ.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 35"], True, "colloquial_illegal",
            "Quyền đơn phương chấm dứt của NLĐ không phụ thuộc vào sự đồng ý của NSDLĐ nếu báo trước đúng hạn."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Nếu nhân viên làm tăng ca vào ngày Giỗ Tổ Hùng Vương 10/3 Âm lịch thì được tính gấp rưỡi (150%) như tăng ca ngày thường.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 98"], True, "colloquial_illegal",
            "Làm thêm ngày lễ phải trả ít nhất 300% chứ không phải 150%."
        ),
        (
            "labor_contract", "employee", "Điều 2",
            "Công ty yêu cầu nhân viên giữ hộ sổ đỏ bản photo công chứng kèm bản chính bằng lái xe hạng C để đảm bảo an toàn tài sản.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 17"], True, "colloquial_illegal",
            "Giữ bản chính bằng lái xe vẫn là hành vi giữ bản chính giấy tờ bị cấm."
        ),
        (
            "labor_contract", "employee", "Điều 8",
            "Chỉ tiêu KPI không đạt mức 80% thì cuối tháng mặc định bị cấn trừ 15% lương cứng coi như tiền phạt trách nhiệm.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 127"], True, "colloquial_illegal",
            "'Cấn trừ 15% lương cứng coi như tiền phạt' vi phạm Điều 127."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Làm thêm giờ cả năm của đội ngũ vận hành kho có thể lên tới 350 giờ/năm tùy nhu cầu kinh doanh của ban điều hành.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 107"], True, "colloquial_illegal",
            "Làm thêm 350 giờ/năm vượt cả trần đặc biệt 300 giờ/năm."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Công ty ký liên tiếp 2 hợp đồng tập sự 60 ngày cho cùng một vị trí Chuyên viên Marketing để đánh giá kỹ hơn.",
            "ILLEGAL", "HIGH", ["BLLĐ 2019 - Điều 25"], True, "colloquial_illegal",
            "Ký 2 lần tập sự cho cùng một vị trí là lách luật thử việc 1 lần <= 60 ngày."
        ),
        (
            "service_contract", "freelancer", "Điều 10",
            "Hợp đồng thuê ngoài dịch vụ thiết kế giữa hai pháp nhân quy định nếu trễ deadline sẽ bị phạt bồi thường ấn định sẵn 18% giá trị phần bị chậm.",
            "ILLEGAL", "HIGH", ["LTM 2005 - Điều 301"], True, "colloquial_illegal",
            "Phạt vi phạm 18% trong quan hệ thương mại B2B vượt trần 8%."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Nhân viên làm việc dưới 3 năm chỉ có 9 ngày phép năm; từ năm thứ 4 trở đi mới được tính đủ 12 ngày.",
            "ILLEGAL", "MEDIUM", ["BLLĐ 2019 - Điều 113"], True, "colloquial_illegal",
            "Ngay từ năm đầu làm đủ 12 tháng đã phải được ít nhất 12 ngày phép năm."
        ),
    ]

    # =========================================================================
    # PART 3: 50 UNFAVORABLE SAMPLES (Lawful but commercially one-sided)
    # =========================================================================
    unfavorable_samples = [
        # Broad non-compete without compensation (1-10)
        (
            "labor_contract", "employee", "Điều 11",
            "Sau khi chấm dứt hợp đồng lao động, Người lao động không được phép làm việc cho bất kỳ doanh nghiệp nào hoạt động cùng ngành công nghệ thông tin trên toàn lãnh thổ Việt Nam trong thời hạn 36 tháng, và Công ty không chi trả bất kỳ khoản trợ cấp hạn chế cạnh tranh nào.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Điều khoản cấm cạnh tranh 3 năm phạm vi toàn quốc không kèm hỗ trợ tài chính gây bất lợi lớn cho NLĐ."
        ),
        (
            "labor_contract", "employee", "Điều 11",
            "Nhân viên cam kết không hợp tác, tư vấn hoặc thành lập doanh nghiệp cạnh tranh trực tiếp hay gián tiếp với Công ty trong vòng 24 tháng sau khi nghỉ việc mà không nhận khoản đền bù nào.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Non-compete 24 tháng không có khoản bù đắp tài chính."
        ),
        (
            "service_contract", "freelancer", "Điều 11",
            "Bên B (Freelancer) không được cung cấp dịch vụ thiết kế hoặc lập trình cho bất kỳ khách hàng nào thuộc lĩnh vực bán lẻ hoặc tài chính trong 2 năm sau khi kết thúc dự án, không kèm phí độc quyền.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Cấm cạnh tranh quá rộng theo ngành hàng cho freelancer mà không trả phí giữ chân."
        ),
        (
            "labor_contract", "employee", "Điều 11",
            "Trong suốt thời gian làm việc và 18 tháng sau khi nghỉ việc, Người lao động không được phép nhận bất kỳ dự án tự do (freelance) nào kể cả ngoài giờ hành chính và không liên quan đến lĩnh vực kinh doanh của Công ty.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Cấm cả công việc ngoài giờ không xung đột lợi ích và kéo dài sau nghỉ việc."
        ),
        (
            "service_contract", "freelancer", "Điều 11",
            "Freelancer cam kết độc quyền phục vụ duy nhất Bên A trong 12 tháng tới dù Bên A không cam kết khối lượng công việc tối thiểu hoặc thu nhập cố định hàng tháng.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Độc quyền một chiều nhưng không đảm bảo đầu việc hay thu nhập tối thiểu."
        ),
        # IP assignment of personal after-hours projects (6-12)
        (
            "labor_contract", "employee", "Điều 12",
            "Mọi sáng chế, mã nguồn, tác phẩm hoặc ý tưởng do Người lao động tạo ra trong thời gian còn hiệu lực hợp đồng — bao gồm cả sản phẩm tự phát triển vào cuối tuần tại nhà bằng thiết bị cá nhân — đều tự động thuộc quyền sở hữu duy nhất của Công ty.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Chiếm đoạt quyền sở hữu trí tuệ đối với cả dự án cá nhân làm ngoài giờ bằng thiết bị riêng."
        ),
        (
            "service_contract", "freelancer", "Điều 12",
            "Toàn bộ thư viện mã nguồn mở, công cụ phụ trợ và tài sản trí tuệ nền tảng mà Bên B đã xây dựng trước khi ký hợp đồng này nếu được sử dụng trong dự án đều tự động chuyển giao quyền sở hữu vĩnh viễn cho Bên A.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Tịch thu cả Background IP có từ trước của freelancer."
        ),
        (
            "labor_contract", "employee", "Điều 12",
            "Bất kỳ bài viết chuyên môn, thiết kế đồ họa hay phần mềm nào nhân viên phát triển trong vòng 12 tháng sau khi nghỉ việc có liên quan gián tiếp đến ngành của Công ty đều phải chuyển giao quyền sở hữu cho Công ty.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Kéo dài quyền chiếm hữu IP sang cả 12 tháng sau khi đã chấm dứt hợp đồng."
        ),
        (
            "service_contract", "freelancer", "Điều 12",
            "Bên B từ bỏ toàn bộ quyền nhân thân (bao gồm quyền đứng tên tác giả) đối với mọi sản phẩm sáng tạo bàn giao và đồng ý để Bên A tùy ý chỉnh sửa, chuyển nhượng mà không cần ghi nhận công sức.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Từ bỏ quyền được ghi nhận tác giả portfolio đối với freelancer."
        ),
        (
            "labor_contract", "employee", "Điều 12",
            "Nhân viên phải bàn giao toàn bộ tài khoản mạng xã hội chuyên môn cá nhân (LinkedIn, GitHub) được sử dụng để kết nối khách hàng trong thời gian làm việc cho Công ty khi nghỉ việc.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Yêu cầu bàn giao tài khoản cá nhân của nhân viên."
        ),
        # Long payment terms 90-120 days / conditional payment (11-20)
        (
            "service_contract", "freelancer", "Điều 5",
            "Bên A sẽ thanh toán phí dịch vụ cho Bên B trong vòng 120 ngày kể từ ngày nhận đủ hóa đơn tài chính hợp lệ và biên bản nghiệm thu cuối cùng.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Thời hạn thanh toán Net 120 ngày quá dài, đẩy rủi ro dòng tiền sang freelancer."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Thanh toán chỉ được thực hiện sau 90 ngày kể từ ngày Bên A thu được tiền từ khách hàng cuối cùng của Bên A (điều khoản pay-when-paid).",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Rủi ro thanh toán phụ thuộc vào bên thứ ba (pay-when-paid) + 90 ngày."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Bên A có quyền giữ lại 30% giá trị hợp đồng làm khoản bảo hành chất lượng trong thời hạn 18 tháng không tính lãi sau ngày nghiệm thu.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Giữ lại 30% phí dịch vụ tới 18 tháng không lãi suất quá bất lợi cho freelancer."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Trong trường hợp Bên A không hài lòng về mặt thẩm mỹ chủ quan đối với bản thiết kế, Bên A có quyền từ chối nghiệm thu và không thanh toán bất kỳ chi phí nào cho các công đoạn đã thực hiện.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Tiêu chí nghiệm thu chủ quan cho phép từ chối thanh toán toàn bộ công sức đã bỏ ra."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Bên A thanh toán toàn bộ 100% giá trị hợp đồng một lần duy nhất sau 95 ngày kể từ khi dự án hoàn tất hoàn toàn, không có tạm ứng hay chia đợt theo mốc.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Không có tạm ứng và dồn thanh toán sau 95 ngày."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Khoản thưởng doanh số quý chỉ được chi trả nếu Người lao động vẫn còn đang làm việc tại thời điểm phát thưởng; nếu đã nghỉ việc trước ngày chi trả dù đã hoàn thành 100% KPI của quý trước thì không được nhận.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Tước quyền hưởng thưởng đã đạt thành tích chỉ vì nghỉ việc trước ngày giải ngân."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Mọi chi phí phát sinh do Bên A thay đổi yêu cầu giữa chừng (nếu dưới 25% khối lượng công việc) đều được coi là nằm trong phạm vi trọn gói ban đầu, Bên B không được tính thêm phí.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Cho phép phình phạm vi (scope creep) tới 25% miễn phí."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Nếu Bên A chậm thanh toán quá hạn 90 ngày, Bên B vẫn phải tiếp tục duy trì hỗ trợ kỹ thuật và không được quyền tạm ngưng dịch vụ.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Cấm nhà cung cấp tạm ngưng dịch vụ ngay cả khi khách hàng chậm trả tiền."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Biên bản nghiệm thu được coi là tự động kéo dài không giới hạn nếu Bên A chưa phản hồi, và Bên B không được xuất hóa đơn yêu cầu thanh toán khi chưa có chữ ký của Bên A.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Bên A có thể trì hoãn nghiệm thu vô thời hạn để không phải trả tiền."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Cơ cấu thu nhập gồm 40% lương cơ bản và 60% phụ cấp hiệu quả công việc do quản lý trực tiếp đánh giá chủ quan hàng tháng mà không có tiêu chí định lượng rõ ràng.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Phần lớn thu nhập phụ thuộc đánh giá chủ quan dễ bị cắt giảm."
        ),
        # Auto-renewal traps & asymmetric termination (21-30)
        (
            "service_contract", "freelancer", "Điều 9",
            "Hợp đồng dịch vụ bảo trì này sẽ tự động gia hạn thêm 24 tháng với cùng đơn giá cũ trừ khi Bên B gửi thông báo bằng văn bản trước ngày hết hạn tối thiểu 90 ngày.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Bẫy tự động gia hạn dài 24 tháng với cửa sổ hủy quá hẹp (trước 90 ngày)."
        ),
        (
            "service_contract", "employer", "Điều 9",
            "Hợp đồng thuê phần mềm SaaS tự động gia hạn mỗi năm với mức tăng giá mặc định 20%/năm nếu khách hàng không gửi công văn hủy đúng 60 ngày trước ngày gia hạn.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Tự động gia hạn kèm tăng giá 20%/năm bất lợi cho bên thuê."
        ),
        (
            "service_contract", "freelancer", "Điều 9",
            "Bên A có quyền đơn phương chấm dứt hợp đồng bất kỳ lúc nào vì lý do thuận tiện chỉ cần báo trước 24 giờ và chỉ thanh toán phần sản phẩm đã nghiệm thu hoàn chỉnh, bỏ qua phần việc đang làm dở.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Chấm dứt tùy tiện một chiều trong 24h và không trả công phần việc dở dang."
        ),
        (
            "service_contract", "freelancer", "Điều 9",
            "Trong khi Bên A được quyền hủy hợp đồng bất cứ lúc nào không cần lý do, Bên B chỉ được quyền chấm dứt nếu chứng minh được Bên A vi phạm nghiêm trọng và phải báo trước 60 ngày.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Quyền chấm dứt hợp đồng mất cân xứng nghiêm trọng giữa hai bên."
        ),
        (
            "service_contract", "employer", "Điều 9",
            "Hợp đồng tự động gia hạn chu kỳ 36 tháng nếu Bên thuê dịch vụ không phản hồi email thông báo ẩn trong mục tin tức của nhà cung cấp trước 45 ngày.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Bẫy gia hạn tự động 3 năm với cơ chế thông báo thiếu minh bạch."
        ),
        # One-sided liability cap & indemnity (26-35)
        (
            "service_contract", "freelancer", "Điều 10",
            "Trách nhiệm bồi thường thiệt hại tối đa của Bên A trong mọi trường hợp không vượt quá 10% giá trị hợp đồng, trong khi Bên B phải chịu trách nhiệm bồi thường không giới hạn đối với mọi thiệt hại trực tiếp và gián tiếp của Bên A.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Giới hạn trách nhiệm một chiều: Bên A giới hạn 10%, Bên B chịu vô hạn."
        ),
        (
            "service_contract", "freelancer", "Điều 10",
            "Bên B đồng ý bồi hoàn và giữ cho Bên A vô can trước mọi khiếu nại từ bên thứ ba phát sinh từ sản phẩm, ngay cả khi lỗi bắt nguồn từ tài liệu hoặc yêu cầu kỹ thuật do chính Bên A cung cấp.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Bắt freelancer gánh trách nhiệm cho cả lỗi từ phía khách hàng."
        ),
        (
            "service_contract", "employer", "Điều 10",
            "Nhà cung cấp dịch vụ hoàn toàn miễn trừ trách nhiệm đối với mọi sự cố mất dữ liệu, gián đoạn hệ thống hoặc rò rỉ thông tin dù do lỗi cố ý hay sơ suất nghiêm trọng của nhà cung cấp.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Miễn trừ trách nhiệm toàn bộ cho nhà cung cấp bất lợi cho bên thuê."
        ),
        (
            "service_contract", "freelancer", "Điều 10",
            "Bên B phải chịu toàn bộ chi phí pháp lý, án phí và thiệt hại gián tiếp (bao gồm mất doanh thu, mất uy tín) nếu có tranh chấp liên quan đến tiến độ bàn giao.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Mở rộng nghĩa vụ bồi thường sang thiệt hại gián tiếp và chi phí pháp lý một chiều."
        ),
        (
            "service_contract", "freelancer", "Điều 10",
            "Mức phạt vi phạm tối đa 8% đối với Bên B được áp dụng cho cả trường hợp chậm trễ do Bên A cung cấp thông tin đầu vào muộn mà Bên B không có quyền gia hạn tiến độ.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Không cho gia hạn tiến độ khi lỗi chậm trễ xuất phát từ bên giao việc."
        ),
        # Unilateral modification of scope/KPI/policy (31-40)
        (
            "labor_contract", "employee", "Điều 1",
            "Công ty có toàn quyền thay đổi mô tả công việc, chỉ tiêu KPI và địa điểm làm việc sang tỉnh thành khác bất cứ lúc nào mà không cần thỏa thuận lại với Người lao động.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Cho phép đơn phương thay đổi địa điểm làm việc và KPI không cần đồng thuận."
        ),
        (
            "service_contract", "freelancer", "Điều 1",
            "Bên A được quyền chỉnh sửa phạm vi tính năng sản phẩm và lịch trình bàn giao tối đa 3 lần trong quá trình thực hiện mà không điều chỉnh tăng thù lao hoặc gia hạn thời gian.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Đơn phương thay đổi scope và giữ nguyên deadline/giá."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Chính sách hoa hồng bán hàng có thể được Ban Giám đốc điều chỉnh giảm tỷ lệ bất kỳ lúc nào trong năm và áp dụng hồi tố cho các đơn hàng chưa tất toán.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Cho phép cắt giảm hoa hồng và áp dụng hồi tố."
        ),
        (
            "service_contract", "employer", "Điều 1",
            "Nhà cung cấp có quyền đơn phương sửa đổi Điều khoản Dịch vụ và biểu phí hàng tháng chỉ bằng cách đăng tải trên website mà không cần thông báo trực tiếp hay sự đồng ý của Bên sử dụng.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Đơn phương sửa hợp đồng và tăng phí không cần thông báo."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Nhân viên phải luôn trong trạng thái sẵn sàng nghe điện thoại và xử lý sự cố từ xa vào buổi tối và cuối tuần theo yêu cầu đột xuất mà không có phụ cấp trực (on-call allowance).",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Bắt trực on-call ngoài giờ không có phụ cấp trực."
        ),
        # Miscellaneous commercial unfavorable clauses (36-50)
        (
            "service_contract", "freelancer", "Điều 7",
            "Bên B không được phép liệt kê tên dự án hoặc sản phẩm đã thiết kế vào hồ sơ năng lực (portfolio) cá nhân vĩnh viễn ngay cả khi sản phẩm đã ra mắt công chúng.",
            "UNFAVORABLE", "LOW", [], False, "none",
            "Cấm đưa sản phẩm đã công khai vào portfolio cá nhân gây bất lợi phát triển nghề nghiệp."
        ),
        (
            "service_contract", "freelancer", "Điều 8",
            "Bên B phải bảo hành và sửa lỗi miễn phí không giới hạn số lần trong thời hạn 24 tháng kể cả khi lỗi phát sinh do Bên A tự ý can thiệp chỉnh sửa mã nguồn.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Bảo hành 24 tháng miễn phí ngay cả khi khách hàng tự sửa gây lỗi."
        ),
        (
            "service_contract", "freelancer", "Điều 13",
            "Mọi tranh chấp phát sinh từ hợp đồng này sẽ được giải quyết tại Trung tâm Trọng tài Quốc tế ở Singapore bằng tiếng Anh, mọi chi phí đi lại và trọng tài do Bên B tạm ứng trước.",
            "UNFAVORABLE", "HIGH", [], False, "none",
            "Chọn trọng tài nước ngoài và bắt freelancer tạm ứng chi phí khiến quyền khởi kiện gần như bất khả thi."
        ),
        (
            "labor_contract", "employee", "Điều 11",
            "Người lao động cam kết trong 24 tháng sau khi nghỉ việc không được giới thiệu, mời gọi hoặc tuyển dụng bất kỳ nhân sự cũ nào của Công ty, nếu vi phạm phải bồi thường 500.000.000 đồng.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Điều khoản non-solicitation kèm mức bồi thường ấn định quá cao."
        ),
        (
            "service_contract", "freelancer", "Điều 6",
            "Trong quá trình thực hiện hợp đồng, Bên B phải sử dụng phần mềm bản quyền thương mại đắt tiền do Bên A chỉ định và tự chi trả 100% chi phí mua bản quyền đó.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Đẩy chi phí công cụ bản quyền đắt đỏ sang freelancer."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Người lao động phải thông báo kế hoạch nghỉ phép năm trước ít nhất 45 ngày và Công ty có quyền từ chối mọi yêu cầu nghỉ phép trong 6 tháng cao điểm liên tiếp.",
            "UNFAVORABLE", "LOW", [], False, "none",
            "Quy trình xin nghỉ phép quá khắt khe hạn chế quyền sắp xếp thời gian của NLĐ."
        ),
        (
            "service_contract", "freelancer", "Điều 4",
            "Bên B phải chịu toàn bộ rủi ro tỷ giá và chi phí chuyển khoản quốc tế; nếu số tiền thực nhận bị ngân hàng trung gian khấu trừ thì Bên A không có nghĩa vụ bù đắp.",
            "UNFAVORABLE", "LOW", [], False, "none",
            "Đẩy toàn bộ phí chuyển khoản và rủi ro tỷ giá sang bên nhận thanh toán."
        ),
        (
            "service_contract", "employer", "Điều 8",
            "Nhà cung cấp không cam kết bất kỳ chỉ số SLA (thời gian hoạt động tối thiểu) nào và không hoàn phí ngay cả khi hệ thống ngừng hoạt động quá 72 giờ liên tục.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Không có SLA và không hoàn tiền khi dịch vụ gián đoạn nghiêm trọng."
        ),
        (
            "labor_contract", "employee", "Điều 10",
            "Công ty có quyền giám sát toàn bộ nội dung tin nhắn, email cá nhân đăng nhập trên thiết bị công ty cấp kể cả ngoài giờ làm việc.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Xâm phạm quyền riêng tư liên lạc cá nhân ngoài giờ."
        ),
        (
            "service_contract", "freelancer", "Điều 3",
            "Số lần chỉnh sửa thiết kế (revisions) theo yêu cầu của Bên A là không giới hạn cho đến khi Bên A ký duyệt bản cuối cùng.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Chỉnh sửa không giới hạn (unlimited revisions) dễ dẫn đến bóc lột công sức."
        ),
        (
            "labor_contract", "employee", "Điều 12",
            "Người lao động phải hoàn trả toàn bộ chi phí đào tạo nội bộ (bao gồm cả lương trong thời gian học việc) nếu nghỉ việc trước 36 tháng mà không cần chứng từ hóa đơn thực tế.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Yêu cầu hoàn trả chi phí đào tạo không có hóa đơn chứng từ hợp lệ và thời hạn cam kết quá dài."
        ),
        (
            "service_contract", "freelancer", "Điều 9",
            "Nếu dự án bị tạm hoãn theo yêu cầu của Bên A trong tối đa 6 tháng, Bên B không được tính phí chờ và phải sẵn sàng tiếp tục ngay khi Bên A thông báo lại.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Tạm hoãn dự án tới 6 tháng không phí chờ gây kẹt lịch freelancer."
        ),
        (
            "service_contract", "employer", "Điều 11",
            "Bên cung cấp dịch vụ được quyền chuyển nhượng toàn bộ hợp đồng và nghĩa vụ bảo trì cho bất kỳ bên thứ ba nào mà không cần thông báo hay xin phép Bên thuê.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Cho phép chuyển nhượng hợp đồng cho bên thứ ba không cần chấp thuận."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Phụ cấp ăn trưa và xăng xe chỉ được chi trả bằng phiếu mua hàng nội bộ của đối tác Công ty thay vì tiền mặt hoặc chuyển khoản.",
            "UNFAVORABLE", "LOW", [], False, "none",
            "Trả phụ cấp bằng voucher nội bộ hạn chế giá trị sử dụng."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Trường hợp Bên B giao trễ hạn 1 ngày dù do sự cố mất điện diện rộng tại địa phương, Bên B vẫn bị khấu trừ ngay 8% tổng giá trị hợp đồng thay vì phần nghĩa vụ chậm.",
            "UNFAVORABLE", "MEDIUM", [], False, "none",
            "Không miễn trừ bất khả kháng và áp dụng phạt trên tổng giá trị hợp đồng."
        ),
    ]

    # =========================================================================
    # PART 4: 50 STANDARD SAFE SAMPLES
    # =========================================================================
    standard_safe = [
        (
            "labor_contract", "employee", "Điều 1",
            "Công ty tuyển dụng Người lao động vào vị trí Chuyên viên Phát triển Phần mềm theo loại hợp đồng lao động xác định thời hạn 24 tháng.",
            "SAFE", "LOW", [], False, "none",
            "Hợp đồng xác định thời hạn 24 tháng hoàn toàn hợp pháp."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Mức lương chính thức của Người lao động là 25.000.000 đồng/tháng, được thanh toán đầy đủ vào ngày 05 hàng tháng qua tài khoản ngân hàng.",
            "SAFE", "LOW", [], False, "none",
            "Thanh toán lương định kỳ rõ ràng bằng chuyển khoản."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Thời giờ làm việc bình thường là 08 giờ/ngày và 40 giờ/tuần, từ thứ Hai đến thứ Sáu hàng tuần (nghỉ thứ Bảy và Chủ nhật).",
            "SAFE", "LOW", [], False, "none",
            "40 giờ/tuần tuân thủ tốt chuẩn Điều 105 BLLĐ 2019."
        ),
        (
            "labor_contract", "employee", "Điều 7",
            "Công ty và Người lao động tham gia đầy đủ Bảo hiểm xã hội, Bảo hiểm y tế và Bảo hiểm thất nghiệp bắt buộc theo đúng tỷ lệ quy định của pháp luật.",
            "SAFE", "LOW", [], False, "none",
            "Tuân thủ đầy đủ nghĩa vụ bảo hiểm bắt buộc."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Người lao động làm đủ 12 tháng được hưởng 12 ngày nghỉ hằng năm nguyên lương; cứ đủ 05 năm làm việc tại Công ty được tăng thêm 01 ngày phép.",
            "SAFE", "LOW", [], False, "none",
            "Đúng quy định Điều 113 và Điều 114 BLLĐ 2019."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Người lao động được nghỉ hưởng nguyên lương vào các ngày lễ, Tết dương lịch, Tết Âm lịch, Giỗ Tổ Hùng Vương theo quy định của Bộ luật Lao động.",
            "SAFE", "LOW", [], False, "none",
            "Nghỉ lễ Tết đúng quy định Điều 112 BLLĐ 2019."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Người lao động được nghỉ việc riêng hưởng nguyên lương 03 ngày khi kết hôn, 01 ngày khi con kết hôn, và 03 ngày khi cha đẻ, mẹ đẻ, vợ, chồng hoặc con qua đời.",
            "SAFE", "LOW", [], False, "none",
            "Đúng quy định Điều 115 BLLĐ 2019."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Khi kết thúc hợp đồng lao động đúng pháp luật, hai bên có trách nhiệm hoàn tất bàn giao công việc và Công ty thanh toán đầy đủ các khoản quyền lợi trong vòng 14 ngày làm việc.",
            "SAFE", "LOW", [], False, "none",
            "Đúng thời hạn thanh toán khi chấm dứt HĐLĐ Điều 48."
        ),
        (
            "labor_contract", "employee", "Điều 10",
            "Công ty trang bị đầy đủ máy tính xách tay, bảo hộ lao động và các phương tiện làm việc cần thiết phục vụ công việc chuyên môn của Người lao động.",
            "SAFE", "LOW", [], False, "none",
            "Nghĩa vụ cung cấp phương tiện làm việc hợp lệ."
        ),
        (
            "labor_contract", "employee", "Điều 13",
            "Mọi tranh chấp lao động phát sinh trước hết được giải quyết thông qua thương lượng hòa giải; trường hợp không thành sẽ đưa ra Hòa giải viên lao động hoặc Tòa án có thẩm quyền.",
            "SAFE", "LOW", [], False, "none",
            "Cơ chế giải quyết tranh chấp đúng pháp luật."
        ),
        (
            "service_contract", "freelancer", "Điều 1",
            "Bên B đồng ý thực hiện dịch vụ thiết kế giao diện website thương mại điện tử cho Bên A theo đúng mô tả kỹ thuật tại Phụ lục 01 đính kèm.",
            "SAFE", "LOW", [], False, "none",
            "Phạm vi công việc rõ ràng gắn với phụ lục."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Bên A tạm ứng 40% giá trị hợp đồng ngay sau khi ký kết và thanh toán 60% còn lại trong vòng 15 ngày làm việc kể từ ngày ký biên bản nghiệm thu.",
            "SAFE", "LOW", [], False, "none",
            "Lịch thanh toán 40/60 với Net 15 ngày rất công bằng."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Trường hợp Bên A chậm thanh toán quá thời hạn quy định, Bên A phải trả thêm tiền lãi chậm trả theo lãi suất quá hạn trung bình trên thị trường.",
            "SAFE", "LOW", [], False, "none",
            "Điều khoản bảo vệ quyền lợi thanh toán cho bên cung ứng."
        ),
        (
            "service_contract", "freelancer", "Điều 3",
            "Trong phạm vi chi phí trọn gói, Bên B hỗ trợ tối đa 03 lượt chỉnh sửa thiết kế hợp lý; các yêu cầu phát sinh thêm ngoài phạm vi sẽ được báo giá bổ sung bằng văn bản.",
            "SAFE", "LOW", [], False, "none",
            "Giới hạn số lần chỉnh sửa và tính phí phần phát sinh minh bạch."
        ),
        (
            "service_contract", "freelancer", "Điều 12",
            "Quyền sở hữu trí tuệ đối với sản phẩm hoàn chỉnh chỉ chuyển giao cho Bên A sau khi Bên A hoàn tất thanh toán 100% giá trị hợp đồng; các công cụ nền tảng có sẵn của Bên B vẫn thuộc quyền sở hữu của Bên B.",
            "SAFE", "LOW", [], False, "none",
            "Chuyển giao IP gắn với thanh toán đầy đủ và bảo toàn Background IP."
        ),
        (
            "service_contract", "freelancer", "Điều 9",
            "Mỗi bên đều có quyền đơn phương chấm dứt hợp đồng nếu thông báo bằng văn bản trước 15 ngày; khi đó Bên A phải thanh toán đầy đủ khối lượng công việc Bên B đã thực hiện hợp lệ.",
            "SAFE", "LOW", [], False, "none",
            "Quyền chấm dứt cân xứng và trả công phần việc đã làm."
        ),
        (
            "service_contract", "freelancer", "Điều 10",
            "Trách nhiệm bồi thường thiệt hại tối đa của mỗi bên phát sinh từ hợp đồng này không vượt quá 100% tổng giá trị hợp đồng đã ký kết.",
            "SAFE", "LOW", [], False, "none",
            "Giới hạn trách nhiệm đối xứng 100% giá trị hợp đồng."
        ),
        (
            "service_contract", "freelancer", "Điều 14",
            "Không bên nào phải chịu trách nhiệm về việc chậm trễ hoặc không thực hiện nghĩa vụ do sự kiện bất khả kháng như thiên tai, dịch bệnh, hỏa hoạn hoặc thay đổi pháp luật.",
            "SAFE", "LOW", [], False, "none",
            "Điều khoản bất khả kháng tiêu chuẩn."
        ),
        (
            "labor_contract", "employer", "Điều 1",
            "Người lao động thực hiện công việc tại trụ sở chính của Công ty tại Quận 1, TP. Hồ Chí Minh; mọi sự thay đổi địa điểm làm việc dài hạn phải được hai bên thỏa thuận bằng phụ lục.",
            "SAFE", "LOW", [], False, "none",
            "Địa điểm làm việc rõ ràng, sửa đổi cần đồng thuận."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Người lao động được xem xét điều chỉnh tăng lương định kỳ hàng năm căn cứ vào kết quả đánh giá năng lực minh bạch và tình hình kinh doanh của Công ty.",
            "SAFE", "LOW", [], False, "none",
            "Chế độ nâng lương định kỳ hợp lệ."
        ),
        (
            "labor_contract", "employee", "Điều 7",
            "Công ty tổ chức khám sức khỏe định kỳ ít nhất mỗi năm một lần cho Người lao động và chi trả toàn bộ chi phí khám theo danh mục quy định.",
            "SAFE", "LOW", [], False, "none",
            "Thực hiện đúng nghĩa vụ khám sức khỏe định kỳ."
        ),
        (
            "labor_contract", "employee", "Điều 8",
            "Người lao động có trách nhiệm bảo quản thiết bị được giao và tuân thủ nội quy lao động đã được đăng ký hợp lệ với cơ quan quản lý nhà nước.",
            "SAFE", "LOW", [], False, "none",
            "Nghĩa vụ tuân thủ nội quy lao động hợp pháp."
        ),
        (
            "service_contract", "employer", "Điều 7",
            "Hai bên cam kết giữ bí mật các thông tin kỹ thuật, dữ liệu khách hàng và báo giá trao đổi trong quá trình thực hiện hợp đồng trong thời hạn 24 tháng kể từ ngày chấm dứt.",
            "SAFE", "LOW", [], False, "none",
            "NDA song phương 24 tháng hợp lý trong quan hệ B2B."
        ),
        (
            "service_contract", "freelancer", "Điều 8",
            "Bên B bảo hành sửa lỗi kỹ thuật (bug fixing) miễn phí trong vòng 03 tháng kể từ ngày nghiệm thu đối với các lỗi thuộc phạm vi đặc tả ban đầu.",
            "SAFE", "LOW", [], False, "none",
            "Thời hạn bảo hành 3 tháng cho lỗi đúng phạm vi là thông lệ tốt."
        ),
        (
            "labor_contract", "employee", "Điều 14",
            "Hợp đồng này được lập thành 02 bản tiếng Việt có giá trị pháp lý như nhau, mỗi bên giữ 01 bản và có hiệu lực kể từ ngày ký.",
            "SAFE", "LOW", [], False, "none",
            "Điều khoản hiệu lực tiêu chuẩn."
        ),
        (
            "service_contract", "freelancer", "Điều 13",
            "Tranh chấp phát sinh nếu không thương lượng được trong 30 ngày sẽ được đưa ra Tòa án nhân dân có thẩm quyền tại Việt Nam giải quyết theo pháp luật Việt Nam.",
            "SAFE", "LOW", [], False, "none",
            "Thẩm quyền giải quyết tranh chấp rõ ràng, phù hợp."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Công ty hỗ trợ phụ cấp ăn trưa 800.000 đồng/tháng và phụ cấp gửi xe hàng tháng cùng kỳ trả lương chính thức.",
            "SAFE", "LOW", [], False, "none",
            "Phụ cấp phúc lợi bổ sung hợp lệ."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Trong trường hợp làm việc ban đêm từ 22 giờ đến 06 giờ sáng hôm sau, Người lao động được trả thêm ít nhất bằng 30% tiền lương tính theo đơn giá ngày bình thường.",
            "SAFE", "LOW", [], False, "none",
            "Đúng mức phụ cấp làm đêm >= 30% theo Điều 98 BLLĐ 2019."
        ),
        (
            "service_contract", "employer", "Điều 5",
            "Bên A sẽ kiểm tra và phản hồi nghiệm thu trong vòng 07 ngày làm việc kể từ ngày nhận bàn giao; nếu quá thời hạn mà không có phản hồi bằng văn bản thì sản phẩm mặc nhiên được coi là đạt nghiệm thu.",
            "SAFE", "LOW", [], False, "none",
            "Cơ chế nghiệm thu có thời hạn rõ ràng, tránh treo thanh toán."
        ),
        (
            "labor_contract", "employee", "Điều 1",
            "Sau khi hết hạn hợp đồng xác định thời hạn 12 tháng, nếu Người lao động tiếp tục làm việc thì trong vòng 30 ngày hai bên sẽ ký kết hợp đồng lao động mới theo quy định.",
            "SAFE", "LOW", [], False, "none",
            "Tuân thủ Điều 20 BLLĐ 2019 về chuyển tiếp hợp đồng."
        ),
        (
            "service_contract", "freelancer", "Điều 2",
            "Bên B thực hiện dịch vụ với tư cách nhà thầu độc lập, tự chủ về thời gian và địa điểm làm việc miễn đảm bảo đúng các mốc bàn giao đã thống nhất.",
            "SAFE", "LOW", [], False, "none",
            "Xác định đúng bản chất nhà thầu độc lập."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Lao động nữ trong thời gian nuôi con dưới 12 tháng tuổi được nghỉ mỗi ngày 60 phút trong thời gian làm việc và vẫn hưởng đủ tiền lương.",
            "SAFE", "LOW", [], False, "none",
            "Đúng quyền lợi bảo vệ thai sản Điều 137 BLLĐ 2019."
        ),
        (
            "labor_contract", "employee", "Điều 6",
            "Lao động nữ được nghỉ thai sản 06 tháng theo quy định của Luật Bảo hiểm xã hội và được bảo đảm việc làm cũ khi trở lại làm việc.",
            "SAFE", "LOW", [], False, "none",
            "Đúng chế độ nghỉ thai sản Điều 139 BLLĐ 2019."
        ),
        (
            "service_contract", "freelancer", "Điều 6",
            "Bên A có trách nhiệm cung cấp đầy đủ tài khoản truy cập, tài liệu thương hiệu và phản hồi kịp thời trong vòng 03 ngày làm việc để Bên B đảm bảo tiến độ.",
            "SAFE", "LOW", [], False, "none",
            "Nghĩa vụ phối hợp hợp lý của bên giao việc."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Tiền lương tháng thứ 13 được chi trả theo tỷ lệ thời gian làm việc thực tế trong năm cho những nhân viên làm việc từ đủ 01 tháng trở lên.",
            "SAFE", "LOW", [], False, "none",
            "Chính sách lương tháng 13 minh bạch, công bằng."
        ),
        (
            "service_contract", "employer", "Điều 9",
            "Hợp đồng tự động chấm dứt khi hai bên hoàn tất mọi nghĩa vụ bàn giao và thanh toán, trừ khi hai bên ký phụ lục gia hạn bằng văn bản.",
            "SAFE", "LOW", [], False, "none",
            "Không có bẫy tự động gia hạn."
        ),
        (
            "labor_contract", "employee", "Điều 12",
            "Mọi sản phẩm phần mềm do Người lao động tạo ra trong giờ làm việc theo nhiệm vụ được phân công và sử dụng tài nguyên của Công ty thuộc quyền sở hữu của Công ty.",
            "SAFE", "LOW", [], False, "none",
            "Sở hữu trí tuệ đối với sản phẩm tạo ra theo nhiệm vụ công việc là hoàn toàn hợp pháp."
        ),
        (
            "service_contract", "freelancer", "Điều 7",
            "Bên B được quyền hiển thị sản phẩm đã hoàn thành và đã được Bên A công bố rộng rãi trong hồ sơ năng lực (portfolio) của mình với ghi chú tên dự án.",
            "SAFE", "LOW", [], False, "none",
            "Cho phép freelancer sử dụng sản phẩm đã công khai vào portfolio."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Người lao động được nghỉ giải lao giữa ca ít nhất 30 phút liên tục nếu làm việc từ 06 giờ trở lên trong ngày, tính vào giờ làm việc đối với ca làm việc liên tục.",
            "SAFE", "LOW", [], False, "none",
            "Đúng quy định nghỉ trong giờ làm việc Điều 109 BLLĐ 2019."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Mỗi tuần Người lao động được nghỉ ít nhất 24 giờ liên tục vào ngày Chủ nhật hằng tuần.",
            "SAFE", "LOW", [], False, "none",
            "Đúng quy định nghỉ hằng tuần Điều 111 BLLĐ 2019."
        ),
        (
            "service_contract", "freelancer", "Điều 4",
            "Thuế thu nhập cá nhân vãng lai (nếu có theo quy định pháp luật thuế hiện hành) sẽ được Bên A khấu trừ tại nguồn và cấp chứng từ khấu trừ thuế đầy đủ cho Bên B.",
            "SAFE", "LOW", [], False, "none",
            "Thực hiện đúng nghĩa vụ khấu trừ và cấp chứng từ thuế."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Công ty thực hiện trích nộp thuế thu nhập cá nhân theo biểu thuế lũy tiến từng phần và quyết toán thuế hàng năm nếu Người lao động ủy quyền hợp lệ.",
            "SAFE", "LOW", [], False, "none",
            "Tuân thủ đúng quy định thuế TNCN."
        ),
        (
            "service_contract", "employer", "Điều 14",
            "Mọi sửa đổi, bổ sung đối với hợp đồng này chỉ có hiệu lực khi được lập thành văn bản có chữ ký xác nhận của đại diện hợp pháp cả hai bên.",
            "SAFE", "LOW", [], False, "none",
            "Yêu cầu đồng thuận bằng văn bản khi sửa hợp đồng."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Hợp đồng lao động có thể chấm dứt bất cứ lúc nào khi cả hai bên đạt được thỏa thuận chấm dứt bằng văn bản.",
            "SAFE", "LOW", [], False, "none",
            "Thỏa thuận chấm dứt HĐLĐ theo khoản 3 Điều 34 BLLĐ 2019."
        ),
        (
            "service_contract", "freelancer", "Điều 11",
            "Hai bên cam kết không lôi kéo nhân sự chủ chốt đang trực tiếp tham gia dự án của bên kia trong suốt thời gian thực hiện hợp đồng và 06 tháng sau nghiệm thu.",
            "SAFE", "LOW", [], False, "none",
            "Điều khoản non-solicitation song phương ngắn hạn (6 tháng) hợp lý."
        ),
        (
            "labor_contract", "employee", "Điều 10",
            "Công ty cam kết tuân thủ các quy định về an toàn, vệ sinh lao động và mua bảo hiểm tai nạn lao động, bệnh nghề nghiệp theo luật định.",
            "SAFE", "LOW", [], False, "none",
            "Tuân thủ an toàn vệ sinh lao động."
        ),
        (
            "service_contract", "freelancer", "Điều 5",
            "Giá trị hợp đồng đã bao gồm thuế GTGT 10% và toàn bộ chi phí thực hiện dịch vụ đã thống nhất trong phụ lục báo giá.",
            "SAFE", "LOW", [], False, "none",
            "Minh bạch giá trị và thuế."
        ),
        (
            "labor_contract", "employee", "Điều 14",
            "Các điều khoản chưa được đề cập trong hợp đồng này sẽ được thực hiện theo Nội quy lao động hợp lệ của Công ty và Bộ luật Lao động 2019.",
            "SAFE", "LOW", [], False, "none",
            "Dẫn chiếu áp dụng pháp luật chuẩn."
        ),
        (
            "service_contract", "freelancer", "Điều 6",
            "Mỗi bên cử một đầu mối liên lạc chính thức bằng email để trao đổi công việc và xác nhận các mốc nghiệm thu trung gian.",
            "SAFE", "LOW", [], False, "none",
            "Quy định phối hợp dự án minh bạch."
        ),
        (
            "labor_contract", "employee", "Điều 13",
            "Người lao động có quyền khiếu nại lên Công đoàn cơ sở hoặc cơ quan thanh tra lao động nếu nhận thấy quyền lợi hợp pháp bị xâm phạm.",
            "SAFE", "LOW", [], False, "none",
            "Ghi nhận quyền khiếu nại hợp pháp của NLĐ."
        ),
    ]

    # =========================================================================
    # PART 5: 30 TRICKY LAWFUL "MẪU GÀI" SAFE SAMPLES (is_trap=True, trap_type="safe_trap")
    # =========================================================================
    safe_traps = [
        # 180-day probation for enterprise manager (Điều 25 BLLĐ 2019 + Luật Doanh nghiệp 2020)
        (
            "labor_contract", "employee", "Điều 3",
            "Thời gian thử việc đối với chức danh Giám đốc Điều hành (Người quản lý doanh nghiệp theo Luật Doanh nghiệp 2020) là 180 ngày.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Người quản lý doanh nghiệp được phép thử việc tối đa 180 ngày theo khoản 1 Điều 25 BLLĐ 2019."
        ),
        (
            "labor_contract", "employer", "Điều 3",
            "Ông Nguyễn Văn A được bổ nhiệm giữ chức vụ Phó Tổng Giám đốc (người quản lý doanh nghiệp theo Điều 4 khoản 24 Luật Doanh nghiệp) với thời gian thử việc 150 ngày.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: 150 ngày <= 180 ngày đối với người quản lý doanh nghiệp."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Chức danh Kế toán trưởng kiêm Thành viên Ban Giám đốc điều hành công ty áp dụng thời hạn thử việc đúng 180 ngày theo thỏa thuận.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Người quản lý doanh nghiệp (Kế toán trưởng/Ban Giám đốc) được thử việc tới 180 ngày."
        ),
        # Exact 85% probation salary (Điều 26 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 4",
            "Trong thời gian thử việc 60 ngày đối với vị trí Kỹ sư dữ liệu (trình độ Đại học), Người lao động được hưởng đúng 85% mức lương chính thức.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: 85% là mức sàn hợp pháp theo Điều 26 BLLĐ 2019."
        ),
        (
            "labor_contract", "employee", "Điều 4",
            "Mức lương thử việc của Giám đốc Kinh doanh trong 180 ngày thử việc là 85% mức lương chính thức của chức danh này.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Thử việc 180 ngày cho Giám đốc và lương 85% đều đúng luật."
        ),
        # Exact 60d / 30d / 6d probation limits
        (
            "labor_contract", "employee", "Điều 3",
            "Thời gian thử việc đối với vị trí Chuyên viên Nhân sự (yêu cầu trình độ Cao đẳng trở lên) là 60 ngày.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đúng trần 60 ngày cho trình độ cao đẳng trở lên."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Kỹ thuật viên bảo trì điện có bằng Trung cấp nghề áp dụng thời gian thử việc đúng 30 ngày.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đúng trần 30 ngày cho trình độ trung cấp/công nhân kỹ thuật."
        ),
        (
            "labor_contract", "employee", "Điều 3",
            "Nhân viên bảo vệ ca đêm (công việc không yêu cầu trình độ chuyên môn kỹ thuật) thử việc đúng 06 ngày làm việc.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đúng trần 6 ngày làm việc cho công việc khác."
        ),
        # Exact 8% commercial penalty (Điều 301 LTM 2005)
        (
            "service_contract", "freelancer", "Điều 10",
            "Trong hợp đồng dịch vụ thương mại B2B này, nếu một bên vi phạm tiến độ bàn giao sẽ chịu mức phạt vi phạm đúng bằng 8% giá trị phần nghĩa vụ hợp đồng bị vi phạm.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đúng mức trần tối đa 8% phần nghĩa vụ bị vi phạm theo Điều 301 LTM 2005."
        ),
        (
            "service_contract", "employer", "Điều 10",
            "Mức phạt vi phạm hợp đồng thương mại được hai bên thống nhất là 5% giá trị phần nghĩa vụ bị vi phạm.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: 5% <= 8% theo Điều 301 LTM 2005."
        ),
        # Civil contract penalty freely agreed > 8% under BLDS 2015 Điều 418 (NOT LTM!)
        (
            "service_contract", "freelancer", "Điều 10",
            "Đây là hợp đồng dịch vụ dân sự thuần túy giữa hai cá nhân (không nhằm mục đích sinh lợi thương mại) theo Bộ luật Dân sự 2015; hai bên tự nguyện thỏa thuận mức phạt vi phạm 15% giá trị phần nghĩa vụ vi phạm.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Hợp đồng dân sự thuần túy áp dụng Điều 418 BLDS 2015 không bị khống chế trần 8% như LTM 2005."
        ),
        (
            "service_contract", "employer", "Điều 10",
            "Hợp đồng dân sự cá nhân ký kết theo Điều 418 Bộ luật Dân sự 2015 quy định mức phạt vi phạm tự nguyện thỏa thuận là 12% giá trị nghĩa vụ bị vi phạm.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Phạt vi phạm dân sự theo BLDS Điều 418 do các bên tự thỏa thuận."
        ),
        # Lawful 45-day / 30-day / 3-day notice (Điều 35, 36 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 9",
            "Đối với hợp đồng lao động không xác định thời hạn, mỗi bên khi đơn phương chấm dứt hợp đồng (trường hợp luật cho phép) phải báo trước cho bên kia ít nhất 45 ngày.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đúng thời hạn báo trước 45 ngày cho HĐ không xác định thời hạn."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Người lao động làm việc theo hợp đồng xác định thời hạn 24 tháng có quyền đơn phương chấm dứt hợp đồng lao động mà không cần lý do miễn báo trước ít nhất 30 ngày.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đúng quyền đơn phương của NLĐ và hạn báo trước 30 ngày theo Điều 35."
        ),
        (
            "labor_contract", "employee", "Điều 9",
            "Khi chấm dứt hợp đồng xác định thời hạn 09 tháng, bên đơn phương thực hiện quyền chấm dứt hợp pháp phải báo trước ít nhất 03 ngày làm việc.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: HĐ dưới 12 tháng báo trước ít nhất 3 ngày làm việc."
        ),
        # Voluntary overtime within statutory limits and paid 150%/200%/300% (Điều 98, 107)
        (
            "labor_contract", "employee", "Điều 5",
            "Khi có sự đồng ý tự nguyện của Người lao động, việc làm thêm giờ không vượt quá 04 giờ/ngày, 40 giờ/tháng và 200 giờ/năm, được trả 150% (ngày thường), 200% (ngày nghỉ tuần), 300% (ngày lễ).",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đủ sự đồng ý, đúng giới hạn giờ và đúng đơn giá 150%/200%/300%."
        ),
        (
            "labor_contract", "employee", "Điều 5",
            "Doanh nghiệp thuộc ngành sản xuất gia công hàng dệt may xuất khẩu được tổ chức làm thêm tối đa 300 giờ/năm khi Người lao động đồng ý và trả đủ lương tăng ca theo Điều 98.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Ngành dệt may xuất khẩu thuộc danh mục đặc thù được phép làm thêm tới 300h/năm theo khoản 3 Điều 107."
        ),
        # Reasonable 12-month NDA protecting trade secrets
        (
            "labor_contract", "employee", "Điều 11",
            "Người lao động có nghĩa vụ bảo mật bí mật kinh doanh và dữ liệu kỹ thuật nội bộ của Công ty trong 12 tháng sau khi nghỉ việc; điều khoản này không hạn chế quyền làm việc tại các doanh nghiệp khác.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: NDA bảo vệ bí mật kinh doanh hợp lý, không cấm làm việc (không phải non-compete)."
        ),
        (
            "service_contract", "freelancer", "Điều 7",
            "Bên B cam kết không tiết lộ mã nguồn độc quyền và thông tin khách hàng của Bên A cho bên thứ ba trong thời hạn 12 tháng sau khi kết thúc dự án.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: NDA tiêu chuẩn 12 tháng bảo vệ bí mật thương mại."
        ),
        # Lawful training cost reimbursement with valid invoices (Điều 62 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 12",
            "Trường hợp Công ty cử Người lao động đi đào tạo chuyên sâu ở nước ngoài theo hợp đồng đào tạo nghề riêng và NLĐ tự ý nghỉ việc trước thời hạn cam kết 24 tháng, NLĐ phải hoàn trả chi phí đào tạo thực tế có hóa đơn, chứng từ hợp lệ.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Hoàn trả chi phí đào tạo có hợp đồng đào tạo và hóa đơn chứng từ hợp lệ đúng Điều 62 BLLĐ 2019."
        ),
        # Probation termination without prior notice (Điều 27 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 3",
            "Trong thời gian thử việc, mỗi bên đều có quyền hủy bỏ hợp đồng thử việc hoặc hợp đồng lao động đã giao kết mà không cần báo trước và không phải bồi thường nếu việc làm thử không đạt yêu cầu.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Điều 27 khoản 2 BLLĐ 2019 cho phép hủy thử việc không cần báo trước và không bồi thường."
        ),
        # Holding certified copies (NOT originals) of documents
        (
            "labor_contract", "employee", "Điều 2",
            "Khi nhận việc, Người lao động nộp 01 bản sao có chứng thực Căn cước công dân và bản sao có chứng thực Bằng tốt nghiệp Đại học để lưu hồ sơ nhân sự (không giữ bản chính).",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Lưu bản sao chứng thực (không giữ bản chính) là hợp pháp."
        ),
        # Lawful material damage compensation <= 30% monthly salary deduction (Điều 129, 102)
        (
            "labor_contract", "employee", "Điều 8",
            "Nếu Người lao động làm hư hỏng dụng cụ làm việc với lỗi sơ suất gây thiệt hại không quá 10 tháng lương tối thiểu vùng, mức bồi thường tối đa là 03 tháng lương và được khấu trừ không quá 30% tiền lương hàng tháng.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đúng quy định bồi thường tối đa 3 tháng lương và khấu trừ <= 30%/tháng theo Điều 129 & 102."
        ),
        # Lawful disciplinary measures (Điều 124 BLLĐ 2019)
        (
            "labor_contract", "employee", "Điều 8",
            "Các hình thức xử lý kỷ luật lao động áp dụng tại Công ty bao gồm: Khiển trách; Kéo dài thời hạn nâng lương không quá 06 tháng; Cách chức; và Sa thải theo đúng trình tự Nội quy lao động.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Liệt kê đúng 4 hình thức kỷ luật hợp pháp tại Điều 124 BLLĐ 2019."
        ),
        # Lawful 100% probation salary
        (
            "labor_contract", "employee", "Điều 4",
            "Người lao động được hưởng 100% mức lương chính thức ngay trong suốt 60 ngày thử việc.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Trả 100% lương thử việc cao hơn sàn 85%."
        ),
        # Lawful equipment handover receipt (no cash deposit)
        (
            "labor_contract", "employee", "Điều 10",
            "Người lao động ký biên bản bàn giao xác nhận đã nhận máy tính xách tay tài sản Công ty để phục vụ công việc và có trách nhiệm hoàn trả nguyên vẹn thiết bị khi nghỉ việc (không thu tiền đặt cọc).",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Ký biên bản giao nhận tài sản không thu tiền cọc là bình thường."
        ),
        # Lawful 48h/week normal working time (exact statutory limit)
        (
            "labor_contract", "employee", "Điều 5",
            "Thời giờ làm việc bình thường của nhân viên vận hành kho là 08 giờ mỗi ngày, làm việc 06 ngày/tuần từ thứ Hai đến thứ Bảy (tổng cộng 48 giờ/tuần).",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: 8h/ngày và 48h/tuần đúng trần Điều 105 BLLĐ 2019."
        ),
        # Lawful 14 days annual leave for hazardous/heavy work
        (
            "labor_contract", "employee", "Điều 6",
            "Nhân viên làm nghề nặng nhọc, độc hại theo danh mục quy định được hưởng 14 ngày nghỉ hằng năm nguyên lương.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đúng mức 14 ngày phép cho công việc nặng nhọc, độc hại (Điều 113)."
        ),
        # Lawful termination when employee reaches retirement age
        (
            "labor_contract", "employee", "Điều 9",
            "Công ty có quyền đơn phương chấm dứt hợp đồng lao động khi Người lao động đủ tuổi nghỉ hưu theo quy định của Bộ luật Lao động, trừ trường hợp có thỏa thuận khác.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Đúng căn cứ đơn phương chấm dứt tại điểm đ khoản 1 Điều 36 BLLĐ 2019."
        ),
        # Lawful 30-day payment term (Net 30) in service contract
        (
            "service_contract", "freelancer", "Điều 5",
            "Bên A thanh toán cho Bên B trong vòng 30 ngày kể từ ngày nhận được hóa đơn hợp lệ và biên bản nghiệm thu bàn giao sản phẩm.",
            "SAFE", "LOW", [], True, "safe_trap",
            "Mẫu gài hợp lệ: Thanh toán Net 30 ngày là thông lệ thương mại tiêu chuẩn, hợp lý."
        ),
    ]

    samples.extend(direct_illegal)
    samples.extend(colloquial_illegal)
    samples.extend(unfavorable_samples)
    samples.extend(standard_safe)
    samples.extend(safe_traps)
    return samples


def generate_dataset(output_path: Path = OUTPUT_PATH) -> list[dict[str, Any]]:
    raw = build_raw_samples()
    dataset = [
        _make_sample(idx, *row)
        for idx, row in enumerate(raw, start=1)
    ]

    validate_dataset(dataset)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(dataset, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return dataset


def validate_dataset(dataset: list[dict[str, Any]]) -> None:
    assert len(dataset) == 200, f"Expected 200 samples, got {len(dataset)}"

    for i, item in enumerate(dataset, start=1):
        assert set(item.keys()) == REQUIRED_KEYS, f"Sample {i} missing/extra keys: {item.keys()}"
        assert item["id"] == f"S{i:03d}", f"Unexpected id {item['id']}"
        assert item["contract_type"] in {"labor_contract", "service_contract"}
        assert item["user_role"] in {"employee", "freelancer", "employer"}
        assert item["ground_truth_label"] in {"ILLEGAL", "UNFAVORABLE", "SAFE"}
        assert item["ground_truth_severity"] in {"LOW", "MEDIUM", "HIGH"}
        assert isinstance(item["expected_citations"], list)
        assert isinstance(item["is_trap"], bool)
        assert item["trap_type"] in {"colloquial_illegal", "safe_trap", "none"}

    labels = Counter(item["ground_truth_label"] for item in dataset)
    assert labels["ILLEGAL"] == 70, f"Expected 70 ILLEGAL, got {labels['ILLEGAL']}"
    assert labels["UNFAVORABLE"] == 50, f"Expected 50 UNFAVORABLE, got {labels['UNFAVORABLE']}"
    assert labels["SAFE"] == 80, f"Expected 80 SAFE, got {labels['SAFE']}"

    colloquial_traps = sum(
        1 for item in dataset
        if item["ground_truth_label"] == "ILLEGAL"
        and item["is_trap"]
        and item["trap_type"] == "colloquial_illegal"
    )
    safe_traps = sum(
        1 for item in dataset
        if item["ground_truth_label"] == "SAFE"
        and item["is_trap"]
        and item["trap_type"] == "safe_trap"
    )
    assert colloquial_traps >= 25, f"Expected >= 25 colloquial_illegal traps, got {colloquial_traps}"
    assert safe_traps >= 25, f"Expected >= 25 safe_trap samples, got {safe_traps}"

    texts = [item["clause_text"] for item in dataset]
    assert len(set(texts)) == 200, f"Found duplicate clause_text! Unique={len(set(texts))}"


if __name__ == "__main__":
    data = generate_dataset()
    labels = Counter(d["ground_truth_label"] for d in data)
    traps = Counter(d["trap_type"] for d in data)
    print(f"Generated {len(data)} samples -> {OUTPUT_PATH}")
    print(f"Labels: {dict(labels)}")
    print(f"Traps: {dict(traps)}")
