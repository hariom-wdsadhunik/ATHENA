"""Unit tests for ATHENA v2 configuration schemas and YAML parser (athena.config)."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from athena.config import (
    DatasetConfig,
    ExperimentConfig,
    FeatureConfig,
    FeeModelConfig,
    SimulationConfig,
    SlippageModelConfig,
    StrategyConfig,
    TransformerConfig,
    ValidationConfig,
)
from athena.core.exceptions import ConfigNotFoundError, ConfigValidationError
from athena.core.types import TimeFrame


class TestConfigurationSchemas:
    """Test suite for ExperimentConfig and sub-configuration models."""

    def test_valid_experiment_config_creation(self) -> None:
        """Verify instantiation of ExperimentConfig with nested defaults."""
        dataset = DatasetConfig(
            symbol="BTC-USDT",
            timeframe=TimeFrame.MINUTE_1,
            start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2025, 12, 31, tzinfo=timezone.utc),
            source_uri="data/raw/btc_1m.parquet",
        )
        feature_cfg = FeatureConfig(
            transformers=[
                TransformerConfig(name="frac_diff", parameters={"d": 0.35}),
                TransformerConfig(name="volatility", parameters={"window": 20}),
            ]
        )
        strategy_cfg = StrategyConfig(
            class_name="MeanReversionStrategy",
            parameters={"threshold": 2.0},
        )
        exp_config = ExperimentConfig(
            experiment_id="exp_test_001",
            researcher="Dr. Quant",
            dataset=dataset,
            feature_pipeline=feature_cfg,
            strategy=strategy_cfg,
        )

        assert exp_config.experiment_id == "exp_test_001"
        assert exp_config.simulation.initial_capital == 100000.0
        assert exp_config.validation.confidence_level == 0.95
        assert len(exp_config.feature_pipeline.transformers) == 2

        # Immutability policy check
        with pytest.raises(ValidationError):
            exp_config.researcher = "Other Researcher"  # type: ignore[misc]

    def test_dataset_config_invalid_date_range(self) -> None:
        """Verify DatasetConfig raises ValidationError when start_date > end_date."""
        start = datetime(2025, 12, 31, tzinfo=timezone.utc)
        end = datetime(2025, 1, 1, tzinfo=timezone.utc)

        with pytest.raises(ValidationError):
            DatasetConfig(
                symbol="BTC-USDT",
                timeframe=TimeFrame.MINUTE_1,
                start_date=start,  # Invalid start > end
                end_date=end,
                source_uri="data/raw/btc.parquet",
            )

    def test_yaml_parsing_and_serialization(self, tmp_path: Path) -> None:
        """Verify loading ExperimentConfig from YAML and writing to YAML."""
        yaml_content = """
experiment_id: exp_yaml_001
researcher: Analyst Alpha
dataset:
  symbol: ETH-USDT
  timeframe: 5m
  start_date: '2025-01-01T00:00:00Z'
  end_date: '2025-06-30T23:59:59Z'
  source_uri: data/raw/eth_5m.parquet
feature_pipeline:
  transformers:
    - name: rolling_rsi
      parameters:
        period: 14
strategy:
  class_name: MomentumStrategy
  parameters:
    lookback: 50
simulation:
  initial_capital: 250000.0
  fee_model:
    maker_fee: 0.0001
    taker_fee: 0.0003
validation:
  benchmark_sharpe: 0.5
  confidence_level: 0.99
  trials_count: 20
"""
        config_file = tmp_path / "experiment.yaml"
        config_file.write_text(yaml_content, encoding="utf-8")

        config = ExperimentConfig.from_yaml(config_file)
        assert config.experiment_id == "exp_yaml_001"
        assert config.dataset.symbol == "ETH-USDT"
        assert config.simulation.initial_capital == 250000.0
        assert config.validation.trials_count == 20

        # Test serialization to new YAML
        output_file = tmp_path / "output.yaml"
        config.to_yaml(output_file)
        assert output_file.exists()

        reloaded = ExperimentConfig.from_yaml(output_file)
        assert reloaded.experiment_id == "exp_yaml_001"

    def test_yaml_file_not_found(self) -> None:
        """Verify ConfigNotFoundError when YAML file is missing."""
        with pytest.raises(ConfigNotFoundError) as exc_info:
            ExperimentConfig.from_yaml("nonexistent_config_12345.yaml")

        assert "not found" in str(exc_info.value)

    def test_yaml_validation_failure(self, tmp_path: Path) -> None:
        """Verify ConfigValidationError when YAML has invalid parameters."""
        bad_yaml = """
experiment_id: exp_bad
researcher: Analyst Alpha
dataset:
  symbol: BTC-USDT
  timeframe: invalid_timeframe  # Invalid TimeFrame enum
  start_date: '2025-01-01T00:00:00Z'
  end_date: '2025-06-30T23:59:59Z'
  source_uri: data/raw/btc.parquet
feature_pipeline:
  transformers: []
strategy:
  class_name: Dummy
"""
        config_file = tmp_path / "bad.yaml"
        config_file.write_text(bad_yaml, encoding="utf-8")

        with pytest.raises(ConfigValidationError) as exc_info:
            ExperimentConfig.from_yaml(config_file)

        assert "validation failed" in str(exc_info.value).lower()
