"""Property-based tests for ATHENA v2 domain models using Hypothesis."""

from datetime import UTC, datetime

import pyarrow as pa
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from athena.models import Candle, Signal
from athena.strategy.base import SignalDataFrame


class TestDomainModelProperties:
    """Property test suite for canonical domain model invariants."""

    @given(
        open_price=st.floats(min_value=0.01, max_value=1e6, allow_nan=False, allow_infinity=False),
        price_spread=st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False),
        volume=st.floats(min_value=0.0, max_value=1e8, allow_nan=False, allow_infinity=False),
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=50)
    def test_candle_domain_invariants(self, open_price: float, price_spread: float, volume: float) -> None:
        """[Domain Invariants] Verify Candle instantiation enforces price ordering and immutability."""
        close_price = open_price + price_spread
        high_price = close_price + price_spread
        low_price = max(0.001, open_price - price_spread)

        candle = Candle(
            timestamp=datetime.now(UTC),
            symbol="BTC-USDT",
            open=open_price,
            high=high_price,
            low=low_price,
            close=close_price,
            volume=volume,
        )

        assert candle.high >= max(candle.open, candle.close)
        assert candle.low <= min(candle.open, candle.close)
        assert candle.open > 0.0

        # Immutability check
        with pytest.raises(ValidationError):
            candle.open = 999.0  # type: ignore[misc]

    @given(weight=st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False))
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=50)
    def test_signal_valid_weight_bounds_property(self, weight: float) -> None:
        """[Mathematical Invariants] Verify Signal accepts all valid target weights in [-1.0, 1.0]."""
        sig = Signal(timestamp=datetime.now(UTC), symbol="BTC-USDT", weight=weight)
        assert -1.0 <= sig.weight <= 1.0

    @given(
        invalid_weight=st.one_of(
            st.floats(min_value=1.0001, max_value=1e6, allow_nan=False, allow_infinity=False),
            st.floats(min_value=-1e6, max_value=-1.0001, allow_nan=False, allow_infinity=False),
        )
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=50)
    def test_signal_invalid_weight_bounds_property(self, invalid_weight: float) -> None:
        """[Mathematical Invariants] Verify Signal rejects any target weight strictly outside [-1.0, 1.0]."""
        with pytest.raises(ValidationError):
            Signal(timestamp=datetime.now(UTC), symbol="BTC-USDT", weight=invalid_weight)

    @given(
        weights=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=1,
            max_size=50,
        )
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=50)
    def test_signal_dataframe_shape_and_bounds_property(self, weights: list[float]) -> None:
        """[Shape Invariants] Verify SignalDataFrame row count matches PyArrow table row count."""
        n = len(weights)
        now = datetime.now(UTC)
        table = pa.Table.from_arrays(
            [
                pa.array([now] * n, type=pa.timestamp("ns", tz="UTC")),
                pa.array(["BTC-USDT"] * n, type=pa.string()),
                pa.array(weights, type=pa.float64()),
            ],
            names=["timestamp", "symbol", "weight"],
        )
        sdf = SignalDataFrame(table)
        assert sdf.num_rows == n
