"""Property-based tests for Walk Forward Validation Engine using Hypothesis."""

from datetime import UTC, datetime, timedelta

import pyarrow as pa
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from athena.validation.walk_forward import WalkForwardValidator, WalkForwardWindowType


def make_sample_table(n: int) -> pa.Table:
    """Helper creating a minimal PyArrow table of length n."""
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(n)]
    symbols = ["BTC-USDT"] * n
    closes = [100.0 + (i * 0.01) for i in range(n)]

    return pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(symbols, type=pa.string()),
            pa.array(closes, type=pa.float64()),
        ],
        names=["timestamp", "symbol", "close"],
    )


class TestWalkForwardProperties:
    """Property-based test suite for WalkForwardValidator invariants."""

    @given(
        train_window=st.integers(min_value=100, max_value=500),
        test_window=st.integers(min_value=50, max_value=200),
        step_size=st.integers(min_value=50, max_value=200),
        extra_rows=st.integers(min_value=0, max_value=1000),
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=30)
    def test_walk_forward_temporal_isolation_property(
        self, train_window: int, test_window: int, step_size: int, extra_rows: int
    ) -> None:
        """[Temporal Invariants] Verify max(train_end) <= test_start for all generated splits."""
        total_rows = train_window + test_window + extra_rows
        table = make_sample_table(total_rows)

        validator = WalkForwardValidator(
            window_type=WalkForwardWindowType.ROLLING,
            train_window_size=train_window,
            test_window_size=test_window,
            step_size=step_size,
        )

        splits = validator.generate_splits(table)

        for s in splits:
            assert s.train_end <= s.test_start, f"Train end {s.train_end} must be <= test start {s.test_start}"
            assert s.train_table.num_rows == s.train_end - s.train_start
            assert s.test_table.num_rows == s.test_end - s.test_start

    @given(
        total_rows=st.integers(min_value=1000, max_value=3000),
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=30)
    def test_walk_forward_determinism_property(self, total_rows: int) -> None:
        """[Determinism] Verify repeated split generation on identical table produces identical bounds."""
        table = make_sample_table(total_rows)
        validator = WalkForwardValidator(
            window_type=WalkForwardWindowType.ANCHORED,
            train_window_size=500,
            test_window_size=200,
            step_size=200,
        )

        splits1 = validator.generate_splits(table)
        splits2 = validator.generate_splits(table)

        assert len(splits1) == len(splits2)
        for s1, s2 in zip(splits1, splits2, strict=True):
            assert s1.train_start == s2.train_start
            assert s1.train_end == s2.train_end
            assert s1.test_start == s2.test_start
            assert s1.test_end == s2.test_end
