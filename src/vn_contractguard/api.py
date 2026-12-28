"""FastAPI backend for VN-ContractGuard React + Vite frontend."""

from __future__ import annotations

import tempfile
import uuid
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from vn_contractguard.agents.specialists import PipelineMode
from vn_contractguard.config import Settings, get_settings
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import AuditReport, ContractType, UserRole
from vn_contractguard.pipeline import ContractGuardPipeline

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_FRONTEND_DIST = _PROJECT_ROOT / "frontend" / "dist"
_MAX_SESSIONS = 50
_ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"}

_SAMPLE_CONTRACTS: list[dict[str, str]] = [
    {
        "id": "labor_trap",
        "title": "Hợp đồng Lao động (Có bẫy trái luật & mẫu gài hợp lệ)",
        "contract_type": "labor_contract",
        "user_role": "employee",
        "text": (
            "HỢP ĐỒNG LAO ĐỘNG\n"
            "Bên A: Công ty TNHH Công Nghệ ABC\n"
            "Bên B: Ông Nguyễn Văn A, CCCD số 079099001234, SĐT 0901234567, "
            "email a.nguyen@example.com, STK 19031234567890.\n\n"
            "Điều 1. Công việc và địa điểm làm việc\n"
            "Người lao động đảm nhận vị trí Kỹ sư phần mềm (trình độ Đại học) tại TP.HCM.\n\n"
            "Điều 2. Thử việc và tiền lương\n"
            "Thời gian thử việc là 90 ngày với mức lương thử việc bằng 75% mức lương chính thức.\n\n"
            "Điều 3. Thời giờ làm việc và làm thêm giờ\n"
            "Thời giờ làm việc bình thường là 8 giờ/ngày, 40 giờ/tuần. "
            "Khi có nhu cầu, làm thêm giờ có sự đồng ý của người lao động và được trả lương "
            "150% ngày thường, 200% ngày nghỉ hằng tuần, 300% ngày lễ theo quy định.\n\n"
            "Điều 4. Kỷ luật lao động và giữ giấy tờ\n"
            "Công ty có quyền phạt tiền 500.000 đồng hoặc trừ thẳng vào lương nếu nhân viên đi làm muộn, "
            "và yêu cầu giữ bản chính bằng đại học trong suốt thời gian làm việc.\n\n"
            "Điều 5. Bảo mật và không cạnh tranh\n"
            "Sau khi nghỉ việc, người lao động không được làm việc cho bất kỳ công ty cùng ngành nào "
            "trong vòng 3 năm trên toàn quốc mà không có khoản trợ cấp tài chính. "
            "Mọi sản phẩm, ý tưởng sáng tạo cá nhân làm ngoài giờ đều thuộc quyền sở hữu trí tuệ của Công ty.\n"
        ),
    },
    {
        "id": "service_freelance",
        "title": "Hợp đồng Dịch vụ Phần mềm / Freelance (B2B)",
        "contract_type": "service_contract",
        "user_role": "freelancer",
        "text": (
            "HỢP ĐỒNG CUNG CẤP DỊCH VỤ PHẦN MỀM\n"
            "Bên sử dụng dịch vụ: Công ty Cổ phần Thương Mại XYZ\n"
            "Bên cung ứng dịch vụ (Freelancer): Trần Minh B, CCCD 079201009876, "
            "SĐT 0987654321, email b.tran@freelance.vn.\n\n"
            "Điều 1. Phạm vi công việc\n"
            "Bên cung ứng thiết kế và lập trình hệ thống quản lý kho theo tài liệu đặc tả đính kèm. "
            "Bên sử dụng dịch vụ có quyền đơn phương thay đổi phạm vi công việc và yêu cầu tính năng "
            "bất cứ lúc nào mà không cần điều chỉnh thù lao.\n\n"
            "Điều 2. Thù lao và thời hạn thanh toán\n"
            "Tổng giá trị hợp đồng là 80.000.000 VNĐ. Bên sử dụng dịch vụ thanh toán trong vòng 120 ngày "
            "kể từ ngày nghiệm thu và chỉ chi trả sau khi khách hàng cuối thanh toán.\n\n"
            "Điều 3. Phạt vi phạm hợp đồng thương mại\n"
            "Nếu Bên cung ứng bàn giao trễ tiến độ, mức phạt vi phạm hợp đồng thương mại là 15% "
            "giá trị phần nghĩa vụ bị vi phạm.\n\n"
            "Điều 4. Bảo mật thông tin (NDA)\n"
            "Hai bên cam kết bảo mật bí mật kinh doanh và thông tin mật trong thời hạn 12 tháng "
            "kể từ ngày chấm dứt hợp đồng.\n"
        ),
    },
]


