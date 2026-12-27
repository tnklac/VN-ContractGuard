"""Shared pytest fixtures and test-only StubLLMProvider for VN-ContractGuard."""

from __future__ import annotations

import json

import pytest

from vn_contractguard.config import Settings
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.mcp_client import MCPClientWrapper


class StubLLMProvider(BaseLLMProvider):
    """Test-only deterministic LLM stub so unit/integration tests run without live API keys."""

    def __init__(self, model_name: str = "stub-llm") -> None:
        self.model_name = model_name
        self.total_calls = 0

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = False,
    ) -> str:
        self.total_calls += 1
        combined = f"{system_prompt}\n{prompt}".lower()

        if "viết lại truy vấn" in combined or "rewrite" in combined:
            return "đơn phương chấm dứt hợp đồng lao động giữ bản chính giấy tờ phạt tiền Điều 17 Điều 35 Điều 127"

        if json_mode:
            clause_part = combined.split("căn cứ pháp lý")[0]
            if "180 ngày" in clause_part and ("giám đốc" in clause_part or "quản lý" in clause_part):
                return json.dumps(
                    {
                        "violation_type": "SAFE",
                        "severity": "LOW",
                        "confidence_score": 0.92,
                        "judge_verdict": "Thử việc 180 ngày hợp pháp với người quản lý doanh nghiệp.",
                        "suggested_redline": "Giữ nguyên nội dung điều khoản.",
                    },
                    ensure_ascii=False,
                )
            if any(k in clause_part for k in ("giữ bằng", "giữ bản chính", "phạt tiền", "90 ngày", "75%", "15%")):
                return json.dumps(
                    {
                        "violation_type": "ILLEGAL",
                        "severity": "HIGH",
                        "confidence_score": 0.92,
                        "judge_verdict": "Điều khoản vi phạm quy định bắt buộc của pháp luật.",
                        "suggested_redline": "Điều chỉnh điều khoản tuân thủ đúng giới hạn pháp luật hiện hành.",
                    },
                    ensure_ascii=False,
                )
            if any(k in clause_part for k in ("120 ngày", "không cạnh tranh", "ngoài giờ")):
                return json.dumps(
                    {
                        "violation_type": "UNFAVORABLE",
                        "severity": "MEDIUM",
                        "confidence_score": 0.85,
                        "judge_verdict": "Điều khoản hợp pháp nhưng bất lợi thương mại.",
                        "suggested_redline": "Cân bằng lại thời hạn thanh toán và nghĩa vụ giữa hai bên.",
                    },
                    ensure_ascii=False,
                )
            return json.dumps(
                {
                    "violation_type": "SAFE",
                    "severity": "LOW",
                    "confidence_score": 0.9,
                    "judge_verdict": "Điều khoản phù hợp quy định pháp luật.",
                    "suggested_redline": "Giữ nguyên nội dung điều khoản.",
                },
                ensure_ascii=False,
            )

        return "Phản hồi kiểm thử từ StubLLMProvider."


@pytest.fixture
def stub_llm_providers(monkeypatch: pytest.MonkeyPatch) -> tuple[StubLLMProvider, StubLLMProvider]:
    """Patch get_llm_providers with deterministic test-only StubLLMProvider instances."""
    pair = (StubLLMProvider("stub-fast"), StubLLMProvider("stub-reasoning"))
    monkeypatch.setattr("vn_contractguard.agents.graph.get_llm_providers", lambda _cfg=None: pair)
    return pair


@pytest.fixture
def test_settings() -> Settings:
    """Return Settings with in_process MCP transport for fast test execution."""
    return Settings(llm_provider="ollama", mcp_transport="in_process")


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
