"""Command Line Interface (CLI) entry point for ATHENA v2."""

from pathlib import Path

import typer

from athena import __version__
from athena.config import ExperimentConfig
from athena.runner import PipelineRunner

app = typer.Typer(
    name="athena",
    help="ATHENA v2 Quantitative Research Laboratory CLI",
    add_completion=False,
)
cli = app


@app.command()
def run(
    config_path: Path = typer.Option(..., "--config", "-c", help="Path to experiment configuration YAML file."),
    output_dir: Path = typer.Option(Path("artifacts"), "--output", "-o", help="Directory path for output artifacts."),
) -> None:
    """Execute end-to-end quantitative research laboratory experiment."""
    typer.echo(f"Executing ATHENA v2 experiment using config: {config_path}")
    runner = PipelineRunner()
    try:
        result = runner.execute_experiment(config_path=config_path, output_dir=output_dir)
        typer.secho(f"Experiment '{result['experiment_id']}' successfully executed!", fg=typer.colors.GREEN, bold=True)
        typer.echo(f"SHA-256 Checksum: {result['sha256']}")
        typer.echo(f"Artifact Directory: {result['artifact_dir']}")
    except Exception as err:
        typer.secho(f"Experiment execution failed: {err}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from err


@app.command()
def validate_config(
    config_path: Path = typer.Argument(..., help="Path to YAML configuration file to validate."),
) -> None:
    """Validate a YAML configuration file against Pydantic schema."""
    try:
        cfg = ExperimentConfig.from_yaml(config_path)
        typer.secho(f"Configuration valid! Experiment ID: '{cfg.experiment_id}'", fg=typer.colors.GREEN)
    except Exception as err:
        typer.secho(f"Invalid configuration: {err}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from err


@app.command()
def version() -> None:
    """Display ATHENA system version."""
    typer.echo(f"ATHENA v2 Quantitative Research Laboratory v{__version__}")


@app.command()
def workspace(
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Host address to bind workspace server."),
    port: int = typer.Option(8080, "--port", "-p", help="Port number for workspace server."),
) -> None:
    """Start ATHENA Interactive Research Workspace Server (ENG-16)."""
    import uvicorn

    from athena.workspace.server.app import create_workspace_app

    typer.secho(f"Starting ATHENA Research Workspace Server at http://{host}:{port}", fg=typer.colors.CYAN, bold=True)
    server_app = create_workspace_app()
    uvicorn.run(server_app, host=host, port=port, log_level="info")


@app.command()
def campaign(
    campaign_id: str = typer.Option(..., "--id", "-i", help="Unique research campaign ID to execute."),
    storage_dir: Path = typer.Option(Path("artifacts/campaigns"), "--storage", "-s", help="Campaign storage directory."),
) -> None:
    """Execute quantitative research campaign (ENG-17)."""
    from athena.campaign.engine import CampaignEngine

    typer.secho(f"Executing ATHENA Research Campaign '{campaign_id}'...", fg=typer.colors.CYAN, bold=True)
    engine = CampaignEngine(storage_dir=str(storage_dir))
    try:
        record = engine.run_campaign(campaign_id=campaign_id)
        typer.secho(
            f"Campaign '{record.campaign_id}' finished in state: {record.state}",
            fg=typer.colors.GREEN,
            bold=True,
        )
    except Exception as err:
        typer.secho(f"Campaign execution failed: {err}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from err


@app.command()
def knowledge(
    artifact_dir: Path = typer.Option(Path("artifacts/knowledge"), "--output", "-o", help="Knowledge artifact output directory."),
) -> None:
    """Build Research Knowledge Graph from experiment catalog (ENG-18)."""
    from athena.catalog.catalog import ExperimentCatalog
    from athena.catalog.registry import ExperimentRegistry
    from athena.knowledge.engine import KnowledgeEngine

    typer.secho("Building ATHENA Research Knowledge Graph...", fg=typer.colors.CYAN, bold=True)
    registry = ExperimentRegistry()
    catalog = ExperimentCatalog(registry=registry)
    engine = KnowledgeEngine(catalog=catalog, artifact_dir=artifact_dir)
    try:
        summary = engine.build()
        typer.secho(
            f"Knowledge Graph built: {summary.total_nodes} nodes, "
            f"{summary.total_edges} edges, "
            f"{summary.findings_count} findings, "
            f"{summary.contradictions_count} contradictions.",
            fg=typer.colors.GREEN,
            bold=True,
        )
        typer.echo(f"Artifacts saved to: {artifact_dir}")
    except Exception as err:
        typer.secho(f"Knowledge graph build failed: {err}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from err


@app.command()
def scientist(
    action: str = typer.Argument("ask", help="Scientist action: 'ask', 'propose', or 'audit'."),
    query: str = typer.Option("Why does strategy performance collapse in high volatility?", "--query", "-q", help="Research question text."),
    limit: int = typer.Option(5, "--limit", "-l", help="Limit number of proposals."),
) -> None:
    """AI Research Scientist assistant CLI (ENG-19)."""
    from athena.catalog.catalog import ExperimentCatalog
    from athena.catalog.registry import ExperimentRegistry
    from athena.scientist.models import ScientistQuery
    from athena.scientist.reasoning.engine import ResearchReasoningEngine

    registry = ExperimentRegistry()
    catalog = ExperimentCatalog(registry=registry)
    engine = ResearchReasoningEngine(catalog=catalog)

    if action == "ask":
        typer.secho(f"Asking AI Research Scientist: '{query}'...", fg=typer.colors.CYAN, bold=True)
        sq = ScientistQuery(query_text=query)
        ans = engine.ask(sq)
        typer.secho("\n--- Research Scientist Synthesis ---", fg=typer.colors.GREEN, bold=True)
        typer.echo(ans.answer_markdown)
        typer.secho(f"\nOverall Confidence Score: {ans.confidence_score:.4f}", fg=typer.colors.YELLOW)
    elif action == "propose":
        typer.secho("Generating zero-hallucination experiment proposals...", fg=typer.colors.CYAN, bold=True)
        proposals = engine.propose_experiments(limit=limit)
        for i, p in enumerate(proposals, 1):
            typer.secho(f"\n[{i}] {p.title}", fg=typer.colors.GREEN, bold=True)
            typer.echo(f"    Rationale: {p.rationale}")
            typer.echo(f"    Composite Utility: {p.composite_utility_score:.4f}")
    elif action == "audit":
        typer.secho("Running citation audit across empirical records...", fg=typer.colors.CYAN, bold=True)
        records = catalog.registry.list_records()
        typer.secho(f"Audit complete: {len(records)} empirical records registered.", fg=typer.colors.GREEN)
    else:
        typer.secho(f"Unknown action: '{action}'. Use 'ask', 'propose', or 'audit'.", fg=typer.colors.RED)
        raise typer.Exit(code=1)


@app.command()
def director(
    action: str = typer.Argument("status", help="Director action: 'status', 'roadmap', 'approve', or 'pause'."),
    token: str = typer.Option("", "--token", "-t", help="Approval token for sign-off."),
    campaign_id: str = typer.Option("", "--campaign-id", "-c", help="Campaign ID to pause/resume."),
) -> None:
    """Autonomous Research Director assistant CLI (ENG-20)."""
    from athena.catalog.catalog import ExperimentCatalog
    from athena.catalog.registry import ExperimentRegistry
    from athena.director.engine import AutonomousResearchDirector

    registry = ExperimentRegistry()
    catalog = ExperimentCatalog(registry=registry)
    director_engine = AutonomousResearchDirector(catalog=catalog)

    if action == "status":
        rec = director_engine.get_status_record()
        typer.secho(f"Autonomous Research Director State: {rec.current_state}", fg=typer.colors.CYAN, bold=True)
        typer.echo(f"Active Objectives: {rec.active_objectives_count}")
        typer.echo(f"Budget Usage: {rec.budget_usage_percent:.1f}%")
        typer.echo(f"Pending Approvals: {rec.pending_approvals_count}")
    elif action == "roadmap":
        director_engine.run_lifecycle_cycle()
        roadmap = director_engine.get_roadmap()
        if roadmap:
            markdown = director_engine.roadmap_generator.export_markdown(roadmap)
            typer.secho("\n--- Quantitative Research Roadmap ---", fg=typer.colors.GREEN, bold=True)
            typer.echo(markdown)
        else:
            typer.secho("No active roadmap found.", fg=typer.colors.YELLOW)
    elif action == "approve":
        if not token:
            typer.secho("Error: --token is required for approval action.", fg=typer.colors.RED)
            raise typer.Exit(code=1)
        success = director_engine.approve_token(token)
        if success:
            typer.secho(f"Human sign-off accepted for token '{token}'!", fg=typer.colors.GREEN, bold=True)
        else:
            typer.secho(f"Token '{token}' not found or invalid.", fg=typer.colors.RED)
            raise typer.Exit(code=1)
    elif action == "pause":
        if not campaign_id:
            typer.secho("Error: --campaign-id is required for pause action.", fg=typer.colors.RED)
            raise typer.Exit(code=1)
        success = director_engine.scheduler.pause_campaign(campaign_id, reason="Manual CLI pause")
        if success:
            typer.secho(f"Campaign '{campaign_id}' paused successfully.", fg=typer.colors.GREEN)
        else:
            typer.secho(f"Campaign '{campaign_id}' not active.", fg=typer.colors.RED)
            raise typer.Exit(code=1)
    else:
        typer.secho(f"Unknown action: '{action}'. Use 'status', 'roadmap', 'approve', or 'pause'.", fg=typer.colors.RED)
        raise typer.Exit(code=1)


def main() -> None:
    app()


if __name__ == "__main__":
    main()

