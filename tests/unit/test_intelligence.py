"""Unit tests for ATHENA v2 Research Intelligence & Alpha Discovery Engine (ENG-15)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from athena.catalog import ExperimentCatalog, ExperimentRecord, ExperimentRegistry
from athena.config import ExperimentConfig
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.intelligence import (
    ExperimentRecommender,
    HypothesisGenerator,
    MarketRegimeRobustnessEngine,
    ParameterSensitivityEngine,
    PermutationImportanceEngine,
    ResearchLeaderboard,
    ShapAdapter,
)
from athena.orchestrator import ExperimentOrchestrator


@pytest.fixture
def sample_market_data() -> pa.Table:
    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(100)]
    symbols = ["BTC-USDT"] * 100

    np.random.seed(42)
    closes = 100.0 + np.cumsum(np.random.normal(0, 0.5, 100))
    highs = closes + 0.5
    lows = closes - 0.5
    opens = closes - 0.1
    volumes = np.full(100, 10.0)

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


@pytest.fixture
def sample_config() -> ExperimentConfig:
    return ExperimentConfig.model_validate(
        {
            "experiment_id": "EXP_INTEL_TEST",
            "description": "Research Intelligence Unit Test Config",
            "researcher": "QuantResearcher",
            "dataset": {
                "source_uri": "scratch/demo.parquet",
                "symbol": "BTC-USDT",
                "start_date": "2025-01-01T00:00:00Z",
                "end_date": "2025-01-02T00:00:00Z",
                "timeframe": "1h",
            },
            "feature_pipeline": {
                "transformers": [
                    {"name": "RollingVolatilityTransformer", "parameters": {"window": 10}},
                    {"name": "RSIFeatureTransformer", "parameters": {"period": 14}},
                ]
            },
            "strategy": {
                "class_name": "MeanReversionStrategy",
                "parameters": {"zscore_col": "vol_std_10", "entry_threshold": 1.5},
            },
            "simulation": {"initial_capital": 100000.0},
            "validation": {"mode": "cpcv"},
        }
    )


@pytest.fixture
def sample_catalog_records() -> list[ExperimentRecord]:
    return [
        ExperimentRecord(
            experiment_id="EXP_CAT_001",
            timestamp_utc="2026-08-03T10:00:00Z",
            symbol="BTC-USDT",
            timeframe="1h",
            strategy_name="MeanReversionStrategy",
            strategy_params={"zscore_col": "vol_std_10", "entry_threshold": 1.5},
            validation_method="cpcv",
            execution_time_seconds=1.2,
            git_commit_hash="a0dd21c",
            dataset_sha256="sha_data",
            config_sha256="sha_cfg_1",
            metrics={
                "sharpe_ratio": 2.10,
                "probabilistic_sharpe_ratio": 0.95,
                "deflated_sharpe_ratio": 0.92,
                "is_statistically_significant": 1.0,
            },
            tags=["crypto"],
        ),
        ExperimentRecord(
            experiment_id="EXP_CAT_002",
            timestamp_utc="2026-08-03T10:05:00Z",
            symbol="BTC-USDT",
            timeframe="1h",
            strategy_name="TrendFollowingStrategy",
            strategy_params={"feature_col": "rsi_14"},
            validation_method="walk_forward",
            execution_time_seconds=1.8,
            git_commit_hash="a0dd21c",
            dataset_sha256="sha_data",
            config_sha256="sha_cfg_2",
            metrics={
                "sharpe_ratio": 1.20,
                "probabilistic_sharpe_ratio": 0.85,
                "deflated_sharpe_ratio": 0.80,
                "is_statistically_significant": 0.0,
            },
            tags=["crypto"],
        ),
    ]


class TestFeatureImportanceEngine:
    def test_permutation_importance_calculation(
        self,
        sample_config: ExperimentConfig,
        sample_market_data: pa.Table,
    ) -> None:
        orchestrator = ExperimentOrchestrator()
        engine = PermutationImportanceEngine(num_permutations=2, seed=42)

        res = engine.compute_importance(orchestrator, sample_config, sample_market_data)

        assert res.metric_name == "sharpe_ratio"
        assert len(res.feature_names) >= 2
        assert "vol_std_10" in res.importance_scores
        assert "mom_rsi_14" in res.importance_scores

    def test_shap_adapter(self) -> None:
        adapter = ShapAdapter()
        res = adapter.compute_shap_values([[1.0, 2.0], [3.0, 4.0]], ["f1", "f2"])

        assert len(res.feature_names) == 2
        assert len(res.summary_notes) >= 1


class TestSensitivityAndRobustnessEngines:
    def test_parameter_sensitivity_sweep(
        self,
        sample_config: ExperimentConfig,
        sample_market_data: pa.Table,
    ) -> None:
        orchestrator = ExperimentOrchestrator()
        engine = ParameterSensitivityEngine(perturbation_pct=0.20, steps=3)

        curve = engine.evaluate_sensitivity(
            orchestrator, sample_config, sample_market_data, target_param="entry_threshold"
        )

        assert curve.parameter_name == "entry_threshold"
        assert len(curve.points) == 3
        assert 0.0 <= curve.stability_score <= 1.0

    def test_market_regime_robustness(
        self,
        sample_config: ExperimentConfig,
        sample_market_data: pa.Table,
    ) -> None:
        orchestrator = ExperimentOrchestrator()
        engine = MarketRegimeRobustnessEngine(noise_std_pct=0.005, seed=42)

        res = engine.evaluate_robustness(orchestrator, sample_config, sample_market_data)

        assert res.baseline_sharpe is not None
        assert 0.0 <= res.robustness_score <= 1.0
        assert len(res.notes) >= 3


class TestDiscoveryAndLeaderboardEngines:
    def test_hypothesis_generation(
        self,
        sample_catalog_records: list[ExperimentRecord],
    ) -> None:
        registry = ExperimentRegistry()
        for r in sample_catalog_records:
            registry.register(r)
        catalog = ExperimentCatalog(registry=registry)

        generator = HypothesisGenerator()
        hypotheses = generator.generate_hypotheses(catalog=catalog, target_symbol="BTC-USDT", top_k=2)

        assert len(hypotheses) >= 1
        assert hypotheses[0].target_symbol == "BTC-USDT"
        assert hypotheses[0].expected_information_gain > 0.0

    def test_experiment_recommender(
        self,
        sample_catalog_records: list[ExperimentRecord],
    ) -> None:
        registry = ExperimentRegistry()
        for r in sample_catalog_records:
            registry.register(r)
        catalog = ExperimentCatalog(registry=registry)

        recommender = ExperimentRecommender()
        plan = recommender.recommend_experiments(catalog=catalog, target_symbol="BTC-USDT", budget=2)

        assert len(plan.hypotheses) >= 1
        assert len(plan.priority_order) == len(plan.hypotheses)

    def test_research_leaderboard(
        self,
        tmp_path: Path,
        sample_catalog_records: list[ExperimentRecord],
    ) -> None:
        reg_file = tmp_path / "leaderboard_reg.json"
        registry = ExperimentRegistry(registry_file=reg_file)
        registry.clear()
        for r in sample_catalog_records:
            registry.register(r)
        catalog = ExperimentCatalog(registry=registry)

        leaderboard = ResearchLeaderboard()
        entries = leaderboard.build_leaderboard(catalog=catalog)

        assert len(entries) == 2
        assert entries[0].rank == 1
        assert entries[0].confidence_score >= entries[1].confidence_score
