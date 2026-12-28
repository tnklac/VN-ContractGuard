"""MCP client: every tool, resource and prompt goes to the MCP server process over stdio."""

from __future__ import annotations

import json
import sys
from contextlib import AsyncExitStack
from types import TracebackType
from typing import Any, Self

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import CONNECTION_CLOSED

try:
    from mcp.shared.exceptions import MCPError
except ImportError:  # pragma: no cover - fallback for mcp 1.x
    from mcp.shared.exceptions import McpError as MCPError

from vn_contractguard.config import Settings


class MCPClientWrapper:
    """MCP client over stdio with call metrics."""

    def __init__(
        self,
        settings: Settings | None = None,
        session: ClientSession | None = None,
    ) -> None:
        """Pass `session` to reuse an open stdio session; its owner is the one that closes it."""
        self.settings = settings
        self.mcp_calls_total: int = 0
        self.mcp_calls_success: int = 0
        self._exit_stack: AsyncExitStack | None = None
        self._session = session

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
        """Start the MCP server process and open a session."""
        if self._session is not None:
            return

        self._exit_stack = AsyncExitStack()
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "vn_contractguard.mcp_server.server"],
            env={"TAVILY_API_KEY": self.settings.tavily_api_key} if self.settings else None,
        )
        read_stream, write_stream = await self._exit_stack.enter_async_context(
            stdio_client(params)
        )
        self._session = await self._exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )
        await self._session.initialize()

    @property
    def session(self) -> ClientSession | None:
        return self._session

    async def close(self) -> None:
        """Close stdio session if open."""
        if self._exit_stack is not None:
            await self._exit_stack.aclose()
            self._exit_stack = None
            self._session = None

    async def list_tools(self) -> list[dict[str, Any]]:
        """List available MCP tools."""
        await self.connect()
        assert self._session is not None
        res = await self._session.list_tools()
        return [{"name": t.name, "description": t.description or ""} for t in res.tools]

    async def list_resources(self) -> list[dict[str, Any]]:
        """List available MCP resources."""
        await self.connect()
        assert self._session is not None
        res = await self._session.list_resources()
        return [{"uri": str(r.uri), "name": r.name or ""} for r in res.resources]

    async def list_prompts(self) -> list[dict[str, Any]]:
        """List available MCP prompts."""
        await self.connect()
        assert self._session is not None
        res = await self._session.list_prompts()
        return [{"name": p.name, "description": p.description or ""} for p in res.prompts]

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Invoke an MCP tool and update call metrics."""
        args = arguments or {}
        self.mcp_calls_total += 1
        try:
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
        except (
            KeyError,
            TypeError,
            ValueError,
            json.JSONDecodeError,
            OSError,
            RuntimeError,
            MCPError,
        ) as exc:
            # A dead server must stop the audit: a report without any legal lookup looks valid but is not
            if isinstance(exc, MCPError) and exc.error.code == CONNECTION_CLOSED:
                raise
            return {"error": str(exc), "tool": name}

    async def read_resource(self, uri: str) -> str:
        """Read an MCP resource by URI."""
        self.mcp_calls_total += 1
        try:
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
        except (KeyError, TypeError, ValueError, OSError, RuntimeError, MCPError) as exc:
            return json.dumps({"error": str(exc), "uri": uri}, ensure_ascii=False)

    async def get_prompt(
        self,
        name: str,
        arguments: dict[str, str] | None = None,
    ) -> str:
        """Render an MCP prompt."""
        args = arguments or {}
        await self.connect()
        assert self._session is not None
        res = await self._session.get_prompt(name, args)
        return "\n".join(
            getattr(m.content, "text", str(m.content)) for m in res.messages
        )
