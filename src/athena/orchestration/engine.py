"""Multi-Experiment Grid and Random Orchestrator for ATHENA (ENG-11).

Executes hyperparameter exploration sweeps sequentially with deterministic candidate
generation, atomic checkpointing, failure isolation, and Deflated Sharpe Ratio (DSR)
multiple testing statistical correction.
"""

import hashlib
import json
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import numpy as np
import pyarrow as pa

from athena import __version__
from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.config import ExperimentConfig
from athena.core.constants import DEFAULT_BENCHMARK_SHARPE, MIN_STATISTICAL_SAMPLES
from athena.core.events import EventBus
from athena.core.exceptions import InsufficientDataError
from athena.core.logging import get_logger
from athena.data import DataCleaner, DataLoader
from athena.optimization.builder import SearchSpace
from athena.orchestration.checkpoint import SweepCheckpointManager
from athena.orchestration.models import (
    SweepConfig,
    SweepResult,
    SweepStatus,
    TrialResult,
    TrialStatus,
)
from athena.runner import PipelineRunner
from athena.validation.statistical import calculate_dsr

logger = get_logger("athena.orchestration.engine")


def compute_sweep_digest(config: SweepConfig, base_dict: dict[str, Any]) -> str:
    """Compute canonical deterministic SHA-256 digest of sweep definition."""
    canonical = {
        "base_config": base_dict,
        "search_type": config.search_type,
        "search_space": {k: config.search_space[k] for k in sorted(config.search_space.keys())},
        "random_seed": config.random_seed,
        "n_trials": config.n_trials if config.search_type == "random" else None,
        "metric_name": config.metric_name,
        "mode": config.mode,
    }
    serialized = json.dumps(canonical, sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def apply_parameters_to_config(
    base_config: ExperimentConfig,
    parameters: dict[str, Any],
    trial_id: str,
) -> ExperimentConfig:
    """Apply candidate parameters to base ExperimentConfig and return new validated instance."""
    data = base_config.model_dump(mode="python")
    data["experiment_id"] = trial_id

    if "strategy" not in data or not isinstance(data["strategy"], dict):
        data["strategy"] = {"parameters": {}}
    if "parameters" not in data["strategy"] or not isinstance(data["strategy"]["parameters"], dict):
        data["strategy"]["parameters"] = {}

    for k, v in parameters.items():
        if k.startswith("strategy.parameters."):
            param_name = k.replace("strategy.parameters.", "")
            data["strategy"]["parameters"][param_name] = v
        elif k.startswith("strategy."):
            param_name = k.replace("strategy.", "")
            if param_name in data["strategy"] and param_name != "parameters":
                data["strategy"][param_name] = v
            else:
                data["strategy"]["parameters"][param_name] = v
        elif k in data["strategy"]["parameters"]:
            data["strategy"]["parameters"][k] = v
        elif "." in k:
            parts = k.split(".")
            curr = data
            for p in parts[:-1]:
                if p not in curr or not isinstance(curr[p], dict):
                    curr[p] = {}
                curr = curr[p]
            curr[parts[-1]] = v
        else:
            data["strategy"]["parameters"][k] = v

    return ExperimentConfig.model_validate(data)


class MultiExperimentOrchestrator:
    """Institutional quantitative research multi-experiment sweep orchestrator."""

    def __init__(
        self,
        output_base_dir: str | Path = "artifacts/sweeps",
        trial_artifacts_dir: str | Path = "artifacts",
        event_bus: EventBus | None = None,
    ) -> None:
        self.output_base_dir = Path(output_base_dir)
        self.trial_artifacts_dir = Path(trial_artifacts_dir)
        self.event_bus = event_bus or EventBus()

    def run_sweep(self, config: SweepConfig, resume: bool = False) -> SweepResult:
        """Execute a full multi-experiment hyperparameter sweep sequentially.

        Args:
            config: Validated SweepConfig specification.
            resume: If True, resume from existing checkpoint; fails closed if digest mismatches.

        Returns:
            SweepResult containing trial logs, aggregate statistics, and DSR multi-testing metrics.
        """
        t_sweep_start = time.perf_counter()
        sweep_dir = self.output_base_dir / config.sweep_id
        sweep_dir.mkdir(parents=True, exist_ok=True)
        checkpoint_mgr = SweepCheckpointManager(sweep_dir)

        # 1. Resolve Base Configuration
        if isinstance(config.base_config, (str, Path)):
            base_exp_config = ExperimentConfig.from_yaml(config.base_config)
        elif isinstance(config.base_config, dict):
            base_exp_config = ExperimentConfig.model_validate(config.base_config)
        elif isinstance(config.base_config, ExperimentConfig):
            base_exp_config = config.base_config
        else:
            raise ValueError(f"Unsupported base_config type: {type(config.base_config)}")

        base_dict = base_exp_config.model_dump(mode="json")
        config_digest = compute_sweep_digest(config, base_dict)

        # 2. Persist Sweep Specification
        config_out_path = sweep_dir / "sweep_config.yaml"
        if not config_out_path.exists():
            config.to_yaml(config_out_path)

        # 3. Generate Candidate Configurations via Existing SearchSpace
        space = SearchSpace(config.search_space)
        if config.search_type == "grid":
            candidates = space.generate_grid_combinations()
        elif config.search_type == "random":
            rng = np.random.default_rng(config.random_seed)
            candidates = space.sample_random_combinations(n_iter=config.n_trials, rng=rng)
        else:
            raise ValueError(f"Unsupported search_type '{config.search_type}'. Must be 'grid' or 'random'.")

        n_planned = len(candidates)
        logger.info(
            "Initialized sweep candidate expansion",
            sweep_id=config.sweep_id,
            search_type=config.search_type,
            n_planned=n_planned,
        )

        # 4. Handle Resume State / Idempotency
        completed_trials: list[str] = []
        failed_trials: list[str] = []
        skipped_trials: list[str] = []
        executed_trials: list[TrialResult] = []
        trial_returns_map: dict[str, np.ndarray] = {}
        last_completed_index = -1

        if resume:
            ckpt_data = checkpoint_mgr.load_checkpoint_for_resume(expected_digest=config_digest)
            completed_trials = list(ckpt_data.get("completed_trials", []))
            failed_trials = list(ckpt_data.get("failed_trials", []))
            skipped_trials = list(ckpt_data.get("skipped_trials", []))
            last_completed_index = int(ckpt_data.get("last_completed_index", -1))
            executed_trials = checkpoint_mgr.read_recorded_trials()
            logger.info(
                "Resuming sweep from checkpoint",
                sweep_id=config.sweep_id,
                completed=len(completed_trials),
                failed=len(failed_trials),
                last_index=last_completed_index,
            )
        else:
            checkpoint_mgr.save_checkpoint(
                sweep_id=config.sweep_id,
                status=SweepStatus.QUEUED,
                configuration_digest=config_digest,
                search_type=config.search_type,
                search_seed=config.random_seed,
                n_planned=n_planned,
                last_completed_index=-1,
                completed_trials=[],
                failed_trials=[],
                skipped_trials=[],
            )

        # 5. Pre-load & Clean Dataset Once (Section 16: Zero Redundant I/O)
        cleaned_table: pa.Table | None = None
        try:
            loader = DataLoader()
            data_path = getattr(base_exp_config.dataset, "file_path", None) or base_exp_config.dataset.source_uri
            raw_table = loader.load_ohlcv(
                source_uri=data_path,
                symbol=base_exp_config.dataset.symbol,
                start_date=base_exp_config.dataset.start_date,
                end_date=base_exp_config.dataset.end_date,
            )
            cleaner = DataCleaner()
            cleaned_table = cleaner.clean_ohlcv(raw_table)
            logger.info(
                "Pre-loaded and cleaned dataset for sweep reuse",
                rows=cleaned_table.num_rows,
                symbol=base_exp_config.dataset.symbol,
            )
        except Exception as err:
            logger.warning(f"Could not pre-load dataset ({err}); falling back to per-trial loading.")
            cleaned_table = None

        # 6. Sequential Execution Loop (Concurrency = 1)
        sweep_status = SweepStatus.RUNNING
        abort_reason: str | None = None
        consecutive_failures = 0

        checkpoint_mgr.save_checkpoint(
            sweep_id=config.sweep_id,
            status=SweepStatus.RUNNING,
            configuration_digest=config_digest,
            search_type=config.search_type,
            search_seed=config.random_seed,
            n_planned=n_planned,
            last_completed_index=last_completed_index,
            completed_trials=completed_trials,
            failed_trials=failed_trials,
            skipped_trials=skipped_trials,
        )

        for idx, params in enumerate(candidates):
            trial_id = f"{config.sweep_id}_trial_{idx:04d}"

            # Skip already finished candidates if resuming
            if trial_id in completed_trials or trial_id in failed_trials:
                continue

            # Check Total Sweep Timeout Guardrail
            elapsed_sweep = time.perf_counter() - t_sweep_start
            if elapsed_sweep >= config.sweep_timeout_seconds:
                sweep_status = SweepStatus.ABORTED
                abort_reason = f"Sweep execution timeout exceeded ({config.sweep_timeout_seconds}s limit)."
                logger.warning(abort_reason, sweep_id=config.sweep_id, elapsed=elapsed_sweep)
                break

            t_trial_start = time.perf_counter()
            logger.info("Starting candidate trial", trial_id=trial_id, trial_index=idx, params=params)

            # Build trial configuration
            try:
                trial_config = apply_parameters_to_config(base_exp_config, params, trial_id)
                trial_dir = self.trial_artifacts_dir / trial_id
                trial_dir.mkdir(parents=True, exist_ok=True)
                trial_config_path = trial_dir / "config.yaml"
                trial_config.to_yaml(trial_config_path)

                runner = PipelineRunner(event_bus=self.event_bus)
                exec_result = runner.execute_experiment(
                    config_path=trial_config_path,
                    output_dir=self.trial_artifacts_dir,
                    data_table_override=cleaned_table,
                )

                sim_result = exec_result["simulation_result"]
                duration = time.perf_counter() - t_trial_start

                # Extract equity and return series for DSR
                equity = sim_result.equity_table["equity"].to_numpy()
                if len(equity) > 1:
                    returns = np.diff(equity) / equity[:-1]
                    trial_returns_map[trial_id] = returns

                nominal_sharpe = float(sim_result.sharpe_ratio)
                trial_record = TrialResult(
                    trial_id=trial_id,
                    trial_index=idx,
                    parameters=params,
                    status=TrialStatus.COMPLETED,
                    nominal_sharpe=nominal_sharpe,
                    metrics={
                        "sharpe_ratio": nominal_sharpe,
                        "total_return": float(sim_result.total_return),
                        "max_drawdown": float(sim_result.max_drawdown),
                    },
                    duration_seconds=duration,
                    artifact_path=exec_result.get("artifact_dir"),
                )
                completed_trials.append(trial_id)
                executed_trials.append(trial_record)
                consecutive_failures = 0

                # Auto-Register into Experiment Registry Catalog
                try:
                    cat_registry = ExperimentRegistry(
                        registry_file=self.trial_artifacts_dir / "catalog" / "registry.json"
                    )
                    cat_record = ExperimentRecord(
                        experiment_id=trial_id,
                        timestamp_utc=datetime.now(UTC).isoformat(),
                        symbol=trial_config.dataset.symbol,
                        timeframe=trial_config.dataset.timeframe,
                        strategy_name=trial_config.strategy.class_name,
                        strategy_params=trial_config.strategy.parameters,
                        validation_method=trial_config.validation.mode,
                        execution_time_seconds=duration,
                        git_commit_hash=getattr(trial_config, "git_commit_hash", "") or "local_dev",
                        dataset_sha256="",
                        config_sha256="",
                        metrics=trial_record.metrics,
                        artifact_paths={"dir": str(trial_dir.resolve())},
                        tags=list(set((getattr(trial_config, "tags", []) or []) + [f"sweep:{config.sweep_id}", f"trial:{trial_id}"])),
                    )
                    cat_registry.register(cat_record)
                    cat_registry.save()
                except Exception as cat_err:
                    logger.warning(f"Failed to auto-register trial '{trial_id}' in catalog: {cat_err}")

            except Exception as err:
                duration = time.perf_counter() - t_trial_start
                consecutive_failures += 1
                logger.error(
                    "Candidate trial execution failed",
                    trial_id=trial_id,
                    error=str(err),
                    consecutive_failures=consecutive_failures,
                )
                failed_trial_record = TrialResult(
                    trial_id=trial_id,
                    trial_index=idx,
                    parameters=params,
                    status=TrialStatus.FAILED,
                    duration_seconds=duration,
                    error_type=type(err).__name__,
                    error_message=str(err),
                    stack_trace=traceback.format_exc(),
                )
                failed_trials.append(trial_id)
                executed_trials.append(failed_trial_record)

            last_completed_index = idx
            checkpoint_mgr.append_trial_ledger(executed_trials[-1])
            checkpoint_mgr.save_checkpoint(
                sweep_id=config.sweep_id,
                status=SweepStatus.RUNNING,
                configuration_digest=config_digest,
                search_type=config.search_type,
                search_seed=config.random_seed,
                n_planned=n_planned,
                last_completed_index=last_completed_index,
                completed_trials=completed_trials,
                failed_trials=failed_trials,
                skipped_trials=skipped_trials,
            )

            # Circuit Breaker 1: Consecutive Failures Limit
            if consecutive_failures >= config.consecutive_failure_limit:
                sweep_status = SweepStatus.ABORTED
                abort_reason = (
                    f"Circuit breaker triggered: consecutive failure limit reached "
                    f"({consecutive_failures} >= {config.consecutive_failure_limit})."
                )
                logger.warning(abort_reason, sweep_id=config.sweep_id)
                break

            # Circuit Breaker 2: Failure Rate Limit
            n_attempted_curr = len(completed_trials) + len(failed_trials)
            if n_attempted_curr >= config.min_trials_for_failure_rate:
                fail_rate = len(failed_trials) / float(n_attempted_curr)
                if fail_rate > config.max_failure_rate:
                    sweep_status = SweepStatus.ABORTED
                    abort_reason = (
                        f"Circuit breaker triggered: failure rate {fail_rate:.2%} exceeded "
                        f"threshold {config.max_failure_rate:.2%} after {n_attempted_curr} trials."
                    )
                    logger.warning(abort_reason, sweep_id=config.sweep_id)
                    break

        # 7. Final Status Resolution
        n_attempted = len(completed_trials) + len(failed_trials)
        n_successful = len(completed_trials)
        n_failed = len(failed_trials)

        if sweep_status != SweepStatus.ABORTED:
            if n_successful == 0 and n_failed > 0:
                sweep_status = SweepStatus.FAILED
            else:
                sweep_status = SweepStatus.COMPLETED

        # 8. Statistical Accounting & Deflated Sharpe Ratio (DSR) Calculation
        valid_trials = [
            t for t in executed_trials
            if t.status == TrialStatus.COMPLETED
            and t.nominal_sharpe is not None
            and np.isfinite(t.nominal_sharpe)
        ]
        n_valid_sharpe = len(valid_trials)

        best_trial_id: str | None = None
        best_nominal_sharpe: float | None = None
        best_dsr: float | None = None
        sharpe_variance: float | None = None
        dsr_reliable = True
        diagnostic: str | None = None
        is_statistically_significant = False
        validation_status = "PENDING"

        # Select Best Candidate (by nominal metric)
        if valid_trials:
            if config.mode == "max":
                best_candidate = max(valid_trials, key=lambda t: cast(float, t.nominal_sharpe))
            else:
                best_candidate = min(valid_trials, key=lambda t: cast(float, t.nominal_sharpe))

            best_trial_id = best_candidate.trial_id
            best_nominal_sharpe = best_candidate.nominal_sharpe

        # Apply Strict DSR Contract
        if n_valid_sharpe == 0:
            best_dsr = None
            sharpe_variance = None
            dsr_reliable = False
            diagnostic = "NO_VALID_SHARPE_OBSERVATIONS"
            validation_status = "FAILED"
            is_statistically_significant = False
        elif n_attempted == 1:
            # Single attempted trial collapses to PSR per repository contract
            best_returns = trial_returns_map.get(cast(str, best_trial_id))
            if best_returns is not None and len(best_returns) >= MIN_STATISTICAL_SAMPLES:
                try:
                    best_dsr = calculate_dsr(
                        returns=best_returns,
                        trials_count=1,
                        benchmark_sharpe=DEFAULT_BENCHMARK_SHARPE,
                        var_sharpe=1.0,
                    )
                    sharpe_variance = 0.0
                    dsr_reliable = True
                    is_statistically_significant = best_dsr >= 0.95
                    validation_status = "VALIDATED" if is_statistically_significant else "REJECTED"
                except InsufficientDataError:
                    best_dsr = None
                    dsr_reliable = False
                    diagnostic = "INSUFFICIENT_RETURN_SERIES_SAMPLES"
                    validation_status = "INSUFFICIENT_DATA"
            else:
                best_dsr = None
                dsr_reliable = False
                diagnostic = "INSUFFICIENT_RETURN_SERIES_SAMPLES"
                validation_status = "INSUFFICIENT_DATA"
        elif n_valid_sharpe < 2:
            # n_attempted > 1 but only 1 valid Sharpe: use conservative fallback var_sharpe = 1.0
            best_returns = trial_returns_map.get(cast(str, best_trial_id))
            if best_returns is not None and len(best_returns) >= MIN_STATISTICAL_SAMPLES:
                try:
                    best_dsr = calculate_dsr(
                        returns=best_returns,
                        trials_count=n_attempted,
                        benchmark_sharpe=DEFAULT_BENCHMARK_SHARPE,
                        var_sharpe=1.0,
                    )
                    sharpe_variance = None
                    dsr_reliable = False
                    diagnostic = "INSUFFICIENT_VARIANCE_SAMPLES"
                    is_statistically_significant = best_dsr >= 0.95
                    validation_status = "VALIDATED_WITH_QUALIFICATIONS" if is_statistically_significant else "REJECTED"
                except InsufficientDataError:
                    best_dsr = None
                    dsr_reliable = False
                    diagnostic = "INSUFFICIENT_RETURN_SERIES_SAMPLES"
                    validation_status = "INSUFFICIENT_DATA"
            else:
                best_dsr = None
                dsr_reliable = False
                diagnostic = "INSUFFICIENT_RETURN_SERIES_SAMPLES"
                validation_status = "INSUFFICIENT_DATA"
        else:
            # n_valid_sharpe >= 2: calculate sample variance
            sharpe_values = [float(cast(float, t.nominal_sharpe)) for t in valid_trials]
            sample_var = float(np.var(sharpe_values, ddof=1))
            sharpe_variance = sample_var

            best_returns = trial_returns_map.get(cast(str, best_trial_id))
            if best_returns is not None and len(best_returns) >= MIN_STATISTICAL_SAMPLES:
                try:
                    best_dsr = calculate_dsr(
                        returns=best_returns,
                        trials_count=n_attempted,
                        benchmark_sharpe=DEFAULT_BENCHMARK_SHARPE,
                        var_sharpe=sample_var,
                    )
                    dsr_reliable = True
                    is_statistically_significant = best_dsr >= 0.95
                    validation_status = "VALIDATED" if is_statistically_significant else "REJECTED"
                except InsufficientDataError:
                    best_dsr = None
                    dsr_reliable = False
                    diagnostic = "INSUFFICIENT_RETURN_SERIES_SAMPLES"
                    validation_status = "INSUFFICIENT_DATA"
            else:
                best_dsr = None
                dsr_reliable = False
                diagnostic = "INSUFFICIENT_RETURN_SERIES_SAMPLES"
                validation_status = "INSUFFICIENT_DATA"

        total_duration = time.perf_counter() - t_sweep_start

        # 9. Final Checkpoint & Manifest Persistence
        ckpt_file = checkpoint_mgr.save_checkpoint(
            sweep_id=config.sweep_id,
            status=sweep_status,
            configuration_digest=config_digest,
            search_type=config.search_type,
            search_seed=config.random_seed,
            n_planned=n_planned,
            last_completed_index=last_completed_index,
            completed_trials=completed_trials,
            failed_trials=failed_trials,
            skipped_trials=skipped_trials,
            abort_reason=abort_reason,
        )

        manifest_path = sweep_dir / "sweep_manifest.json"
        manifest_data: dict[str, Any] = {
            "sweep_id": config.sweep_id,
            "status": sweep_status.value,
            "search_type": config.search_type,
            "search_seed": config.random_seed,
            "configuration_digest": config_digest,
            "n_planned": n_planned,
            "n_attempted": n_attempted,
            "n_successful": n_successful,
            "n_failed": n_failed,
            "n_valid_sharpe": n_valid_sharpe,
            "trials_count": n_attempted,
            "best_trial_id": best_trial_id,
            "best_nominal_sharpe": best_nominal_sharpe,
            "best_dsr": best_dsr,
            "sharpe_variance": sharpe_variance,
            "dsr_reliable": dsr_reliable,
            "diagnostic": diagnostic,
            "is_statistically_significant": is_statistically_significant,
            "validation_status": validation_status,
            "abort_reason": abort_reason,
            "extended_trials_authorized": config.allow_extended_trials,
            "operator_identity": config.operator_identity,
            "total_duration_seconds": total_duration,
            "platform_version": "1.0.0",
            "package_generation": __version__,
            "created_at_utc": datetime.now(UTC).isoformat(),
        }
        with manifest_path.open("w", encoding="utf-8") as f:
            json.dump(manifest_data, f, indent=2)

        sweep_result = SweepResult(
            sweep_id=config.sweep_id,
            status=sweep_status,
            search_type=config.search_type,
            search_seed=config.random_seed,
            configuration_digest=config_digest,
            n_planned=n_planned,
            n_attempted=n_attempted,
            n_successful=n_successful,
            n_failed=n_failed,
            n_valid_sharpe=n_valid_sharpe,
            trials_count=n_attempted,
            best_trial_id=best_trial_id,
            best_nominal_sharpe=best_nominal_sharpe,
            best_dsr=best_dsr,
            sharpe_variance=sharpe_variance,
            dsr_reliable=dsr_reliable,
            diagnostic=diagnostic,
            is_statistically_significant=is_statistically_significant,
            validation_status=validation_status,
            total_duration_seconds=total_duration,
            abort_reason=abort_reason,
            extended_trials_authorized=config.allow_extended_trials,
            operator_identity=config.operator_identity,
            manifest_path=str(manifest_path.resolve()),
            checkpoint_path=str(ckpt_file.resolve()),
            trials=executed_trials,
        )

        try:
            from athena.reporting.sweep import SweepReportGenerator

            strategy_name = "MultiCandidateStrategy"
            symbol = "PORTFOLIO"
            timeframe = "1d"
            b_cfg = config.base_config
            if isinstance(b_cfg, ExperimentConfig):
                strategy_name = b_cfg.strategy.class_name
                symbol = b_cfg.dataset.symbol
                timeframe = b_cfg.dataset.timeframe
            elif isinstance(b_cfg, dict):
                strat_dict = b_cfg.get("strategy")
                if isinstance(strat_dict, dict):
                    strategy_name = str(strat_dict.get("class_name", "MultiCandidateStrategy"))
                ds_dict = b_cfg.get("dataset")
                if isinstance(ds_dict, dict):
                    symbol = str(ds_dict.get("symbol", "PORTFOLIO"))
                    timeframe = str(ds_dict.get("timeframe", "1d"))

            reporter = SweepReportGenerator()
            reporter.generate_sweep_reports(
                sweep_result=sweep_result,
                output_dir=sweep_dir,
                strategy_name=strategy_name,
                symbol=symbol,
                timeframe=timeframe,
            )
        except Exception as report_err:
            logger.warning("Failed to generate sweep reports", error=str(report_err))

        return sweep_result
