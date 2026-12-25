"""MCP client wrapper supporting both fast in_process calls and real stdio subprocess transport."""

from __future__ import annotations

import json
import sys
from contextlib import AsyncExitStack
from types import TracebackType
from typing import Any, Literal, Self

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

try:
    from mcp.shared.exceptions import MCPError
except ImportError:  # pragma: no cover - fallback for mcp 1.x
    from mcp.shared.exceptions import McpError as MCPError

from vn_contractguard.config import Settings
from vn_contractguard.mcp_server.server import (
    check_labor_rules,
    checklist_labor_contract,
    checklist_service_contract,
    export_review_report,
    prompt_clause_audit,
    search_law_db,
    template_redline_clauses,
    web_search_legal_update,
)
from vn_contractguard.mcp_server.server import (
    mcp as fastmcp_server,
)


class MCPClientWrapper:
    """Unified MCP client supporting in_process and stdio transports with call metrics."""

    def __init__(
        self,
        transport: Literal["in_process", "stdio"] = "in_process",
        settings: Settings | None = None,
    ) -> None:
        self.transport = transport
        self.settings = settings
        self.mcp_calls_total: int = 0
        self.mcp_calls_success: int = 0
        self._exit_stack: AsyncExitStack | None = None
        self._session: ClientSession | None = None

        self._in_process_tools = {
            "search_law_db": search_law_db,
            "web_search_legal_update": web_search_legal_update,
            "check_labor_rules": check_labor_rules,
            "export_review_report": export_review_report,
        }
        self._in_process_resources = {
            "law://checklists/labor_contract": checklist_labor_contract,
            "law://checklists/service_contract": checklist_service_contract,
            "law://templates/redline_clauses": template_redline_clauses,
        }
        self._in_process_prompts = {
            "prompt_clause_audit": prompt_clause_audit,
        }

    async def __aenter__(self) -> Self:
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def connect(self) -> None:
        """Open stdio subprocess session if transport == 'stdio'."""
        if self.transport != "stdio" or self._session is not None:
            return

        self._exit_stack = AsyncExitStack()
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "vn_contractguard.mcp_server.server"],
        )
        read_stream, write_stream = await self._exit_stack.enter_async_context(
            stdio_client(params)
        )
        self._session = await self._exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )
        await self._session.initialize()

    async def close(self) -> None:
        """Close stdio session if open."""
        if self._exit_stack is not None:
            await self._exit_stack.aclose()
            self._exit_stack = None
            self._session = None

    async def list_tools(self) -> list[dict[str, Any]]:
        """List available MCP tools."""
        if self.transport == "stdio":
            await self.connect()
            assert self._session is not None
            res = await self._session.list_tools()
            return [{"name": t.name, "description": t.description or ""} for t in res.tools]

        tools = await fastmcp_server.list_tools()
        return [{"name": t.name, "description": t.description or ""} for t in tools]

    async def list_resources(self) -> list[dict[str, Any]]:
        """List available MCP resources."""
        if self.transport == "stdio":
            await self.connect()
            assert self._session is not None
            res = await self._session.list_resources()
            return [{"uri": str(r.uri), "name": r.name or ""} for r in res.resources]

        resources = await fastmcp_server.list_resources()
        return [{"uri": str(r.uri), "name": r.name or ""} for r in resources]

    async def list_prompts(self) -> list[dict[str, Any]]:
        """List available MCP prompts."""
        if self.transport == "stdio":
            await self.connect()
            assert self._session is not None
            res = await self._session.list_prompts()
            return [{"name": p.name, "description": p.description or ""} for p in res.prompts]

        prompts = await fastmcp_server.list_prompts()
        return [{"name": p.name, "description": p.description or ""} for p in prompts]

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Invoke an MCP tool and update call metrics."""
        args = arguments or {}
        self.mcp_calls_total += 1
        try:
            if self.transport == "stdio":
                await self.connect()
                assert self._session is not None
                result = await self._session.call_tool(name, args)
                text_parts = [
                    getattr(block, "text", "")
                    for block in result.content
                    if hasattr(block, "text")
                ]
                joined = "\n".join(text_parts).strip()
                parsed = json.loads(joined) if joined else {}
                self.mcp_calls_success += 1
                return parsed

            fn = self._in_process_tools.get(name)
            if fn is None:
                raise KeyError(f"Unknown MCP tool: {name}")
            result = fn(**args)
            self.mcp_calls_success += 1
            return result
        except (
            KeyError,
            TypeError,
            ValueError,
            json.JSONDecodeError,
            OSError,
            RuntimeError,
            MCPError,
        ) as exc:
            return {"error": str(exc), "tool": name}

    async def read_resource(self, uri: str) -> str:
        """Read an MCP resource by URI."""
        self.mcp_calls_total += 1
        try:
            if self.transport == "stdio":
                await self.connect()
                assert self._session is not None
                res = await self._session.read_resource(uri)
                parts = [
                    getattr(c, "text", "")
                    for c in res.contents
                    if hasattr(c, "text")
                ]
                self.mcp_calls_success += 1
                return "\n".join(parts)

            fn = self._in_process_resources.get(uri)
            if fn is None:
                raise KeyError(f"Unknown MCP resource: {uri}")
            text = fn()
            self.mcp_calls_success += 1
            return text
        except (KeyError, TypeError, ValueError, OSError, RuntimeError, MCPError) as exc:
            return json.dumps({"error": str(exc), "uri": uri}, ensure_ascii=False)

    async def get_prompt(
        self,
        name: str,
        arguments: dict[str, str] | None = None,
    ) -> str:
        """Render an MCP prompt."""
        args = arguments or {}
        if self.transport == "stdio":
            await self.connect()
            assert self._session is not None
            res = await self._session.get_prompt(name, args)
            return "\n".join(
                getattr(m.content, "text", str(m.content)) for m in res.messages
            )

        fn = self._in_process_prompts.get(name)
        if fn is None:
            raise KeyError(f"Unknown MCP prompt: {name}")
        return fn(**args)
