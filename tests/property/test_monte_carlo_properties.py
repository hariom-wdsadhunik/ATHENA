"""Property-based tests for Monte Carlo Validation Engine using Hypothesis."""

import numpy as np
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from athena.validation.monte_carlo import MonteCarloResampler, MonteCarloValidator


class TestMonteCarloProperties:
    """Property-based test suite for MonteCarloValidator and MonteCarloResampler invariants."""

    @given(
        seed=st.integers(min_value=0, max_value=100000),
        n_samples=st.integers(min_value=20, max_value=200),
        iterations=st.integers(min_value=10, max_value=50),
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=30)
    def test_monte_carlo_determinism_property(self, seed: int, n_samples: int, iterations: int) -> None:
        """[Determinism Invariant] Verify identical seed produces 100% bit-for-bit identical distributions."""
        np.random.seed(seed)
        returns = np.random.normal(0.001, 0.01, n_samples)

        val1 = MonteCarloValidator(iterations=iterations, random_seed=seed)
        val2 = MonteCarloValidator(iterations=iterations, random_seed=seed)

        res1 = val1.evaluate(returns)
        res2 = val2.evaluate(returns)

        assert np.array_equal(res1.return_distribution, res2.return_distribution)
        assert np.array_equal(res1.max_drawdown_distribution, res2.max_drawdown_distribution)
        assert np.array_equal(res1.sharpe_distribution, res2.sharpe_distribution)

    @given(
        seed1=st.integers(min_value=0, max_value=50000),
        seed2=st.integers(min_value=50001, max_value=100000),
        n_samples=st.integers(min_value=50, max_value=200),
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=30)
    def test_different_seeds_produce_different_distributions_property(
        self, seed1: int, seed2: int, n_samples: int
    ) -> None:
        """[Stochastic Property] Verify different seeds produce different distributions."""
        np.random.seed(123)
        returns = np.random.normal(0.001, 0.01, n_samples)

        val1 = MonteCarloValidator(iterations=50, random_seed=seed1)
        val2 = MonteCarloValidator(iterations=50, random_seed=seed2)

        res1 = val1.evaluate(returns)
        res2 = val2.evaluate(returns)

        assert not np.array_equal(res1.return_distribution, res2.return_distribution)

    @given(
        iterations=st.integers(min_value=5, max_value=100),
        n_samples=st.integers(min_value=10, max_value=100),
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=30)
    def test_distribution_length_and_no_nan_property(self, iterations: int, n_samples: int) -> None:
        """[Shape & Stability Invariants] Distribution length equals iterations; zero NaN statistics."""
        np.random.seed(42)
        returns = np.random.normal(0.001, 0.01, n_samples)

        validator = MonteCarloValidator(iterations=iterations, random_seed=42)
        res = validator.evaluate(returns)

        assert len(res.return_distribution) == iterations
        assert len(res.max_drawdown_distribution) == iterations
        assert len(res.sharpe_distribution) == iterations

        assert not np.isnan(res.return_distribution).any()
        assert not np.isnan(res.max_drawdown_distribution).any()
        assert not np.isnan(res.sharpe_distribution).any()

        # Confidence interval ordering check: ci_lower <= median <= ci_upper
        assert res.confidence_interval[0] <= res.median_return + 1e-9
        assert res.median_return <= res.confidence_interval[1] + 1e-9

    @given(
        n_samples=st.integers(min_value=10, max_value=300),
        block_len=st.integers(min_value=1, max_value=30),
    )
    @settings(deadline=None, suppress_health_check=[HealthCheck.too_slow], max_examples=30)
    def test_bootstrap_sample_length_preservation_property(self, n_samples: int, block_len: int) -> None:
        """[Length Preservation] Verify standard and stationary bootstrap preserve exact sample length."""
        rng = np.random.default_rng(42)
        returns = np.random.normal(0.001, 0.01, n_samples)

        b_resampled = MonteCarloResampler.bootstrap(returns, rng)
        assert len(b_resampled) == n_samples

        sb_resampled = MonteCarloResampler.stationary_bootstrap(returns, block_length=block_len, rng=rng)
        assert len(sb_resampled) == n_samples
