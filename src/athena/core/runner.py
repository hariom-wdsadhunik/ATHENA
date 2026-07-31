"""End-to-end Pipeline Runner for ATHENA v2.

Orchestrates the quantitative research lifecycle:
Config -> Data Ingestion & Cleaning -> Feature Engineering -> Strategy Signals -> Simulation -> Validation -> Storage & Reporting.
"""

from pathlib import Path
from typing import Any

from athena.config import ExperimentConfig
from athena.core.events import EventBus
from athena.core.exceptions import AthenaEngineError
from athena.core.logging import get_logger
from athena.data import DataCleaner, DataLoader
from athena.features import FeaturePipeline, FractionalDiffTransformer, RSIFeatureTransformer, RollingZScoreTransformer
from athena.reporting import ReportGenerator
from athena.simulation import LinearSlippageModel, Simulator
from athena.storage import StorageRepository
from athena.strategy import MeanReversionStrategy, TrendFollowingStrategy
from athena.validation import StatisticalValidator

logger = get_logger("athena.core.runner")


class PipelineRunner:
    """End-to-end quantitative research laboratory pipeline orchestrator."""

    def __init__(self, event_bus: EventBus | None = None) -> None:
        self.event_bus = event_bus or EventBus()

    def execute_experiment(
        self,
        config_path: str | Path,
        output_dir: str | Path = "artifacts",
        data_table_override: Any | None = None,
    ) -> dict[str, Any]:
        """Execute end-to-end quantitative research experiment lifecycle.

        Args:
            config_path: Path to YAML experiment configuration file.
            output_dir: Base directory path for output research artifacts.
            data_table_override: Optional pre-loaded PyArrow Table for testing.

        Returns:
            Dictionary containing experiment_id, validation_result, simulation_result, sha256, and artifact_dir.

        Raises:
            AthenaEngineError: If any pipeline stage fails.
        """
        logger.info("Starting experiment pipeline execution", config_path=str(config_path))

        # 1. Load & Validate Configuration
        try:
            exp_config = ExperimentConfig.from_yaml(config_path)
            exp_id = exp_config.experiment_id
            logger.info("Configuration loaded", experiment_id=exp_id)
        except Exception as err:
            raise AthenaEngineError(f"Stage 1 (Config) failed: {err}") from err

        # 2. Ingest & Clean Market Data
        try:
            if data_table_override is not None:
                cleaned_table = data_table_override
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
            logger.info("Market data loaded and cleaned", rows=cleaned_table.num_rows)
        except Exception as err:
            raise AthenaEngineError(f"Stage 2 (Data Ingestion & Cleaning) failed: {err}") from err

        # 3. Compute Features
        try:
            pipeline = FeaturePipeline(audit_leakage=True)
            transformers = [
                FractionalDiffTransformer(d=0.4, lookback_window=10),
                RollingZScoreTransformer(window=20),
                RSIFeatureTransformer(period=14),
            ]
            feature_matrix = pipeline.transform(cleaned_table, transformers)
            logger.info("Feature engineering complete", num_features=feature_matrix.num_features)
        except Exception as err:
            raise AthenaEngineError(f"Stage 3 (Feature Engineering) failed: {err}") from err

        # 4. Strategy Signal Generation
        try:
            strategy_name = getattr(exp_config.strategy, "name", None) or exp_config.strategy.class_name
            if "trend" in strategy_name.lower():
                strategy = TrendFollowingStrategy(feature_col="frac_diff_0.4")
            else:
                strategy = MeanReversionStrategy(zscore_col="zscore_20", entry_threshold=1.5)

            signals = strategy.generate_signals(feature_matrix)
            logger.info("Strategy signals generated", signal_rows=signals.num_rows)
        except Exception as err:
            raise AthenaEngineError(f"Stage 4 (Strategy Signal Generation) failed: {err}") from err

        # 5. Simulation Execution
        try:
            simulator = Simulator(initial_capital=exp_config.simulation.initial_capital)
            slippage_coeff = getattr(exp_config.simulation.slippage_model, "base_slippage", None)
            if slippage_coeff is None:
                slippage_coeff = getattr(exp_config.simulation.slippage_model, "impact_coefficient", 0.0001)

            drag_model = LinearSlippageModel(
                fee_rate=exp_config.simulation.fee_model.maker_fee,
                slippage_coeff=slippage_coeff,
            )
            sim_result = simulator.run_simulation(cleaned_table, signals, drag_model)
            logger.info("Simulation complete", ending_equity=sim_result.to_dict()["ending_equity"])
        except Exception as err:
            raise AthenaEngineError(f"Stage 5 (Simulation) failed: {err}") from err

        # 6. Statistical Validation
        try:
            target_sharpe = getattr(exp_config.validation, "target_sharpe", None)
            if target_sharpe is None:
                target_sharpe = getattr(exp_config.validation, "benchmark_sharpe", 0.0)

            validator = StatisticalValidator(
                benchmark_sharpe=target_sharpe,
                confidence_level=exp_config.validation.confidence_level,
            )
            val_result = validator.evaluate(sim_result, trials_count=exp_config.validation.trials_count)
            logger.info("Statistical validation complete", psr=val_result.probabilistic_sharpe_ratio, dsr=val_result.deflated_sharpe_ratio)
        except Exception as err:
            raise AthenaEngineError(f"Stage 6 (Statistical Validation) failed: {err}") from err

        # 7. Artifact Storage & Report Generation
        try:
            storage = StorageRepository()
            metrics_dict = {
                "validation": val_result.model_dump(),
                "simulation": sim_result.to_dict(),
            }
            sha256_hash = storage.save_artifact(
                experiment_id=exp_id,
                config_dict=exp_config.model_dump(),
                metrics_dict=metrics_dict,
                base_dir=output_dir,
            )

            reporter = ReportGenerator()
            exp_dir = Path(output_dir) / exp_id
            reporter.generate_markdown_report(val_result, sim_result, exp_dir / "report.md")
            reporter.generate_json_report(val_result, sim_result, exp_dir / "report.json")
            reporter.generate_tearsheet(val_result, sim_result, exp_dir / "tearsheet.html")
            storage.save_table(cleaned_table, exp_dir / "cleaned_data.parquet")

            logger.info("Artifact storage and reporting complete", sha256=sha256_hash)
        except Exception as err:
            raise AthenaEngineError(f"Stage 7 (Storage & Reporting) failed: {err}") from err

        return {
            "experiment_id": exp_id,
            "validation_result": val_result,
            "simulation_result": sim_result,
            "sha256": sha256_hash,
            "artifact_dir": str(exp_dir.resolve()),
        }
