"""Property-based tests for Combinatorial Purged Cross-Validation (CPCV) using Hypothesis."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pyarrow as pa
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from athena.validation.cross_val import CPCVSplitter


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


class TestCPCVProperties:
    """Property-based test suite for CPCVSplitter invariants."""

    @given(
        total_rows=st.integers(min_value=500, max_value=2000),
        purge_window=st.integers(min_value=1, max_value=20),
        embargo_window=st.integers(min_value=1, max_value=20),
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=30)
    def test_cpcv_purge_and_embargo_isolation_property(
        self, total_rows: int, purge_window: int, embargo_window: int
    ) -> None:
        """[Purge & Embargo Invariants] Verify train indices never overlap test, purge, or embargo zones."""
        table = make_sample_table(total_rows)
        splitter = CPCVSplitter(
            n_splits=5,
            k_test_folds=2,
            purge_window=purge_window,
            embargo_window=embargo_window,
        )

        splits = splitter.generate_splits(table)
        assert len(splits) == 10  # C(5, 2) = 10

        fold_size = total_rows // 5
        fold_bounds = [(i * fold_size, (i + 1) * fold_size if i < 4 else total_rows) for i in range(5)]

        for s in splits:
            # 1. No train/test overlap
            overlap = np.intersect1d(s.train_indices, s.test_indices)
            assert len(overlap) == 0, f"Train and test overlap in combination {s.combination_id}"

            # 2. Embargo & Purge correctness
            for f_idx in s.test_fold_indices:
                f_start, f_end = fold_bounds[f_idx]
                p_start = max(0, f_start - purge_window)
                e_end = min(total_rows, f_end + embargo_window)

                # Purge zone check
                purge_overlap = np.intersect1d(s.train_indices, np.arange(p_start, f_start))
                assert len(purge_overlap) == 0, f"Train indices contain purged bars in combination {s.combination_id}"

                # Embargo zone check
                embargo_overlap = np.intersect1d(s.train_indices, np.arange(f_end, e_end))
                assert len(embargo_overlap) == 0, f"Train indices contain embargoed bars in combination {s.combination_id}"

    @given(
        total_rows=st.integers(min_value=500, max_value=1500),
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=30)
    def test_cpcv_determinism_property(self, total_rows: int) -> None:
        """[Determinism Invariant] Verify repeated CPCV split generation yields identical index arrays."""
        table = make_sample_table(total_rows)
        splitter = CPCVSplitter(n_splits=5, k_test_folds=2, purge_window=5, embargo_window=5)

        splits1 = splitter.generate_splits(table)
        splits2 = splitter.generate_splits(table)

        assert len(splits1) == len(splits2)
        for s1, s2 in zip(splits1, splits2, strict=True):
            assert s1.combination_id == s2.combination_id
            assert s1.test_fold_indices == s2.test_fold_indices
            assert np.array_equal(s1.train_indices, s2.train_indices)
            assert np.array_equal(s1.test_indices, s2.test_indices)
