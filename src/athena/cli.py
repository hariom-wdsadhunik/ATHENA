"""Command Line Interface (CLI) for ATHENA v2.

Provides CLI commands to validate configurations and execute quantitative research experiments.
"""

import sys
from pathlib import Path

import typer

from athena import __version__
from athena.config import ExperimentConfig
from athena.core.exceptions import AthenaError
from athena.core.logging import configure_logging, get_logger
from athena.core.runner import PipelineRunner

app = typer.Typer(
    name="athena",
    help="ATHENA v2 — Quantitative Research Laboratory CLI",
    add_completion=False,
)
logger = get_logger("athena.cli")


@app.command(name="version")
def version_command() -> None:
    """Print ATHENA v2 system version."""
    typer.echo(f"ATHENA v2 Quantitative Research Laboratory (v{__version__})")


@app.command(name="validate-config")
def validate_config_command(
    config: Path = typer.Option(..., "--config", "-c", help="Path to YAML experiment configuration file."),
) -> None:
    """Validate a YAML experiment configuration file against ATHENA schema."""
    configure_logging()
    try:
        exp_config = ExperimentConfig.from_yaml(config)
        typer.secho(f"OK: Configuration '{config}' is valid. Experiment ID: {exp_config.experiment_id}", fg=typer.colors.GREEN)
    except AthenaError as err:
        typer.secho(f"ERROR: Configuration validation failed: {err}", fg=typer.colors.RED, err=True)
        sys.exit(1)


@app.command(name="run")
def run_command(
    config: Path = typer.Option(..., "--config", "-c", help="Path to YAML experiment configuration file."),
    output_dir: Path = typer.Option(Path("artifacts"), "--output-dir", "-o", help="Base directory for output research artifacts."),
) -> None:
    """Execute end-to-end quantitative research experiment lifecycle."""
    configure_logging()
    try:
        runner = PipelineRunner()
        result = runner.execute_experiment(config_path=config, output_dir=output_dir)
        typer.secho(f"\nSUCCESS: Experiment '{result['experiment_id']}' completed successfully!", fg=typer.colors.GREEN, bold=True)
        typer.echo(f"  Artifact Directory: {result['artifact_dir']}")
        typer.echo(f"  SHA-256 Checksum:  {result['sha256']}")
    except AthenaError as err:
        typer.secho(f"\nERROR: Experiment execution failed: {err}", fg=typer.colors.RED, err=True)
        sys.exit(1)


def main() -> None:
    """CLI entry point."""
    app()


if __name__ == "__main__":
    main()
