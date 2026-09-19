"""Command Line Interface (CLI) for ATHENA Multi-Experiment Orchestrator (ENG-11)."""

from pathlib import Path

import typer

from athena.orchestration.engine import MultiExperimentOrchestrator
from athena.orchestration.models import SweepConfig

app = typer.Typer(
    name="sweep",
    help="ATHENA Multi-Experiment Sweep Orchestrator CLI",
    add_completion=False,
)


@app.callback(invoke_without_command=True)
def sweep_main(
    ctx: typer.Context,
    config_path: Path = typer.Option(..., "--config", "-c", help="Path to sweep configuration YAML file."),
    output_dir: Path = typer.Option(Path("artifacts/sweeps"), "--output", "-o", help="Base directory for sweep outputs."),
    allow_extended_trials: bool = typer.Option(
        False,
        "--allow-extended-trials",
        help="Authorize execution of extended trial counts (501 to 2000 trials).",
    ),
    resume: bool = typer.Option(False, "--resume", "-r", help="Resume interrupted sweep from checkpoint."),
) -> None:
    """Execute multi-experiment hyperparameter optimization sweep."""
    typer.secho(f"Loading sweep configuration from: {config_path}", fg=typer.colors.CYAN, bold=True)
    try:
        cfg = SweepConfig.from_yaml(config_path, allow_extended_trials=allow_extended_trials)
    except Exception as err:
        typer.secho(f"Invalid sweep configuration: {err}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from err

    typer.echo(f"Sweep ID: {cfg.sweep_id} | Search Type: {cfg.search_type}")
    orchestrator = MultiExperimentOrchestrator(output_base_dir=output_dir)

    try:
        result = orchestrator.run_sweep(cfg, resume=resume)
        color = typer.colors.GREEN if result.status == "COMPLETED" else typer.colors.YELLOW
        typer.secho(f"\nSweep Finished with Status: {result.status.value}", fg=color, bold=True)
        typer.echo(f"  Planned:   {result.n_planned}")
        typer.echo(f"  Attempted: {result.n_attempted}")
        typer.echo(f"  Completed: {result.n_successful}")
        typer.echo(f"  Failed:    {result.n_failed}")
        if result.best_trial_id:
            typer.secho(f"\nBest Candidate: {result.best_trial_id}", fg=typer.colors.CYAN)
            if result.best_nominal_sharpe is not None:
                typer.echo(f"  Nominal Sharpe:   {result.best_nominal_sharpe:.4f}")
            else:
                typer.echo("  Nominal Sharpe:   None")
            if result.best_dsr is not None:
                typer.echo(f"  Deflated Sharpe:  {result.best_dsr:.4f}")
            else:
                typer.echo("  Deflated Sharpe:  None")
            typer.echo(f"  DSR Reliable:     {result.dsr_reliable}")
            typer.echo(f"  Statistically Significant (>=0.95): {result.is_statistically_significant}")
        typer.echo(f"\nManifest Path:   {result.manifest_path}")
        typer.echo(f"Checkpoint Path: {result.checkpoint_path}")
    except Exception as err:
        typer.secho(f"Sweep execution failed: {err}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from err
