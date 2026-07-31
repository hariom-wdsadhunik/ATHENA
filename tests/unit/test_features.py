"""Unit tests for ATHENA v2 feature engine (athena.features)."""

from datetime import datetime, timedelta, timezone

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import FeatureCalculationError
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.features import (
    ATRFeatureTransformer,
    AbstractFeatureTransformer,
    FeatureMatrix,
    FeaturePipeline,
    FractionalDiffTransformer,
    RSIFeatureTransformer,
    RollingVolatilityTransformer,
    RollingZScoreTransformer,
)


@pytest.fixture
def sample_market_table() -> pa.Table:
    """Fixture generating 100 rows of synthetic OHLCV data."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
    timestamps = [base_time + timedelta(minutes=i) for i in range(100)]
    symbols = ["BTC-USDT"] * 100

    np.random.seed(42)
    price_changes = np.random.normal(0, 1, 100)
    closes = 100.0 + np.cumsum(price_changes)
    opens = closes - 0.5
    highs = closes + 1.0
    lows = closes - 1.0
    volumes = np.random.uniform(10.0, 100.0, 100)

    return pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(symbols, type=pa.string()),
            pa.array(opens, type=pa.float64()),
            pa.array(highs, type=pa.float64()),
            pa.array(lows, type=pa.float64()),
            pa.array(closes, type=pa.float64()),
            pa.array(volumes, type=pa.float64()),
        ],
        schema=OHLCV_PYARROW_SCHEMA,
    )


class CrashingPerturbationTransformer(AbstractFeatureTransformer):
    """Synthetic transformer that succeeds on baseline data but crashes on perturbed data."""

    def __init__(self) -> None:
        super().__init__(name="crashing_tr", category="test", lookback_window=1)

    def transform(self, table: pa.Table) -> pa.Array:
        close = table["close"].to_numpy()
        # Crash if price contains perturbed value (>= 500.0)
        if np.any(close > 500.0):
            raise ValueError("Calculation engine crashed on synthetic perturbed price surge!")
        return pa.array(close, type=pa.float64())


class TestFeatureTransformers:
    """Test suite for feature transformers calculations and FeaturePipeline."""

    def test_fractional_diff_transformer(self, sample_market_table: pa.Table) -> None:
        """Verify FractionalDiffTransformer produces expected output shape."""
        transformer = FractionalDiffTransformer(d=0.4, lookback_window=10)
        res = transformer.transform(sample_market_table)

        assert len(res) == 100
        # Initial lookback rows are NaN
        assert np.isnan(res[0].as_py())
        assert not np.isnan(res[15].as_py())

    def test_rolling_volatility_transformer(self, sample_market_table: pa.Table) -> None:
        """Verify RollingVolatilityTransformer output."""
        transformer = RollingVolatilityTransformer(window=10)
        res = transformer.transform(sample_market_table)

        assert len(res) == 100
        assert np.isnan(res[5].as_py())
        assert not np.isnan(res[15].as_py())

    def test_rsi_and_atr_transformers(self, sample_market_table: pa.Table) -> None:
        """Verify RSI and ATR transformer bounds."""
        rsi_tr = RSIFeatureTransformer(period=14)
        atr_tr = ATRFeatureTransformer(period=14)

        rsi_vals = rsi_tr.transform(sample_market_table).to_numpy()
        atr_vals = atr_tr.transform(sample_market_table).to_numpy()

        # Filter NaNs
        valid_rsi = rsi_vals[~np.isnan(rsi_vals)]
        assert np.all((valid_rsi >= 0.0) & (valid_rsi <= 100.0))

        valid_atr = atr_vals[~np.isnan(atr_vals)]
        assert np.all(valid_atr > 0.0)

    def test_feature_pipeline_execution(self, sample_market_table: pa.Table) -> None:
        """Verify FeaturePipeline transforms market table into FeatureMatrix."""
        pipeline = FeaturePipeline(audit_leakage=True)
        transformers = [
            FractionalDiffTransformer(d=0.4, lookback_window=10),
            RollingZScoreTransformer(window=20),
        ]

        feature_matrix = pipeline.transform(sample_market_table, transformers)

        assert isinstance(feature_matrix, FeatureMatrix)
        assert feature_matrix.num_rows == 100
        assert feature_matrix.num_features == 2
        assert "frac_diff_0.4" in feature_matrix.column_names
        assert "zscore_20" in feature_matrix.column_names

    def test_feature_pipeline_audit_raises_on_transformer_error(self, sample_market_table: pa.Table) -> None:
        """Verify that zero-leakage audit propagates FeatureCalculationError when perturbation crashes."""
        pipeline = FeaturePipeline(audit_leakage=True)
        crashing_tr = CrashingPerturbationTransformer()

        with pytest.raises(FeatureCalculationError, match="Zero-leakage audit failed for transformer"):
            pipeline.transform(sample_market_table, [crashing_tr])

    def test_feature_pipeline_empty_transformers_raises(self, sample_market_table: pa.Table) -> None:
        """Verify pipeline raises FeatureCalculationError if no transformers are provided."""
        pipeline = FeaturePipeline(audit_leakage=True)
        with pytest.raises(FeatureCalculationError, match="requires at least one transformer"):
            pipeline.transform(sample_market_table, [])
