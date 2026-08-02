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


def main() -> None:
    app()


if __name__ == "__main__":
    main()
