"""Unit tests for ATHENA v2 Hyperparameter Optimization Engine."""

import pytest

from athena.config import OptimizationConfig
from athena.core.exceptions import AthenaOptimizationError
from athena.optimization import (
    BayesianOptimizer,
    GridSearchOptimizer,
    OptimizationResult,
    OptimizationTrial,
    RandomSearchOptimizer,
    SearchSpace,
    create_optimizer,
)
from athena.orchestrator import ExperimentOrchestrator


class TestOptimizationResultAndTrial:
    """Test suite for OptimizationTrial and OptimizationResult containers."""

    def test_trial_instantiation(self) -> None:
        trial = OptimizationTrial(
            trial_id=1,
            parameters={"param_a": 10},
            metric_score=1.5,
            execution_time=0.01,
            status="COMPLETE",
        )
        assert trial.trial_id == 1
        assert trial.parameters == {"param_a": 10}
        assert trial.metric_score == 1.5
        assert trial.status == "COMPLETE"

    def test_result_instantiation(self) -> None:
        trial = OptimizationTrial(
            trial_id=0,
            parameters={"x": 1.0},
            metric_score=2.5,
        )
        result = OptimizationResult(
            best_trial=trial,
            best_parameters=trial.parameters,
            best_score=trial.metric_score,
            all_trials=[trial],
            total_trials=1,
            execution_time=0.05,
            search_space_size=1,
        )
        assert result.best_score == 2.5
        assert result.best_parameters == {"x": 1.0}
        assert result.total_trials == 1


class TestSearchSpaceBuilder:
    """Test suite for SearchSpace builder and distribution parser."""

    def test_search_space_parsing(self) -> None:
        space_map = {
            "a": [1, 2, 3],
            "b": {"type": "int", "low": 10, "high": 30, "step": 10},
            "c": {"type": "float", "low": 0.0, "high": 1.0, "num": 3},
        }
        space = SearchSpace(space_map)
        assert space.grid_map["a"] == [1, 2, 3]
        assert space.grid_map["b"] == [10, 20, 30]
        assert len(space.grid_map["c"]) == 3
        assert space.calculate_total_combinations() == 27

    def test_empty_search_space_raises_exception(self) -> None:
        with pytest.raises(AthenaOptimizationError):
            SearchSpace({})

    def test_invalid_spec_type_raises_exception(self) -> None:
        with pytest.raises(AthenaOptimizationError):
            SearchSpace({"a": {"type": "unknown_type"}})


class TestGridSearchOptimizer:
    """Test suite for GridSearchOptimizer implementation."""

    def test_grid_search_maximization(self) -> None:
        def objective(params: dict[str, float]) -> float:
            # Quadratic function with max at x=3, y=4 -> 25
            return -( (params["x"] - 3) ** 2 ) - ( (params["y"] - 4) ** 2 ) + 25

        optimizer = GridSearchOptimizer(mode="max")
        search_space = {"x": [1, 2, 3, 4], "y": [2, 3, 4, 5]}
        res = optimizer.optimize(objective, search_space)

        assert res.best_parameters == {"x": 3, "y": 4}
        assert res.best_score == 25.0
        assert res.total_trials == 16

    def test_grid_search_minimization(self) -> None:
        def objective(params: dict[str, float]) -> float:
            return (params["x"] - 2) ** 2 + (params["y"] + 1) ** 2

        optimizer = GridSearchOptimizer(mode="min")
        search_space = {"x": [0, 1, 2, 3], "y": [-2, -1, 0]}
        res = optimizer.optimize(objective, search_space)

        assert res.best_parameters == {"x": 2, "y": -1}
        assert res.best_score == 0.0

    def test_grid_search_early_stopping(self) -> None:
        evaluated_count = 0

        def objective(params: dict[str, float]) -> float:
            nonlocal evaluated_count
            evaluated_count += 1
            # Flat objective score
            return 1.0

        optimizer = GridSearchOptimizer(mode="max", early_stopping_rounds=3, min_delta=0.01)
        search_space = {"x": list(range(20))}
        res = optimizer.optimize(objective, search_space)

        assert res.metadata["early_stopped"] is True
        assert len(res.all_trials) == 4  # 1 initial + 3 no-improvement rounds

    def test_grid_search_parallel_execution(self) -> None:
        def objective(params: dict[str, float]) -> float:
            return params["x"] * 2.0

        optimizer = GridSearchOptimizer(mode="max", n_jobs=2)
        search_space = {"x": [1, 2, 3, 4, 5]}
        res = optimizer.optimize(objective, search_space)

        assert res.best_parameters == {"x": 5}
        assert res.best_score == 10.0
        assert res.total_trials == 5