class AuditTextRequest(BaseModel):
    """Request payload for auditing raw contract text."""

    text: str = Field(..., min_length=5)
    user_role: UserRole = "employee"
    contract_type: ContractType = "auto"
    mode: PipelineMode = "full"
    provider: Literal["default", "heuristic", "gemini", "openai", "ollama"] = "default"


class AuditResponse(BaseModel):
    """Response payload returned after auditing a contract."""

    session_id: str
    filename: str | None = None
    provider_used: str
    fast_model: str
    reasoning_model: str
    masked_text: str
    report: AuditReport


class FollowUpRequest(BaseModel):
    """Follow-up question payload for an existing audit session."""

    question: str = Field(..., min_length=2)


class FollowUpResponse(BaseModel):
    """Follow-up answer + full Q&A history."""

    session_id: str
    answer: str
    history: list[dict[str, str]]


class _SessionRecord:
    def __init__(
        self,
        pipeline: ContractGuardPipeline,
        report: AuditReport,
        masked_text: str,
    ) -> None:
        self.pipeline = pipeline
        self.report = report
        self.masked_text = masked_text


class _SessionStore:
    """Bounded in-memory session store for follow-up Q&A and report export."""

    def __init__(self, max_size: int = _MAX_SESSIONS) -> None:
        self._max_size = max_size
        self._items: OrderedDict[str, _SessionRecord] = OrderedDict()

    def put(self, record: _SessionRecord) -> str:
        session_id = uuid.uuid4().hex[:12]
        self._items[session_id] = record
        self._items.move_to_end(session_id)
        while len(self._items) > self._max_size:
            self._items.popitem(last=False)
        return session_id

    def get(self, session_id: str) -> _SessionRecord | None:
        record = self._items.get(session_id)
        if record is not None:
            self._items.move_to_end(session_id)
        return record


_sessions = _SessionStore()


