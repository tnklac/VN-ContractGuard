"""Integration tests for the FastAPI backend (src/vn_contractguard/api.py)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from vn_contractguard.api import app
from vn_contractguard.llm.base import BaseLLMProvider


def test_api_health_and_samples(
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    _ = stub_llm_providers
    client = TestClient(app)

    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "search_law_db" in body["mcp"]["tools"]
    assert "check_labor_rules" in body["mcp"]["tools"]

    samples_res = client.get("/api/sample-contracts")
    assert samples_res.status_code == 200
    samples = samples_res.json()
    assert len(samples) >= 2
    assert all("text" in s and "title" in s for s in samples)


def test_api_audit_text_followup_and_export(
    sample_labor_contract_text: str,
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    _ = stub_llm_providers
    client = TestClient(app)

    audit_res = client.post(
        "/api/audit/text",
        json={
            "text": sample_labor_contract_text,
            "user_role": "employee",
            "contract_type": "auto",
            "mode": "full",
            "provider": "default",
        },
    )
    assert audit_res.status_code == 200
    data = audit_res.json()
    session_id = data["session_id"]
    assert session_id
    assert data["report"]["illegal_count"] >= 1
    assert data["report"]["pii_masked_count"] >= 3

    followup_res = client.post(
        f"/api/sessions/{session_id}/followup",
        json={"question": "Điều khoản nào nguy hiểm nhất?"},
    )
    assert followup_res.status_code == 200
    f_data = followup_res.json()
    assert f_data["answer"]
    assert len(f_data["history"]) == 1

    md_res = client.get(f"/api/sessions/{session_id}/export?fmt=markdown")
    assert md_res.status_code == 200
    assert "VN-ContractGuard" in md_res.text

    json_res = client.get(f"/api/sessions/{session_id}/export?fmt=json")
    assert json_res.status_code == 200
    assert json_res.json()["safety_score"] == data["report"]["safety_score"]


def test_api_audit_file_upload_and_reject_bad_ext(
    sample_labor_contract_text: str,
    stub_llm_providers: tuple[BaseLLMProvider, BaseLLMProvider],
) -> None:
    _ = stub_llm_providers
    client = TestClient(app)

    bad_res = client.post(
        "/api/audit/file",
        files={"file": ("evil.exe", b"binary", "application/octet-stream")},
        data={"user_role": "employee", "contract_type": "auto", "mode": "full", "provider": "default"},
    )
    assert bad_res.status_code == 400

    ok_res = client.post(
        "/api/audit/file",
        files={"file": ("hop_dong.txt", sample_labor_contract_text.encode("utf-8"), "text/plain")},
        data={"user_role": "employee", "contract_type": "auto", "mode": "full", "provider": "default"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["filename"] == "hop_dong.txt"
    assert ok_res.json()["report"]["illegal_count"] >= 1
