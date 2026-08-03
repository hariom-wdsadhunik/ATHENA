"""Pydantic v2 configuration models and schema validators for ATHENA v2.

Defines strongly-typed, immutable configuration schemas for experiment specifications,
dataset boundaries, feature pipelines, strategy classes, simulation models, and validation parameters.
"""

from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from athena.core.constants import DEFAULT_BENCHMARK_SHARPE, DEFAULT_CONFIDENCE_LEVEL
from athena.core.exceptions import ConfigNotFoundError, ConfigValidationError
from athena.core.types import Symbol, TimeFrame


class DatasetConfig(BaseModel):
    """Configuration schema for dataset source loading and boundary slicing."""

    model_config = ConfigDict(frozen=True)

    symbol: Symbol = Field(..., description="Target asset ticker symbol.")
    timeframe: TimeFrame = Field(..., description="Bar time-series timeframe.")
    start_date: datetime = Field(..., description="UTC start date (inclusive).")
    end_date: datetime = Field(..., description="UTC end date (inclusive).")
    source_uri: str = Field(..., description="Path or URI to raw dataset source file.")

    @model_validator(mode="after")
    def validate_date_range(self) -> "DatasetConfig":
        """Validate start_date <= end_date."""
        if self.start_date > self.end_date:
            raise ValueError(f"start_date ({self.start_date}) cannot be after end_date ({self.end_date})")
        return self