class TestRandomSearchOptimizer:
    """Test suite for RandomSearchOptimizer implementation."""

    def test_random_search_sampling_and_reproducibility(self) -> None:
        def objective(params: dict[str, float]) -> float:
            return params["x"] + params["y"]

        search_space = {"x": list(range(100)), "y": list(range(100))}

        opt1 = RandomSearchOptimizer(n_iter=10, seed=123)
        res1 = opt1.optimize(objective, search_space)

        opt2 = RandomSearchOptimizer(n_iter=10, seed=123)
        res2 = opt2.optimize(objective, search_space)

        assert res1.best_parameters == res2.best_parameters
        assert [t.parameters for t in res1.all_trials] == [t.parameters for t in res2.all_trials]


class TestBayesianOptimizerStub:
    """Test suite for BayesianOptimizer stub interface."""

    def test_bayesian_stub_raises_not_implemented(self) -> None:
        optimizer = BayesianOptimizer()
        with pytest.raises(NotImplementedError, match="ENG-16"):
            optimizer.optimize(lambda p: 1.0, {"x": [1, 2]})


class TestOptimizerRegistryAndFactory:
    """Test suite for OPTIMIZER_REGISTRY and create_optimizer factory."""

    def test_create_optimizer_from_config(self) -> None:
        config = OptimizationConfig(
            method="grid",
            search_space={"param_a": [1, 2]},
            n_jobs=2,
            early_stopping_rounds=5,
        )
        opt = create_optimizer(config)
        assert isinstance(opt, GridSearchOptimizer)
        assert opt.n_jobs == 2
        assert opt.early_stopping_rounds == 5

    def test_create_random_optimizer(self) -> None:
        config = {"method": "random", "n_iter": 15, "seed": 99}
        opt = create_optimizer(config)
        assert isinstance(opt, RandomSearchOptimizer)
        assert opt.n_iter == 15
        assert opt.seed == 99

    def test_unregistered_method_raises_exception(self) -> None:
        with pytest.raises(AthenaOptimizationError):
            create_optimizer({"method": "unsupported_method"})


class TestOrchestratorOptimizationIntegration:
    """Test suite for ExperimentOrchestrator integration with Optimization Engine."""

    def test_orchestrator_hyperparameter_optimization_flow(self, tmp_path: pytest.TempPathFactory) -> None:
        # Create minimal synthetic experiment config with optimization section
        config_dict = {
            "experiment_id": "EXP-OPT-TEST-01",
            "researcher": "Quant Lead",
            "dataset": {
                "symbol": "BTC-USDT",
                "timeframe": "1m",
                "start_date": "2025-01-01T00:00:00Z",
                "end_date": "2025-01-02T00:00:00Z",
                "source_uri": "data/cleaned/btc_1m.parquet",
            },
            "feature_pipeline": {
                "transformers": [
                    {"name": "RollingZScoreTransformer", "parameters": {"window": 20}}
                ]
            },
            "strategy": {
                "class_name": "MeanReversionStrategy",
                "parameters": {"entry_threshold": 2.0},
            },
            "simulation": {"initial_capital": 100000.0},
            "validation": {"mode": "statistical"},
            "optimization": {
                "method": "grid",
                "search_space": {
                    "entry_threshold": [1.5, 2.0, 2.5]
                },
                "metric_name": "sharpe_ratio",
                "mode": "max",
            },
        }

        # Create dummy parquet dataset for test execution
        from datetime import UTC, datetime, timedelta

        import pyarrow as pa
        import pyarrow.parquet as pq

        start_dt = datetime(2025, 1, 1, 0, 0, 0, tzinfo=UTC)
        timestamps = [start_dt + timedelta(minutes=i) for i in range(100)]
        table = pa.Table.from_pydict(
            {
                "timestamp": pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
                "symbol": pa.array(["BTC-USDT"] * 100, type=pa.string()),
                "open": pa.array([100.0 + i * 0.1 for i in range(100)], type=pa.float64()),
                "high": pa.array([101.0 + i * 0.1 for i in range(100)], type=pa.float64()),
                "low": pa.array([99.0 + i * 0.1 for i in range(100)], type=pa.float64()),
                "close": pa.array([100.5 + i * 0.1 for i in range(100)], type=pa.float64()),
                "volume": pa.array([1000.0 for _ in range(100)], type=pa.float64()),
            }
        )

        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        dataset_path = data_dir / "btc_1m.parquet"
        pq.write_table(table, dataset_path)
        config_dict["dataset"]["source_uri"] = str(dataset_path)

        orchestrator = ExperimentOrchestrator()
        result = orchestrator.run_experiment(config=config_dict, data_table=table, artifacts_dir=str(tmp_path / "artifacts"))

        assert result.experiment_id == "EXP-OPT-TEST-01"
        assert "entry_threshold" in result.configuration["strategy"]["parameters"]
        assert result.configuration["strategy"]["parameters"]["entry_threshold"] in [1.5, 2.0, 2.5]
