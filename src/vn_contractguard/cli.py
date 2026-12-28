"""Typer + Rich CLI for VN-ContractGuard."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from vn_contractguard.agents.specialists import PipelineMode
from vn_contractguard.mcp_client import MCPClientWrapper
from vn_contractguard.models import ContractType, UserRole
from vn_contractguard.pipeline import ContractGuardPipeline

app = typer.Typer(
    name="vn-contractguard",
    help="VN-ContractGuard: Multi-Agent Vietnamese Contract Risk Review CLI.",
    no_args_is_help=True,
)
console = Console()


@app.command("audit")
def audit_cmd(
    file: Annotated[
        Path,
        typer.Argument(..., exists=True, readable=True, help="Path to contract file (.txt, .md, .pdf, .docx)."),
    ],
    role: Annotated[
        UserRole,
        typer.Option("--role", help="User role: employee | freelancer | employer."),
    ] = "employee",
    contract_type: Annotated[
        ContractType,
        typer.Option("--contract-type", help="labor_contract | service_contract | auto."),
    ] = "auto",
    mode: Annotated[
        PipelineMode,
        typer.Option("--mode", help="zero_shot | simple_rag | agentic_rag | full."),
    ] = "full",
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Optional output path (.md or .json)."),
    ] = None,
) -> None:
    """Audit a Vietnamese contract file and print risk summary + findings."""

    async def _run():
        async with ContractGuardPipeline() as pipeline:
            report = await pipeline.audit_file(
                file_path=file,
                user_role=role,
                contract_type=contract_type,
                mode=mode,
            )
            if output is not None:
                fmt = "json" if output.suffix.lower() == ".json" else "markdown"
                await pipeline.mcp_client.call_tool(
                    "export_review_report",
                    {
                        "report_json": report.model_dump_json(),
                        "output_path": str(output),
                        "fmt": fmt,
                    },
                )
            return report

    report = asyncio.run(_run())

    risk_color = {"HIGH": "red", "MEDIUM": "yellow", "LOW": "green"}.get(report.overall_risk, "white")
    console.print(
        Panel.fit(
            f"[bold]Contract Type:[/bold] {report.contract_type}  |  "
            f"[bold]Role:[/bold] {report.user_role}  |  "
            f"[bold]Safety Score:[/bold] [{risk_color}]{report.safety_score}/100[/{risk_color}]  |  "
            f"[bold]Risk:[/bold] [{risk_color}]{report.overall_risk}[/{risk_color}]\n"
            f"ILLEGAL: [red]{report.illegal_count}[/red]  |  "
            f"UNFAVORABLE: [yellow]{report.unfavorable_count}[/yellow]  |  "
            f"SAFE: [green]{report.safe_count}[/green]  |  "
            f"PII Masked: {report.pii_masked_count}",
            title="VN-ContractGuard Audit Summary",
        )
    )

    table = Table(title="Clause Findings", show_lines=True)
    table.add_column("Clause", style="cyan", no_wrap=True)
    table.add_column("Verdict", style="bold", no_wrap=True)
    table.add_column("Severity", no_wrap=True)
    table.add_column("Citations")
    table.add_column("Suggested Redline")

    for f in report.findings:
        v_color = {"ILLEGAL": "red", "UNFAVORABLE": "yellow", "SAFE": "green"}.get(f.violation_type, "white")
        cites = ", ".join(c.citation_key for c in f.legal_citations) or "-"
        table.add_row(
            f.clause_id,
            f"[{v_color}]{f.violation_type}[/{v_color}]",
            f.severity,
            cites,
            f.suggested_redline[:140],
        )
    console.print(table)

    if output is not None:
        console.print(f"[green]Report exported to:[/green] {output}")


@app.command("mcp-info")
def mcp_info_cmd() -> None:
    """Inspect MCP server Tools, Resources, and Prompts."""

    async def _inspect():
        async with MCPClientWrapper() as client:
            tools = await client.list_tools()
            resources = await client.list_resources()
            prompts = await client.list_prompts()
        return tools, resources, prompts

    tools, resources, prompts = asyncio.run(_inspect())

    t_table = Table(title="MCP Tools")
    t_table.add_column("Name", style="cyan")
    t_table.add_column("Description")
    for t in tools:
        t_table.add_row(t["name"], t["description"])
    console.print(t_table)

    r_table = Table(title="MCP Resources & Prompts")
    r_table.add_column("Type", style="magenta")
    r_table.add_column("URI / Name", style="cyan")
    for r in resources:
        r_table.add_row("Resource", r["uri"])
    for p in prompts:
        r_table.add_row("Prompt", p["name"])
    console.print(r_table)


@app.command("serve")
def serve_cmd(
    host: Annotated[str, typer.Option("--host", help="Bind host address.")] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port", help="Bind port.")] = 8000,
    reload: Annotated[bool, typer.Option("--reload", help="Enable auto-reload for development.")] = False,
) -> None:
    """Start the FastAPI backend (and compiled React + Vite UI if built)."""
    import uvicorn

    console.print(f"[green]Starting VN-ContractGuard API + Web UI on http://{host}:{port}[/green]")
    uvicorn.run("vn_contractguard.api:app", host=host, port=port, reload=reload)


if __name__ == "__main__":
    app()
