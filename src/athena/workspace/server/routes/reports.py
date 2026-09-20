"""Report and Tearsheet REST endpoints for ATHENA Workspace (ENG-16)."""

import re
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse

from athena.workspace.server.dependencies import get_workspace_context

ID_REGEX = re.compile(r"^[A-Za-z0-9_-]+$")
CSP_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none';"
}

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


@router.get("/tearsheet/{experiment_id}", response_class=HTMLResponse)
def get_tearsheet_html(experiment_id: str) -> HTMLResponse:
    """Serve pre-generated standalone HTML tearsheet for an experiment."""
    if not ID_REGEX.match(experiment_id):
        raise HTTPException(status_code=400, detail="Invalid experiment ID format.")

    ctx = get_workspace_context()
    record = ctx.catalog.get(experiment_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")

    tearsheet_path = ctx.root_dir / "artifacts" / experiment_id / "tearsheet.html"
    if tearsheet_path.exists():
        return HTMLResponse(content=tearsheet_path.read_text(encoding="utf-8"), headers=CSP_HEADERS)

    html_content = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>ATHENA Tearsheet - {experiment_id}</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #0f172a; color: #f8fafc; padding: 2rem; }}
h1 {{ color: #38bdf8; border-bottom: 2px solid #334155; padding-bottom: 0.5rem; }}
.metric-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-top: 1.5rem; }}
.card {{ background: #1e293b; padding: 1.25rem; border-radius: 8px; border: 1px solid #334155; }}
.val {{ font-size: 1.5rem; font-weight: bold; color: #38bdf8; margin-top: 0.5rem; }}
</style>
</head>
<body>
<h1>ATHENA Research Tearsheet - {experiment_id}</h1>
<p>Symbol: {record.symbol} | Strategy: {record.strategy_name} | Method: {record.validation_method}</p>
<div class="metric-grid">
"""
    for k, v in record.metrics.items():
        val_str = f"{v:.4f}" if isinstance(v, float) else str(v)
        html_content += f'<div class="card"><div>{k.replace("_", " ").title()}</div><div class="val">{val_str}</div></div>'
    html_content += "</div></body></html>"

    return HTMLResponse(content=html_content, headers=CSP_HEADERS)


@router.get("/markdown/{experiment_id}", response_class=PlainTextResponse)
def get_markdown_report(experiment_id: str) -> str:
    """Serve pre-generated Markdown research report for an experiment."""
    if not ID_REGEX.match(experiment_id):
        raise HTTPException(status_code=400, detail="Invalid experiment ID format.")

    ctx = get_workspace_context()
    record = ctx.catalog.get(experiment_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")

    report_path = ctx.root_dir / "artifacts" / experiment_id / "report.md"
    if report_path.exists():
        return report_path.read_text(encoding="utf-8")

    md = f"""# ATHENA Executive Research Report: {experiment_id}

- **Dataset / Symbol**: {record.symbol}
- **Strategy**: {record.strategy_name}
- **Validation Method**: {record.validation_method}
- **Git Commit**: `{record.git_commit_hash}`

## Performance Metrics

| Metric | Value |
|:---|:---:|
"""
    for k, v in record.metrics.items():
        md += f"| {k} | {v} |\n"

    return md


@router.get("/metrics/{experiment_id}")
def get_experiment_metrics(experiment_id: str) -> dict[str, Any]:
    """Retrieve structured metrics dictionary for an experiment."""
    if not ID_REGEX.match(experiment_id):
        raise HTTPException(status_code=400, detail="Invalid experiment ID format.")

    ctx = get_workspace_context()
    record = ctx.catalog.get(experiment_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")
    return {
        "experiment_id": experiment_id,
        "metrics": record.metrics,
        "tags": record.tags,
        "params": record.strategy_params,
    }


@router.get("/sweeps/{sweep_id}", response_class=HTMLResponse)
def get_sweep_tearsheet_html(sweep_id: str) -> HTMLResponse:
    """Serve pre-generated standalone HTML tearsheet for a multi-experiment sweep."""
    if not ID_REGEX.match(sweep_id):
        raise HTTPException(status_code=400, detail="Invalid sweep ID format.")

    ctx = get_workspace_context()
    tearsheet_path = ctx.root_dir / "artifacts" / "sweeps" / sweep_id / "sweep_tearsheet.html"
    if not tearsheet_path.exists():
        raise HTTPException(status_code=404, detail=f"Sweep tearsheet for '{sweep_id}' not found.")

    return HTMLResponse(content=tearsheet_path.read_text(encoding="utf-8"), headers=CSP_HEADERS)


@router.get("/sweeps/{sweep_id}/markdown", response_class=PlainTextResponse)
def get_sweep_markdown_report(sweep_id: str) -> str:
    """Serve pre-generated Markdown research report for a multi-experiment sweep."""
    if not ID_REGEX.match(sweep_id):
        raise HTTPException(status_code=400, detail="Invalid sweep ID format.")

    ctx = get_workspace_context()
    report_path = ctx.root_dir / "artifacts" / "sweeps" / sweep_id / "sweep_report.md"
    if not report_path.exists():
        raise HTTPException(status_code=404, detail=f"Sweep markdown report for '{sweep_id}' not found.")

    return report_path.read_text(encoding="utf-8")