def _resolve_settings(provider: str) -> Settings:
    cfg = get_settings()
    if provider != "default":
        cfg = cfg.model_copy(update={"llm_provider": provider})
    return cfg


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Keep one MCP server connection open for the lifetime of the app."""
    cfg = get_settings()
    async with MCPClientWrapper(settings=cfg) as client:
        app.state.mcp = client
        yield


def _new_pipeline(cfg: Settings) -> ContractGuardPipeline:
    """Build a pipeline on the shared MCP connection, with its own call counters."""
    shared: MCPClientWrapper = app.state.mcp
    client = MCPClientWrapper(settings=cfg, session=shared.session)
    return ContractGuardPipeline(settings=cfg, mcp_client=client)


app = FastAPI(
    lifespan=_lifespan,
    title="VN-ContractGuard API",
    version="0.1.0",
    description="Multi-Agent Vietnamese Contract Risk Review API (Agentic RAG + Hybrid Debate + MCP)",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    """Return server health, active model tier config, and MCP manifest summary."""
    cfg = get_settings()
    client: MCPClientWrapper = app.state.mcp
    tools = await client.list_tools()
    resources = await client.list_resources()
    prompts = await client.list_prompts()

    return {
        "status": "ok",
        "llm_provider": cfg.llm_provider,
        "fast_model": cfg.fast_model,
        "reasoning_model": cfg.reasoning_model,
        "mcp": {
            "tools": [t["name"] for t in tools],
            "resources": [r["uri"] for r in resources],
            "prompts": [p["name"] for p in prompts],
        },
    }


@app.get("/api/sample-contracts")
async def sample_contracts() -> list[dict[str, str]]:
    """Return built-in Vietnamese sample contracts for quick demo."""
    return _SAMPLE_CONTRACTS


@app.post("/api/audit/text", response_model=AuditResponse)
async def audit_text(req: AuditTextRequest) -> AuditResponse:
    """Audit raw Vietnamese contract text and create a follow-up session."""
    cfg = _resolve_settings(req.provider)
    pipeline = _new_pipeline(cfg)
    try:
        report = await pipeline.audit_text(
            text=req.text,
            user_role=req.user_role,
            contract_type=req.contract_type,
            mode=req.mode,
        )
    except Exception as exc:
        await pipeline.close()
        raise HTTPException(status_code=500, detail=f"Audit failed: {exc}") from exc

    masked_text = pipeline.memory.masked_text
    session_id = _sessions.put(_SessionRecord(pipeline=pipeline, report=report, masked_text=masked_text))
    return AuditResponse(
        session_id=session_id,
        filename=None,
        provider_used=cfg.llm_provider,
        fast_model=pipeline.graph.fast_llm.model_name,
        reasoning_model=pipeline.graph.reasoning_llm.model_name,
        masked_text=masked_text,
        report=report,
    )


@app.post("/api/audit/file", response_model=AuditResponse)
async def audit_file(
    file: Annotated[UploadFile, File()],
    user_role: Annotated[UserRole, Form()] = "employee",
    contract_type: Annotated[ContractType, Form()] = "auto",
    mode: Annotated[PipelineMode, Form()] = "full",
    provider: Annotated[
        Literal["default", "heuristic", "gemini", "openai", "ollama"],
        Form(),
    ] = "default",
) -> AuditResponse:
    """Audit an uploaded .pdf, .docx, .txt, or .md contract file."""
    filename = file.filename or "contract.txt"
    suffix = Path(filename).suffix.lower()
    if suffix not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Định dạng không hỗ trợ: {suffix}. Chỉ chấp nhận {', '.join(sorted(_ALLOWED_EXTENSIONS))}.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="File tải lên bị rỗng.")

    cfg = _resolve_settings(provider)
    pipeline = _new_pipeline(cfg)

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(content)
            tmp_path = Path(tmp.name)
        report = await pipeline.audit_file(
            file_path=tmp_path,
            user_role=user_role,
            contract_type=contract_type,
            mode=mode,
        )
    except Exception as exc:
        await pipeline.close()
        raise HTTPException(status_code=500, detail=f"Không thể phân tích file: {exc}") from exc
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    masked_text = pipeline.memory.masked_text
    session_id = _sessions.put(_SessionRecord(pipeline=pipeline, report=report, masked_text=masked_text))
    return AuditResponse(
        session_id=session_id,
        filename=filename,
        provider_used=cfg.llm_provider,
        fast_model=pipeline.graph.fast_llm.model_name,
        reasoning_model=pipeline.graph.reasoning_llm.model_name,
        masked_text=masked_text,
        report=report,
    )


@app.post("/api/sessions/{session_id}/followup", response_model=FollowUpResponse)
async def followup(session_id: str, req: FollowUpRequest) -> FollowUpResponse:
    """Ask a follow-up question grounded in the session's AuditReport & SessionMemory."""
    record = _sessions.get(session_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Phiên rà soát không tồn tại hoặc đã hết hạn.")

    try:
        answer = await record.pipeline.ask_followup(req.question)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Follow-up failed: {exc}") from exc

    return FollowUpResponse(
        session_id=session_id,
        answer=answer,
        history=list(record.pipeline.memory.history),
    )


@app.get("/api/sessions/{session_id}/export")
async def export_report(
    session_id: str,
    fmt: Annotated[Literal["markdown", "json"], Query()] = "markdown",
) -> PlainTextResponse:
    """Export the session's AuditReport as downloadable Markdown or JSON."""
    record = _sessions.get(session_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Phiên rà soát không tồn tại hoặc đã hết hạn.")

    if fmt == "json":
        return PlainTextResponse(
            content=record.report.model_dump_json(indent=2),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="audit_{session_id}.json"'},
        )

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".md") as tmp:
            tmp_path = Path(tmp.name)
        await record.pipeline.mcp_client.call_tool(
            "export_review_report",
            {
                "report_json": record.report.model_dump_json(),
                "output_path": str(tmp_path),
                "fmt": "markdown",
            },
        )
        md = tmp_path.read_text(encoding="utf-8")
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="audit_{session_id}.md"'},
    )


# Serve compiled React + Vite SPA when frontend/dist exists
if _FRONTEND_DIST.exists():
    assets_dir = _FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        candidate = _FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))
