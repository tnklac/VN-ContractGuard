"""VN-ContractGuard MCP Server package."""

from vn_contractguard.mcp_server.law_store import LawStore
from vn_contractguard.mcp_server.rules import check_labor_rules, extract_and_check_clause
from vn_contractguard.mcp_server.server import mcp

__all__ = [
    "LawStore",
    "check_labor_rules",
    "extract_and_check_clause",
    "mcp",
]
