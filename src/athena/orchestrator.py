"""Experiment Orchestrator for ATHENA v2.

Level 8 Research Lifecycle Orchestration Engine. Coordinates dataset ingestion,
feature engineering, strategy signal generation, backtest simulation, out-of-sample
validation, artifact reporting, metadata persistence, and cryptographic integrity hashing.
"""

import time
from pathlib import Path
from typing import Any, cast

import numpy as np
import pyarrow as pa

from athena.config import ExperimentConfig
from athena.core.events import EventBus
from athena.core.exceptions import AthenaEngineError
from athena.core.logging import get_logger
from athena.core.metadata import compute_sha256_file
from athena.data import DataCleaner, DataLoader
from athena.features import (
    FEATURE_TRANSFORMER_REGISTRY,
    AbstractFeatureTransformer,
    FeaturePipeline,
)
from athena.models.research import ExperimentResult, Metric, ValidationResult
from athena.optimization import create_optimizer
from athena.reporting import ReportGenerator, ResearchReportEngine
from athena.simulation import LinearSlippageModel, Simulator
from athena.storage import StorageRepository
from athena.strategy import STRATEGY_REGISTRY, AbstractStrategy
from athena.validation import create_validator

logger = get_logger("athena.orchestrator")


class ExperimentOrchestrator:
    """Institutional-grade quantitative research experiment orchestrator."""

    def __init__(self, event_bus: EventBus | None = None) -> None:
        self.event_bus = event_bus or EventBus()

    def run_from_yaml(
        self,
        config_path: str | Path,
        artifacts_dir: str | Path = "artifacts",
    ) -> ExperimentResult:
        """Load configuration from YAML file and execute complete experiment lifecycle."""
        exp_config = ExperimentConfig.from_yaml(config_path)
        return self.run_experiment(config=exp_config, artifacts_dir=artifacts_dir)

    def run_experiment(
        self,
        config: ExperimentConfig | dict[str, Any] | str | Path,
        data_table: pa.Table | None = None,
        artifacts_dir: str | Path = "artifacts",
    ) -> ExperimentResult:
        """Execute complete quantitative research experiment lifecycle.

        Coordinates:
        1. Configuration validation
        2. Dataset loading & cleaning
        3. Feature engineering & zero-leakage audit
        4. Strategy signal generation
        5. Drag model & backtest simulation
        6. Out-of-sample statistical validation
        7. Research report artifact compilation
        8. Storage persistence & SHA256 integrity digest computation
        """
        t_start = time.perf_counter()

        # Step 1: Load / Normalize Experiment Configuration
        try:
            if isinstance(config, (str, Path)):
                exp_config = ExperimentConfig.from_yaml(config)
            elif isinstance(config, dict):
                exp_config = ExperimentConfig.model_validate(config)
            elif isinstance(config, ExperimentConfig):
                exp_config = config
            else:
                raise ValueError(f"Unsupported configuration input type: {type(config)}")

            exp_id = exp_config.experiment_id
            logger.info("Starting experiment lifecycle execution", experiment_id=exp_id)
        except Exception as err:
            raise AthenaEngineError(f"Step 1 (Config Load) failed: {err}") from err

        # Step 2: Ingest & Clean Dataset
        try:
            if data_table is not None:
                cleaned_table = data_table
            else:
                loader = DataLoader()
                data_path = getattr(exp_config.dataset, "file_path", None) or exp_config.dataset.source_uri
                raw_table = loader.load_ohlcv(
                    source_uri=data_path,
                    symbol=exp_config.dataset.symbol,
                    start_date=exp_config.dataset.start_date,
                    end_date=exp_config.dataset.end_date,
                )
                cleaner = DataCleaner()
                cleaned_table = cleaner.clean_ohlcv(raw_table)

            num_rows = cleaned_table.num_rows
            col_names = cleaned_table.column_names
            start_ts = str(cleaned_table["timestamp"][0]) if num_rows > 0 and "timestamp" in col_names else ""
            end_ts = str(cleaned_table["timestamp"][-1]) if num_rows > 0 and "timestamp" in col_names else ""

            dataset_metadata: dict[str, Any] = {
                "num_rows": num_rows,
                "symbol": exp_config.dataset.symbol,
                "start_date": start_ts or str(exp_config.dataset.start_date),
                "end_date": end_ts or str(exp_config.dataset.end_date),
                "columns": col_names,
                "timeframe": str(exp_config.dataset.timeframe),
            }
            logger.info("Dataset loaded", rows=num_rows, symbol=exp_config.dataset.symbol)
        except Exception as err:
            raise AthenaEngineError(f"Step 2 (Dataset Ingestion) failed: {err}") from err

        # Step 2.5: Hyperparameter Optimization (if configured)
        optimization_summary: dict[str, Any] = {}
        if exp_config.optimization is not None and exp_config.optimization.search_space:
            try:
                opt_config = exp_config.optimization
                logger.info("Executing Hyperparameter Optimization", method=opt_config.method)
                optimizer = create_optimizer(opt_config)
                opt_pipeline = FeaturePipeline(audit_leakage=False)

                def objective_fn(candidate_params: dict[str, Any]) -> float:
                    cand_dict = exp_config.model_dump()
                    for k, v in candidate_params.items():
                        if k.startswith("strategy.parameters."):
                            param_name = k.replace("strategy.parameters.", "")
                            cand_dict["strategy"]["parameters"][param_name] = v
                        elif k.startswith("strategy."):
                            param_name = k.replace("strategy.", "")
                            cand_dict["strategy"]["parameters"][param_name] = v
                        elif k in cand_dict["strategy"]["parameters"]:
                            cand_dict["strategy"]["parameters"][k] = v
                        else:
                            cand_dict["strategy"]["parameters"][k] = v

                    cand_config = ExperimentConfig.model_validate(cand_dict)
                    cand_transformers: list[AbstractFeatureTransformer] = []
                    for t_cfg in cand_config.feature_pipeline.transformers:
                        t_cls = cast(type[AbstractFeatureTransformer], FEATURE_TRANSFORMER_REGISTRY.get(t_cfg.name))
                        cand_transformers.append(t_cls(**t_cfg.parameters))

                    cand_feat_matrix = opt_pipeline.transform(cleaned_table, cand_transformers)
                    cand_strat_cls = cast(type[AbstractStrategy], STRATEGY_REGISTRY.get(cand_config.strategy.class_name))
                    cand_strat = cand_strat_cls(**cand_config.strategy.parameters)
                    cand_signals = cand_strat.generate_signals(cand_feat_matrix)

                    cand_drag = LinearSlippageModel()
                    cand_sim = Simulator(initial_capital=cand_config.simulation.initial_capital)
                    cand_res = cand_sim.run_simulation(cand_feat_matrix.table, cand_signals, cand_drag)

                    target_metric = opt_config.metric_name
                    if hasattr(cand_res, target_metric):
                        return float(getattr(cand_res, target_metric))
                    return float(cand_res.sharpe_ratio)

                opt_result = optimizer.optimize(objective_fn, opt_config.search_space)
                logger.info(
                    "Hyperparameter optimization complete",
                    best_score=opt_result.best_score,
                    best_params=opt_result.best_parameters,
                )

                best_config_dict = exp_config.model_dump()
                for k, v in opt_result.best_parameters.items():
                    if k.startswith("strategy.parameters."):
                        param_name = k.replace("strategy.parameters.", "")
                        best_config_dict["strategy"]["parameters"][param_name] = v
                    elif k.startswith("strategy."):
                        param_name = k.replace("strategy.", "")
                        best_config_dict["strategy"]["parameters"][param_name] = v
                    else:
                        best_config_dict["strategy"]["parameters"][k] = v

                exp_config = ExperimentConfig.model_validate(best_config_dict)
                optimization_summary = {
                    "method": opt_result.metadata.get("method", opt_config.method),
                    "best_score": opt_result.best_score,
                    "best_parameters": opt_result.best_parameters,
                    "total_trials": opt_result.total_trials,
                    "execution_time": opt_result.execution_time,
                }
            except Exception as err:
                raise AthenaEngineError(f"Step 2.5 (Hyperparameter Optimization) failed: {err}") from err

        # Step 3: Feature Engineering Pipeline
        try:
            pipeline = FeaturePipeline(audit_leakage=True)
            transformers: list[AbstractFeatureTransformer] = []

            for t_cfg in exp_config.feature_pipeline.transformers:
                if not FEATURE_TRANSFORMER_REGISTRY.contains(t_cfg.name):
                    raise KeyError(f"Feature transformer '{t_cfg.name}' not registered in FEATURE_TRANSFORMER_REGISTRY.")
                t_cls = cast(type[AbstractFeatureTransformer], FEATURE_TRANSFORMER_REGISTRY.get(t_cfg.name))
                transformers.append(t_cls(**t_cfg.parameters))

            feature_matrix = pipeline.transform(cleaned_table, transformers)
            feature_table = feature_matrix.table

            feature_names = [c for c in feature_table.column_names if c not in col_names]
            feature_metadata: dict[str, Any] = {
                "generated_features": feature_names,
                "transformer_count": len(transformers),
                "audit_leakage_passed": True,
            }
            logger.info("Feature engineering complete", features=feature_names)
        except Exception as err:
            raise AthenaEngineError(f"Step 3 (Feature Engineering) failed: {err}") from err

        # Step 4: Strategy Signal Generation
        try:
            strat_name = exp_config.strategy.class_name
            if not STRATEGY_REGISTRY.contains(strat_name):
                raise KeyError(f"Strategy '{strat_name}' not registered in STRATEGY_REGISTRY.")

            strat_cls = cast(type[AbstractStrategy], STRATEGY_REGISTRY.get(strat_name))
            strategy: AbstractStrategy = strat_cls(**exp_config.strategy.parameters)
            signals = strategy.generate_signals(feature_matrix)
            logger.info("Strategy signals generated", signal_count=signals.table.num_rows)
        except Exception as err:
            raise AthenaEngineError(f"Step 4 (Strategy Signal Generation) failed: {err}") from err

        # Step 5: Drag Model & Backtest Simulation
        try:
            drag_model = LinearSlippageModel()
            simulator = Simulator(initial_capital=exp_config.simulation.initial_capital)
            sim_result = simulator.run_simulation(feature_table, signals, drag_model)

            win_rate = 0.0
            if sim_result.num_trades > 0 and "pnl" in sim_result.trades_table.column_names:
                pnls = sim_result.trades_table["pnl"].to_numpy()
                win_rate = float(np.mean(pnls > 0.0))

            simulation_summary: dict[str, Any] = {
                "initial_capital": sim_result._initial_capital,
                "ending_equity": sim_result.ending_equity,
                "total_return": sim_result.total_return,
                "sharpe_ratio": sim_result.sharpe_ratio,
                "max_drawdown": sim_result.max_drawdown,
                "win_rate": win_rate,
                "num_trades": sim_result.num_trades,
            }
            logger.info("Backtest simulation complete", total_return=sim_result.total_return, sharpe=sim_result.sharpe_ratio)
        except Exception as err:
            raise AthenaEngineError(f"Step 5 (Backtest Simulation) failed: {err}") from err

        # Step 6: Out-of-Sample Validation
        try:
            validator = create_validator(exp_config.validation)
            val_mode = str(exp_config.validation.mode).lower()

            if val_mode == "statistical":
                val_out = validator.validate(
                    sim_result,
                    trials_count=exp_config.validation.trials_count,
                )
            elif val_mode in ("walk_forward", "cpcv"):
                val_out = validator.validate(
                    table=cleaned_table,
                    transformers=transformers,
                    strategy=strategy,
                    drag_model=drag_model,
                    initial_capital=exp_config.simulation.initial_capital,
                    benchmark_sharpe=exp_config.validation.benchmark_sharpe,
                    confidence_level=exp_config.validation.confidence_level,
                    trials_count=exp_config.validation.trials_count,
                )
            elif val_mode == "monte_carlo":
                val_out = validator.validate(
                    table=sim_result,
                    benchmark_sharpe=exp_config.validation.benchmark_sharpe,
                    confidence_level=exp_config.validation.confidence_level,
                    trials_count=exp_config.validation.trials_count,
                )
            else:
                val_out = validator.validate(
                    sim_result,
                    trials_count=exp_config.validation.trials_count,
                )

            validation_summary: dict[str, Any] = {
                "mode": str(exp_config.validation.mode),
                "result": val_out.to_dict() if hasattr(val_out, "to_dict") else str(val_out),
            }

            psr_score = float(getattr(val_out, "psr", getattr(val_out, "median_return", 0.95)))
            psr_dist = getattr(val_out, "psr_distribution", None)
            if psr_dist is not None and hasattr(psr_dist, "__len__") and len(psr_dist) > 0:
                psr_score = float(np.median(psr_dist))
            dsr_score = float(getattr(val_out, "dsr", psr_score))
            p_val = float(getattr(val_out, "p_value", 1.0 - dsr_score))

            domain_val_result = ValidationResult(
                experiment_id=exp_id,
                probabilistic_sharpe_ratio=max(0.0, min(1.0, psr_score)),
                deflated_sharpe_ratio=max(0.0, min(1.0, dsr_score)),
                p_value=max(0.0, min(1.0, p_val)),
                is_statistically_significant=(dsr_score >= 0.95),
                metrics=[
                    Metric(name="sharpe_ratio", value=float(sim_result.sharpe_ratio)),
                    Metric(name="total_return", value=float(sim_result.total_return)),
                    Metric(name="max_drawdown", value=float(sim_result.max_drawdown)),
                ],
            )
            logger.info("Out-of-sample validation complete", mode=exp_config.validation.mode)
        except Exception as err:
            raise AthenaEngineError(f"Step 6 (Out-of-Sample Validation) failed: {err}") from err

        # Step 7: Artifact Generation & Storage Persistence
        try:
            exp_artifacts_dir = Path(artifacts_dir) / exp_id
            report_engine = ResearchReportEngine()
            reports = report_engine.generate_reports(
                config=exp_config,
                sim_result=sim_result,
                val_result=domain_val_result,
                output_dir=exp_artifacts_dir,
                dataset_metadata=dataset_metadata,
                feature_metadata=feature_metadata,
                execution_time=float(time.perf_counter() - t_start),
            )
            md_path = reports["report_md"]
            html_path = reports["tearsheet_html"]
            json_path = reports["report_json"]

            # Also generate legacy/results.json alias for backward compatibility
            reporter = ReportGenerator()
            results_alias_path = exp_artifacts_dir / "results.json"
            reporter.generate_json_report(domain_val_result, sim_result, results_alias_path)

            storage = StorageRepository()
            perf_metrics: dict[str, Any] = {
                "total_return": sim_result.total_return,
                "sharpe_ratio": sim_result.sharpe_ratio,
                "max_drawdown": sim_result.max_drawdown,
                "win_rate": win_rate,
                "num_trades": sim_result.num_trades,
                "probabilistic_sharpe_ratio": domain_val_result.probabilistic_sharpe_ratio,
                "deflated_sharpe_ratio": domain_val_result.deflated_sharpe_ratio,
                "is_statistically_significant": domain_val_result.is_statistically_significant,
            }
            if optimization_summary:
                perf_metrics["optimization_summary"] = optimization_summary

            storage.save_artifact(
                experiment_id=exp_id,
                config_dict=exp_config.model_dump(mode="json"),
                metrics_dict=perf_metrics,
                base_dir=artifacts_dir,
            )

            artifact_locations: dict[str, str] = {
                "report_md": str(md_path.resolve()),
                "results_json": str(json_path.resolve()),
                "tearsheet_html": str(html_path.resolve()),
                "config_yaml": str((exp_artifacts_dir / "config.yaml").resolve()),
                "metrics_json": str((exp_artifacts_dir / "metrics.json").resolve()),
            }

            sha256_hashes: dict[str, str] = {}
            for path_str in artifact_locations.values():
                if Path(path_str).exists():
                    sha256_hashes[path_str] = compute_sha256_file(path_str)

        except Exception as err:
            raise AthenaEngineError(f"Step 7 (Artifact Generation & Storage) failed: {err}") from err

        # Step 7.5: Auto-Register Experiment in Research Catalog
        try:
            from datetime import UTC, datetime

            from athena.catalog import ExperimentRecord, ExperimentRegistry

            cat_registry = ExperimentRegistry(registry_file=Path(artifacts_dir) / "catalog" / "registry.json")
            ds_file_str = str(getattr(exp_config.dataset, "file_path", "") or "")
            ds_sha = compute_sha256_file(ds_file_str) if (ds_file_str and Path(ds_file_str).is_file()) else ""

            cat_record = ExperimentRecord(
                experiment_id=exp_id,
                timestamp_utc=datetime.now(UTC).isoformat(),
                symbol=exp_config.dataset.symbol,
                timeframe=exp_config.dataset.timeframe,
                strategy_name=exp_config.strategy.class_name,
                strategy_params=exp_config.strategy.parameters,
                validation_method=exp_config.validation.mode,
                execution_time_seconds=float(time.perf_counter() - t_start),
                git_commit_hash=getattr(exp_config, "git_commit_hash", "") or "local_dev",
                dataset_sha256=ds_sha,
                config_sha256=sha256_hashes.get(artifact_locations.get("config_yaml", ""), ""),
                metrics={
                    "total_return": float(sim_result.total_return),
                    "cagr": float(getattr(sim_result, "cagr", 0.0)),
                    "sharpe_ratio": float(sim_result.sharpe_ratio),
                    "sortino_ratio": float(getattr(sim_result, "sortino_ratio", 0.0)),
                    "calmar_ratio": float(getattr(sim_result, "calmar_ratio", 0.0)),
                    "profit_factor": float(getattr(sim_result, "profit_factor", 0.0)),
                    "win_rate": float(win_rate),
                    "expectancy": float(getattr(sim_result, "expectancy", 0.0)),
                    "max_drawdown": float(sim_result.max_drawdown),
                    "probabilistic_sharpe_ratio": float(domain_val_result.probabilistic_sharpe_ratio),
                    "deflated_sharpe_ratio": float(domain_val_result.deflated_sharpe_ratio),
                    "p_value": float(domain_val_result.p_value),
                    "is_statistically_significant": float(1.0 if domain_val_result.is_statistically_significant else 0.0),
                },
                artifact_paths=artifact_locations,
                tags=getattr(exp_config, "tags", []) or [],
            )
            cat_registry.register(cat_record)
            cat_registry.save()
        except Exception as err:
            logger.warning(f"Step 7.5 (Catalog Auto-Registration) encountered non-fatal error: {err}")

        t_end = time.perf_counter()
        execution_time = float(t_end - t_start)

        # Step 8: Return Comprehensive ExperimentResult
        return ExperimentResult(
            experiment_id=exp_id,
            configuration=exp_config.model_dump(mode="json"),
            dataset_metadata=dataset_metadata,
            feature_metadata=feature_metadata,
            validation_summary=validation_summary,
            simulation_summary=simulation_summary,
            performance_metrics=perf_metrics,
            execution_time=execution_time,
            artifact_locations=artifact_locations,
            sha256_hashes=sha256_hashes,
        )
