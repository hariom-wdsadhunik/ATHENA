"""Statistical Zero Look-Ahead Bias Audit Test Suite.

Verifies that feature transformers strictly enforce temporal isolation (Tenet II of Constitution).
Features computed at time t must be 100% invariant when future prices at t + k are perturbed.
"""

from datetime import datetime, timedelta, timezone

import numpy as np
import pyarrow as pa
import pytest

from athena.core.exceptions import LookAheadLeakageError
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.features import (
    ATRFeatureTransformer,
    AbstractFeatureTransformer,
    FeaturePipeline,
    FractionalDiffTransformer,
    RSIFeatureTransformer,
    RollingVolatilityTransformer,
    RollingZScoreTransformer,
)


class LeakageTransformer(AbstractFeatureTransformer):
    """Synthetic flawed transformer that deliberately leaks future price close[t+1] into t."""

    def __init__(self) -> None:
        super().__init__(name="flawed_leakage", category="flawed", lookback_window=1)

    def transform(self, table: pa.Table) -> pa.Array:
        """Deliberately accesses close[t+1] creating look-ahead leakage."""
        close = table["close"].to_numpy()
        n = len(close)
        res = np.zeros(n, dtype=np.float64)
        for i in range(n - 1):
            res[i] = close[i + 1]  # Look-ahead leakage!
        res[-1] = close[-1]
        return pa.array(res, type=pa.float64())


@pytest.fixture
def synthetic_ohlcv_table() -> pa.Table:
    """Fixture producing 200 bars of synthetic data."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
    timestamps = [base_time + timedelta(minutes=i) for i in range(200)]

    np.random.seed(123)
    closes = 100.0 + np.cumsum(np.random.normal(0, 1, 200))
    opens = closes - 0.2
    highs = closes + 0.5
    lows = closes - 0.5
    volumes = np.full(200, 100.0)

    return pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(["SPY"] * 200, type=pa.string()),
            pa.array(opens, type=pa.float64()),
            pa.array(highs, type=pa.float64()),
            pa.array(lows, type=pa.float64()),
            pa.array(closes, type=pa.float64()),
            pa.array(volumes, type=pa.float64()),
        ],
        schema=OHLCV_PYARROW_SCHEMA,
    )


class TestZeroLeakageAudit:
    """Statistical test suite for zero look-ahead data leakage."""

    def test_standard_transformers_pass_zero_leakage_audit(self, synthetic_ohlcv_table: pa.Table) -> None:
        """Verify all production transformers pass the zero-leakage audit."""
        pipeline = FeaturePipeline(audit_leakage=True)
        transformers = [
            FractionalDiffTransformer(d=0.35, lookback_window=20),
            RollingVolatilityTransformer(window=15),
            RollingZScoreTransformer(window=15),
            RSIFeatureTransformer(period=14),
            ATRFeatureTransformer(period=14),
        ]

        feature_matrix = pipeline.transform(synthetic_ohlcv_table, transformers)
        assert feature_matrix.num_features == 5

    def test_flawed_transformer_fails_zero_leakage_audit(self, synthetic_ohlcv_table: pa.Table) -> None:
        """Verify FeaturePipeline detects look-ahead leakage in flawed transformer."""
        pipeline = FeaturePipeline(audit_leakage=True)
        flawed_tr = LeakageTransformer()

        with pytest.raises(LookAheadLeakageError) as exc_info:
            pipeline.transform(synthetic_ohlcv_table, [flawed_tr])

        assert "Look-ahead data leakage detected" in str(exc_info.value)
