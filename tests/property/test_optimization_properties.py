"""Hypothesis Property-Based Tests for ATHENA v2 Hyperparameter Optimization Engine."""

import hypothesis.strategies as st
from hypothesis import given, settings

from athena.optimization import GridSearchOptimizer, RandomSearchOptimizer


class TestOptimizationProperties:
    """Property-based invariant verification for optimization engines."""

    @given(
        list_a=st.lists(st.integers(min_value=-100, max_value=100), min_size=1, max_size=5, unique=True),
        list_b=st.lists(st.integers(min_value=-100, max_value=100), min_size=1, max_size=5, unique=True),
    )
    @settings(max_examples=25)
    def test_grid_search_combinations_count_property(self, list_a: list[int], list_b: list[int]) -> None:
        """Property: GridSearchOptimizer evaluates exactly len(a) * len(b) combinations when early stopping is None."""
        search_space = {"a": list_a, "b": list_b}
        expected_total = len(list_a) * len(list_b)

        optimizer = GridSearchOptimizer(mode="max", early_stopping_rounds=None)
        res = optimizer.optimize(lambda p: float(p["a"] + p["b"]), search_space)

        assert res.total_trials == expected_total
        assert res.search_space_size == expected_total

    @given(
        seed=st.integers(min_value=0, max_value=2**31 - 1),
        n_iter=st.integers(min_value=1, max_value=10),
    )
    @settings(max_examples=25)
    def test_random_search_seed_determinism_property(self, seed: int, n_iter: int) -> None:
        """Property: RandomSearchOptimizer generates identical trial sequences across separate runs with identical seed."""
        search_space = {"a": list(range(50)), "b": list(range(50))}

        opt1 = RandomSearchOptimizer(n_iter=n_iter, seed=seed)
        res1 = opt1.optimize(lambda p: float(p["a"] * p["b"]), search_space)

        opt2 = RandomSearchOptimizer(n_iter=n_iter, seed=seed)
        res2 = opt2.optimize(lambda p: float(p["a"] * p["b"]), search_space)

        assert res1.best_parameters == res2.best_parameters
        assert res1.best_score == res2.best_score
        assert [t.parameters for t in res1.all_trials] == [t.parameters for t in res2.all_trials]

    @given(
        patience=st.integers(min_value=1, max_value=5),
    )
    @settings(max_examples=20)
    def test_early_stopping_patience_bound_property(self, patience: int) -> None:
        """Property: Trial count is strictly bounded by (1 + patience) when objective score remains constant."""
        search_space = {"x": list(range(50))}
        optimizer = GridSearchOptimizer(mode="max", early_stopping_rounds=patience, min_delta=0.01)

        res = optimizer.optimize(lambda p: 10.0, search_space)

        assert res.metadata["early_stopped"] is True
        assert res.total_trials == 1 + patience
