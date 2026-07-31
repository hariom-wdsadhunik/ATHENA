"""Property-based tests for ATHENA v2 feature transformers using Hypothesis."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from athena.features import (
    ATRFeatureTransformer,
    FractionalDiffTransformer,
    RollingVolatilityTransformer,
    RollingZScoreTransformer,
    RSIFeatureTransformer,
)


def make_market_table(prices: list[float]) -> pa.Table:
    """Helper to construct a valid OHLCV PyArrow table from a price list."""
    n = len(prices)
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(n)]
    symbols = ["BTC-USDT"] * n
    closes = np.array(prices, dtype=np.float64)
    highs = closes + 1.0
    lows = np.maximum(0.001, closes - 1.0)
    opens = closes - 0.1
    volumes = np.full(n, 10.0, dtype=np.float64)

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
        names=["timestamp", "symbol", "open", "high", "low", "close", "volume"],
    )


class TestFeatureTransformerProperties:
    """Property test suite covering all feature transformer invariant categories."""

    @given(prices=st.lists(st.floats(min_value=1.0, max_value=1e5, allow_nan=False, allow_infinity=False), min_size=25, max_size=100))
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=50)
    def test_shape_invariants(self, prices: list[float]) -> None:
        """[Shape Invariants] Verify output array length equals input table row count across all transformers."""
        table = make_market_table(prices)
        n = len(prices)

        tr_frac = FractionalDiffTransformer(d=0.4, lookback_window=10)
        tr_vol = RollingVolatilityTransformer(window=10)
        tr_zscore = RollingZScoreTransformer(window=10)
        tr_rsi = RSIFeatureTransformer(period=14)
        tr_atr = ATRFeatureTransformer(period=14)

        for tr in [tr_frac, tr_vol, tr_zscore, tr_rsi, tr_atr]:
            out = tr.transform(table)
            assert len(out) == n, f"Transformer {tr.name} output length {len(out)} != input length {n}"

    @given(prices=st.lists(st.floats(min_value=1.0, max_value=1e5, allow_nan=False, allow_infinity=False), min_size=30, max_size=100))
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=50)
    def test_temporal_invariants(self, prices: list[float]) -> None:
        """[Temporal Invariants] Verify initial lookback rows are strictly NaN padded."""
        table = make_market_table(prices)
        window = 10

        tr_vol = RollingVolatilityTransformer(window=window)
        out_vol = tr_vol.transform(table).to_numpy()

        # First window-1 items MUST be NaN
        assert np.all(np.isnan(out_vol[: window - 1])), f"First {window-1} rows must be NaN padding"
        # Post lookback window MUST NOT be NaN
        assert not np.isnan(out_vol[window]), f"Row at index {window} must be valid calculated value"

    @given(prices=st.lists(st.floats(min_value=1.0, max_value=1e5, allow_nan=False, allow_infinity=False), min_size=25, max_size=100))
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=50)
    def test_rsi_mathematical_invariants(self, prices: list[float]) -> None:
        """[Mathematical Invariants] Verify RSI values are strictly bounded in [0.0, 100.0]."""
        table = make_market_table(prices)
        tr_rsi = RSIFeatureTransformer(period=14)
        rsi_vals = tr_rsi.transform(table).to_numpy()

        valid_mask = ~np.isnan(rsi_vals)
        if np.any(valid_mask):
            vals = rsi_vals[valid_mask]
            assert np.all((vals >= 0.0) & (vals <= 100.0)), "RSI values must be strictly bounded in [0.0, 100.0]"

    @given(price_val=st.floats(min_value=10.0, max_value=1000.0, allow_nan=False, allow_infinity=False))
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=50)
    def test_numerical_stability_flat_series(self, price_val: float) -> None:
        """[Numerical Stability] Verify transformers handle flat price series (zero std) without crashing or div-by-zero."""
        flat_prices = [price_val] * 50
        table = make_market_table(flat_prices)

        tr_zscore = RollingZScoreTransformer(window=10)
        tr_vol = RollingVolatilityTransformer(window=10)

        zscore_vals = tr_zscore.transform(table).to_numpy()
        vol_vals = tr_vol.transform(table).to_numpy()

        valid_z = zscore_vals[~np.isnan(zscore_vals)]
        valid_v = vol_vals[~np.isnan(vol_vals)]

        # Zero std must yield zscore == 0.0, vol == 0.0
        assert np.all(valid_z == 0.0), f"Flat price series Z-score must equal 0.0, got {valid_z}"
        assert np.all(valid_v == 0.0), f"Flat price series volatility must equal 0.0, got {valid_v}"

    @given(prices=st.lists(st.floats(min_value=1.0, max_value=1e4, allow_nan=False, allow_infinity=False), min_size=20, max_size=50))
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=50)
    def test_determinism_property(self, prices: list[float]) -> None:
        """[Determinism] Verify transformation is idempotent and produces bit-identical outputs on repeated execution."""
        table = make_market_table(prices)
        tr = RollingZScoreTransformer(window=10)

        out1 = tr.transform(table).to_numpy()
        out2 = tr.transform(table).to_numpy()

        valid1 = out1[~np.isnan(out1)]
        valid2 = out2[~np.isnan(out2)]

        assert np.array_equal(valid1, valid2), "Repeated transformer executions must produce bit-identical results"
