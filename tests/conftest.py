"""Shared pytest fixtures for VN-ContractGuard test suite."""

from __future__ import annotations

import pytest

from vn_contractguard.config import Settings
from vn_contractguard.mcp_client import MCPClientWrapper


@pytest.fixture
def offline_settings() -> Settings:
    """Return Settings configured for deterministic offline heuristic mode."""
    return Settings(llm_provider="heuristic", mcp_transport="in_process")


@pytest.fixture
def sample_labor_contract_text() -> str:
    return (
        "HỢP ĐỒNG LAO ĐỘNG\n"
        "Ông Nguyễn Văn A, CCCD số 079099001234, SĐT 0901234567, email a.nguyen@example.com, "
        "STK 19031234567890.\n\n"
        "Điều 1. Công việc và địa điểm làm việc\n"
        "Người lao động làm việc tại vị trí Kỹ sư phần mềm (trình độ Đại học).\n\n"
        "Điều 2. Thời gian thử việc và tiền lương\n"
        "Thời gian thử việc là 90 ngày với mức lương 75% mức lương chính thức 20.000.000 đồng.\n\n"
        "Điều 3. Bảo mật và chấm dứt\n"
        "Công ty có quyền phạt tiền 500.000 đồng nếu đi làm muộn và giữ bản chính bằng đại học.\n"
    )


@pytest.fixture
def sample_service_contract_text() -> str:
    return (
        "HỢP ĐỒNG DỊCH VỤ B2B\n"
        "Giữa Công ty X và Freelancer Trần Thị B.\n\n"
        "Điều 1. Phạm vi dịch vụ\n"
        "Bên B thiết kế hệ thống web thương mại điện tử và bàn giao sản phẩm theo nghiệm thu.\n\n"
        "Điều 2. Thù lao và thanh toán\n"
        "Bên A thanh toán trong vòng 120 ngày kể từ ngày nhận hóa đơn GTGT.\n\n"
        "Điều 3. Phạt vi phạm hợp đồng thương mại\n"
        "Nếu Bên B chậm tiến độ sẽ bị phạt 15% giá trị phần nghĩa vụ bị vi phạm.\n"
    )


@pytest.fixture
def mcp_client() -> MCPClientWrapper:
    """Fast in-process MCPClientWrapper fixture."""
    return MCPClientWrapper(transport="in_process")