class TransformerConfig(BaseModel):
    """Configuration schema for individual feature transformer parameters."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(..., description="Registered feature transformer name (e.g., 'frac_diff').")
    parameters: dict[str, Any] = Field(default_factory=dict, description="Transformer hyperparameter arguments.")


class FeatureConfig(BaseModel):
    """Configuration schema for feature pipeline extraction sequence."""

    model_config = ConfigDict(frozen=True)

    transformers: list[TransformerConfig] = Field(..., min_length=1, description="Sequence of feature transformers to execute.")


class StrategyConfig(BaseModel):
    """Configuration schema for quantitative strategy class and parameters."""

    model_config = ConfigDict(frozen=True)

    class_name: str = Field(..., description="Fully qualified or registered strategy class name.")
    parameters: dict[str, Any] = Field(default_factory=dict, description="Strategy hyperparameters.")


class FeeModelConfig(BaseModel):
    """Configuration schema for exchange fee drag calculation."""

    model_config = ConfigDict(frozen=True)

    maker_fee: float = Field(default=0.0002, ge=0.0, description="Maker fee rate (fractional, e.g. 0.0002 = 2 bps).")
    taker_fee: float = Field(default=0.0005, ge=0.0, description="Taker fee rate (fractional, e.g. 0.0005 = 5 bps).")


class SlippageModelConfig(BaseModel):
    """Configuration schema for trade execution slippage drag calculation."""

    model_config = ConfigDict(frozen=True)

    model_type: str = Field(default="linear", description="Slippage model type ('linear', 'square_root').")
    impact_coefficient: float = Field(default=0.0001, ge=0.0, description="Market impact coefficient.")


class SimulationConfig(BaseModel):
    """Configuration schema for backtest simulation engine."""

    model_config = ConfigDict(frozen=True)

    initial_capital: float = Field(default=100000.0, gt=0.0, description="Initial portfolio account capital.")
    fee_model: FeeModelConfig = Field(default_factory=FeeModelConfig, description="Fee drag model configuration.")
    slippage_model: SlippageModelConfig = Field(default_factory=SlippageModelConfig, description="Slippage model configuration.")


class WalkForwardConfig(BaseModel):
    """Configuration schema for walk-forward validation engine."""

    model_config = ConfigDict(frozen=True)

    window_type: str = Field(default="rolling", description="Walk-forward mode ('rolling', 'anchored', 'expanding').")
    train_window_size: int = Field(default=10000, gt=0, description="Train window size in bars.")
    test_window_size: int = Field(default=2500, gt=0, description="Test window size in bars.")
    step_size: int = Field(default=2500, gt=0, description="Step size in bars between folds.")
    purge_window: int = Field(default=0, ge=0, description="Purge window size in bars between train and test.")


class CPCVConfig(BaseModel):
    """Configuration schema for Combinatorial Purged Cross-Validation engine."""

    model_config = ConfigDict(frozen=True)

    n_splits: int = Field(default=5, ge=2, description="Total number of dataset split groups.")
    k_test_folds: int = Field(default=2, ge=1, description="Number of test folds per combination.")
    purge_window: int = Field(default=10, ge=0, description="Purge window size in bars.")
    embargo_window: int = Field(default=10, ge=0, description="Embargo window size in bars.")


class MonteCarloConfig(BaseModel):
    """Configuration schema for Monte Carlo Validation engine."""

    model_config = ConfigDict(frozen=True)

    iterations: int = Field(default=1000, gt=0, description="Total Monte Carlo simulation iterations.")
    resampling_method: str = Field(default="bootstrap", description="Resampling method ('trade_shuffle', 'bootstrap', 'stationary_bootstrap').")
    random_seed: int | None = Field(default=42, description="Random seed for deterministic reproducibility.")
    confidence_level: float = Field(default=DEFAULT_CONFIDENCE_LEVEL, ge=0.5, le=0.999, description="Target statistical confidence level.")
    block_length: int = Field(default=10, gt=0, description="Average block length for stationary bootstrap.")


class ValidationConfig(BaseModel):
    """Configuration schema for statistical hypothesis validation engine."""

    model_config = ConfigDict(frozen=True)

    mode: str = Field(default="statistical", description="Validation engine mode ('statistical', 'walk_forward', 'cpcv', 'monte_carlo').")
    benchmark_sharpe: float = Field(default=DEFAULT_BENCHMARK_SHARPE, description="Benchmark Sharpe Ratio threshold (SR*).")
    confidence_level: float = Field(default=DEFAULT_CONFIDENCE_LEVEL, ge=0.5, le=0.999, description="Target statistical confidence level.")
    trials_count: int = Field(default=1, gt=0, description="Total parameter search trial attempts count (N) for DSR calculation.")
    walk_forward: WalkForwardConfig | None = Field(default=None, description="Optional walk-forward configuration.")
    cpcv: CPCVConfig | None = Field(default=None, description="Optional CPCV configuration.")
    monte_carlo: MonteCarloConfig | None = Field(default=None, description="Optional Monte Carlo configuration.")


class OptimizationConfig(BaseModel):
    """Configuration schema for hyperparameter optimization engine."""

    model_config = ConfigDict(frozen=True)

    method: str = Field(default="grid", description="Optimization method ('grid', 'random', 'bayesian').")
    search_space: dict[str, Any] = Field(default_factory=dict, description="Hyperparameter search space map.")
    n_iter: int | None = Field(default=10, ge=1, description="Number of iterations for random search.")
    metric_name: str = Field(default="sharpe_ratio", description="Target evaluation metric to optimize.")
    mode: str = Field(default="max", description="Optimization objective mode ('max', 'min').")
    early_stopping_rounds: int | None = Field(default=None, ge=1, description="Patience rounds before early stopping.")
    min_delta: float = Field(default=0.001, ge=0.0, description="Minimum improvement delta threshold.")
    n_jobs: int = Field(default=1, ge=1, description="Parallel worker processes/threads count.")
    seed: int = Field(default=42, description="Random seed for deterministic sampling.")


class ExperimentConfig(BaseModel):
    """Master immutable experiment configuration model for ATHENA v2."""

    model_config = ConfigDict(frozen=True)

    experiment_id: str = Field(..., description="Unique UUIDv4 or descriptive identifier for experiment.")
    researcher: str = Field(..., description="Name or ID of quantitative researcher.")
    dataset: DatasetConfig = Field(..., description="Market data dataset configuration.")
    feature_pipeline: FeatureConfig = Field(..., description="Feature pipeline configuration.")
    strategy: StrategyConfig = Field(..., description="Strategy configuration.")
    simulation: SimulationConfig = Field(default_factory=SimulationConfig, description="Simulation engine configuration.")
    validation: ValidationConfig = Field(default_factory=ValidationConfig, description="Statistical validation configuration.")
    optimization: OptimizationConfig | None = Field(default=None, description="Optional hyperparameter optimization configuration.")

    @classmethod
    def from_yaml(cls, file_path: str | Path) -> "ExperimentConfig":
        """Parse and validate an ExperimentConfig from a YAML file.

        Args:
            file_path: Absolute or relative path to YAML configuration file.

        Returns:
            Validated, immutable ExperimentConfig instance.

        Raises:
            ConfigNotFoundError: If file_path does not exist.
            ConfigValidationError: If YAML parsing or Pydantic validation fails.
        """
        path = Path(file_path)
        if not path.is_file():
            raise ConfigNotFoundError(f"Configuration file not found: {file_path}", context={"file_path": str(file_path)})

        try:
            with path.open("r", encoding="utf-8") as f:
                raw_data = yaml.safe_load(f)
            if not isinstance(raw_data, dict):
                raise ConfigValidationError(f"Invalid YAML structure in {file_path}, expected dict root", context={"file_path": str(file_path)})
            return cls.model_validate(raw_data)
        except ValidationError as err:
            raise ConfigValidationError(f"Configuration validation failed for {file_path}: {err}", context={"file_path": str(file_path)}) from err
        except yaml.YAMLError as err:
            raise ConfigValidationError(f"YAML parsing error in {file_path}: {err}", context={"file_path": str(file_path)}) from err

    def to_yaml(self, file_path: str | Path) -> None:
        """Serialize ExperimentConfig instance to a YAML file.

        Args:
            file_path: Output file path.
        """
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = self.model_dump(mode="json")
        with path.open("w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, sort_keys=False)
