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


def main() -> None:
    app()


if __name__ == "__main__":
    main()

