"""End-to-end Pipeline Runner for ATHENA v2."""

from pathlib import Path
from typing import Any, cast

from athena.config import ExperimentConfig
from athena.core.events import EventBus
from athena.core.exceptions import AthenaEngineError
from athena.core.logging import get_logger
from athena.data import DataCleaner, DataLoader
from athena.features import (
    FEATURE_TRANSFORMER_REGISTRY,
    AbstractFeatureTransformer,
    FeaturePipeline,
)
from athena.reporting import ReportGenerator
from athena.simulation import LinearSlippageModel, Simulator
from athena.storage import StorageRepository
from athena.strategy import STRATEGY_REGISTRY, AbstractStrategy
from athena.validation import StatisticalValidator, create_validator

logger = get_logger("athena.runner")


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
        """Execute end-to-end quantitative research experiment lifecycle."""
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

        # 3. Dynamic Feature Engineering (via FEATURE_TRANSFORMER_REGISTRY)
        try:
            pipeline = FeaturePipeline(audit_leakage=True)
            transformers: list[AbstractFeatureTransformer] = []
            for t_cfg in exp_config.feature_pipeline.transformers:
                transformer_cls = cast(type[AbstractFeatureTransformer], FEATURE_TRANSFORMER_REGISTRY.get(t_cfg.name))
                transformer_instance = transformer_cls(**t_cfg.parameters)
                transformers.append(transformer_instance)

            feature_matrix = pipeline.transform(cleaned_table, transformers)
            logger.info("Feature engineering complete", num_features=feature_matrix.num_features)
        except Exception as err:
            raise AthenaEngineError(f"Stage 3 (Feature Engineering) failed: {err}") from err

        # 4. Dynamic Strategy Signal Generation (via STRATEGY_REGISTRY)
        try:
            strategy_cls = cast(type[AbstractStrategy], STRATEGY_REGISTRY.get(exp_config.strategy.class_name))
            strategy_instance = strategy_cls(**exp_config.strategy.parameters)

            signals = strategy_instance.generate_signals(feature_matrix)
            logger.info("Strategy signals generated", signal_rows=signals.num_rows)
        except Exception as err:
            raise AthenaEngineError(f"Stage 4 (Strategy Signal Generation) failed: {err}") from err

        # 5. Simulation Execution
        try:
            simulator = Simulator(initial_capital=exp_config.simulation.initial_capital)
            raw_slippage = getattr(exp_config.simulation.slippage_model, "base_slippage", None)
            if raw_slippage is None:
                raw_slippage = getattr(exp_config.simulation.slippage_model, "impact_coefficient", 0.0001)

            slippage_coeff = float(raw_slippage) if raw_slippage is not None else 0.0001

            drag_model = LinearSlippageModel(
                fee_rate=exp_config.simulation.fee_model.maker_fee,
                slippage_coeff=slippage_coeff,
            )
            sim_result = simulator.run_simulation(cleaned_table, signals, drag_model)
            logger.info("Simulation complete", ending_equity=sim_result.to_dict()["ending_equity"])
        except Exception as err:
            raise AthenaEngineError(f"Stage 5 (Simulation) failed: {err}") from err

        # 6. Validation Execution (Polymorphic via create_validator & AbstractValidator)
        try:
            validator = create_validator(exp_config.validation)

            if isinstance(validator, StatisticalValidator):
                val_result = validator.evaluate(sim_result, trials_count=exp_config.validation.trials_count)
            else:
                val_result = validator.validate(
                    table=cleaned_table,
                    transformers=transformers,
                    strategy=strategy_instance,
                    drag_model=drag_model,
                    initial_capital=exp_config.simulation.initial_capital,
                    benchmark_sharpe=exp_config.validation.benchmark_sharpe,
                    confidence_level=exp_config.validation.confidence_level,
                    trials_count=exp_config.validation.trials_count,
                )
            logger.info("Validation complete", validator=validator.name)
        except Exception as err:
            raise AthenaEngineError(f"Stage 6 (Validation) failed: {err}") from err

        # 7. Artifact Storage & Report Generation
        try:
            storage = StorageRepository()
            val_dump = val_result.to_dict() if hasattr(val_result, "to_dict") else val_result.model_dump()
            metrics_dict = {
                "validation": val_dump,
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
            reporter.generate_markdown_report(val_result, sim_result, exp_dir / "report.md", config=exp_config)
            reporter.generate_json_report(val_result, sim_result, exp_dir / "report.json", config=exp_config)
            reporter.generate_tearsheet(val_result, sim_result, exp_dir / "tearsheet.html", config=exp_config)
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
