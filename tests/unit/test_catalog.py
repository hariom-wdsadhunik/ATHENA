"""Unit tests for ATHENA v2 Research Catalog & Experiment Management Engine (ENG-14)."""

import re
from pathlib import Path

import pytest

from athena.catalog import (
    CatalogError,
    CatalogExporter,
    DuplicateDetectionEngine,
    ExperimentCatalog,
    ExperimentComparisonEngine,
    ExperimentRankingEngine,
    ExperimentRecord,
    ExperimentRegistry,
    ReproducibilityVerifier,
)
from athena.config import ExperimentConfig
from athena.orchestrator import ExperimentOrchestrator


@pytest.fixture
def sample_records() -> list[ExperimentRecord]:
    return [
        ExperimentRecord(
            experiment_id="EXP_001",
            timestamp_utc="2026-08-03T10:00:00Z",
            symbol="BTC-USDT",
            timeframe="1h",
            strategy_name="MeanReversionStrategy",
            strategy_params={"window": 20, "z_threshold": 2.0},
            validation_method="combinatorial_purged_cv",
            execution_time_seconds=1.25,
            git_commit_hash="a0dd21c",
            dataset_sha256="sha_data_111",
            config_sha256="sha_cfg_111",
            metrics={
                "sharpe_ratio": 2.15,
                "max_drawdown": -0.12,
                "cagr": 0.35,
                "win_rate": 0.58,
                "probabilistic_sharpe_ratio": 0.96,
                "is_statistically_significant": 1.0,
            },
            tags=["crypto", "mean_reversion"],
        ),
        ExperimentRecord(
            experiment_id="EXP_002",
            timestamp_utc="2026-08-03T10:05:00Z",
            symbol="ETH-USDT",
            timeframe="1h",
            strategy_name="TrendFollowingStrategy",
            strategy_params={"fast_ma": 10, "slow_ma": 50},
            validation_method="walk_forward",
            execution_time_seconds=2.10,
            git_commit_hash="a0dd21c",
            dataset_sha256="sha_data_222",
            config_sha256="sha_cfg_222",
            metrics={
                "sharpe_ratio": 1.45,
                "max_drawdown": -0.22,
                "cagr": 0.22,
                "win_rate": 0.48,
                "probabilistic_sharpe_ratio": 0.88,
                "is_statistically_significant": 0.0,
            },
            tags=["crypto", "trend"],
        ),
        ExperimentRecord(
            experiment_id="EXP_003",
            timestamp_utc="2026-08-03T10:10:00Z",
            symbol="BTC-USDT",
            timeframe="1h",
            strategy_name="MeanReversionStrategy",
            strategy_params={"window": 20, "z_threshold": 2.0},
            validation_method="combinatorial_purged_cv",
            execution_time_seconds=1.30,
            git_commit_hash="a0dd21c",
            dataset_sha256="sha_data_111",
            config_sha256="sha_cfg_111",
            metrics={
                "sharpe_ratio": 2.15,
                "max_drawdown": -0.12,
                "cagr": 0.35,
                "win_rate": 0.58,
                "probabilistic_sharpe_ratio": 0.96,
                "is_statistically_significant": 1.0,
            },
            tags=["crypto", "mean_reversion", "duplicate"],
        ),
    ]


class TestExperimentRegistry:
    def test_register_get_and_persistence(self, tmp_path: Path, sample_records: list[ExperimentRecord]) -> None:
        reg_file = tmp_path / "catalog" / "registry.json"
        registry = ExperimentRegistry(registry_file=reg_file)

        for rec in sample_records:
            registry.register(rec)

        assert registry.count() == 3
        assert registry.get("EXP_001") is not None
        assert registry.get_by_config_sha256("sha_cfg_111") is not None

        registry.save()
        assert reg_file.exists()

        # Load into new registry instance
        new_registry = ExperimentRegistry(registry_file=reg_file)
        assert new_registry.count() == 3
        assert new_registry.get("EXP_002").strategy_name == "TrendFollowingStrategy"

    def test_invalid_load_raises_catalog_error(self, tmp_path: Path) -> None:
        reg_file = tmp_path / "corrupted.json"
        reg_file.write_text("invalid json content", encoding="utf-8")

        with pytest.raises(CatalogError):
            ExperimentRegistry(registry_file=reg_file)


class TestExperimentCatalog:
    def test_search_by_string_and_regex(self, tmp_path: Path, sample_records: list[ExperimentRecord]) -> None:
        registry = ExperimentRegistry(registry_file=tmp_path / "reg1.json")
        for r in sample_records:
            registry.register(r)

        catalog = ExperimentCatalog(registry=registry)

        # Keyword search
        res_btc = catalog.search("BTC-USDT")
        assert len(res_btc) == 2

        # Regex search
        pattern = re.compile(r"trend", re.IGNORECASE)
        res_trend = catalog.search(pattern)
        assert len(res_trend) == 1
        assert res_trend[0].experiment_id == "EXP_002"

    def test_multi_criteria_filtering_and_sorting(self, tmp_path: Path, sample_records: list[ExperimentRecord]) -> None:
        registry = ExperimentRegistry(registry_file=tmp_path / "reg2.json")
        for r in sample_records:
            registry.register(r)

        catalog = ExperimentCatalog(registry=registry)

        # Filter by symbol & min sharpe
        filtered = catalog.filter(symbol="BTC-USDT", min_sharpe=2.0)
        assert len(filtered) == 2

        # Sort descending by Sharpe
        sorted_recs = catalog.sort(by="sharpe_ratio", ascending=False)
        assert sorted_recs[0].metrics["sharpe_ratio"] >= sorted_recs[-1].metrics["sharpe_ratio"]


class TestComparisonAndRankingEngines:
    def test_experiment_comparison_matrix(self, sample_records: list[ExperimentRecord]) -> None:
        engine = ExperimentComparisonEngine()
        matrix = engine.compare(sample_records[:2])

        assert len(matrix.experiment_ids) == 2
        assert len(matrix.metrics_comparison) > 0
        assert len(matrix.summary_notes) >= 2

    def test_comparison_empty_raises(self) -> None:
        engine = ExperimentComparisonEngine()
        with pytest.raises(CatalogError):
            engine.compare([])

    def test_composite_scoring_and_pareto_ranking(self, sample_records: list[ExperimentRecord]) -> None:
        engine = ExperimentRankingEngine()
        result = engine.rank(sample_records)

        assert len(result.ranked_experiments) == 3
        assert result.ranked_experiments[0].rank == 1
        assert len(result.pareto_efficient_ids) >= 1

    def test_ranking_empty_raises(self) -> None:
        engine = ExperimentRankingEngine()
        with pytest.raises(CatalogError):
            engine.rank([])


class TestDuplicateDetectionAndReproducibility:
    def test_duplicate_detection(self, sample_records: list[ExperimentRecord]) -> None:
        engine = DuplicateDetectionEngine()
        matches = engine.find_duplicates(sample_records)

        assert len(matches) >= 1
        assert matches[0].match_type == "exact_sha256"
        assert matches[0].similarity_score == 1.0

    def test_reproducibility_verifier(self, sample_records: list[ExperimentRecord]) -> None:
        verifier = ReproducibilityVerifier()
        rec1 = sample_records[0]
        rec2 = sample_records[2]  # Exact metrics match

        result = verifier.verify(rec1, rec2)
        assert result.is_reproducible is True
        assert result.max_absolute_error == 0.0


class TestCatalogExporters:
    def test_export_to_markdown_csv_html_json(self, sample_records: list[ExperimentRecord]) -> None:
        md_text = CatalogExporter.records_to_markdown(sample_records)
        assert "# ATHENA Research Catalog Export" in md_text
        assert "EXP_001" in md_text

        csv_text = CatalogExporter.records_to_csv(sample_records)
        assert "experiment_id,timestamp_utc" in csv_text
        assert "EXP_001" in csv_text

        html_text = CatalogExporter.records_to_html(sample_records)
        assert "<table>" in html_text
        assert "EXP_001" in html_text

        json_text = CatalogExporter.records_to_json(sample_records)
        assert '"experiment_id": "EXP_001"' in json_text

    def test_export_comparison_and_ranking_markdown(self, sample_records: list[ExperimentRecord]) -> None:
        comp_engine = ExperimentComparisonEngine()
        matrix = comp_engine.compare(sample_records[:2])
        comp_md = CatalogExporter.comparison_to_markdown(matrix)
        assert "# ATHENA Experiment Comparison Matrix" in comp_md

        rank_engine = ExperimentRankingEngine()
        ranking = rank_engine.rank(sample_records)
        rank_md = CatalogExporter.ranking_to_markdown(ranking)
        assert "# ATHENA Research Ranking Leaderboard" in rank_md


def test_orchestrator_catalog_auto_registration(tmp_path: Path) -> None:
    from datetime import UTC, datetime, timedelta

    import numpy as np
    import pyarrow as pa

    from athena.data.schemas import OHLCV_PYARROW_SCHEMA

    base_time = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(100)]
    symbols = ["BTC-USDT"] * 100
    closes = 100.0 + np.cumsum(np.random.normal(0, 0.5, 100))
    sample_table = pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(symbols, type=pa.string()),
            pa.array(closes - 0.1, type=pa.float64()),
            pa.array(closes + 0.5, type=pa.float64()),
            pa.array(closes - 0.5, type=pa.float64()),
            pa.array(closes, type=pa.float64()),
            pa.array(np.full(100, 10.0), type=pa.float64()),
        ],
        schema=OHLCV_PYARROW_SCHEMA,
    )

    artifacts_dir = tmp_path / "artifacts"
    orchestrator = ExperimentOrchestrator()
    config = ExperimentConfig.model_validate(
        {
            "experiment_id": "EXP_CATALOG_AUTO",
            "description": "Catalog Auto Registration Test",
            "researcher": "QuantResearcher",
            "dataset": {
                "source_uri": "scratch/demo_data.parquet",
                "symbol": "BTC-USDT",
                "start_date": "2025-01-01T00:00:00Z",
                "end_date": "2025-01-02T00:00:00Z",
                "timeframe": "1h",
            },
            "feature_pipeline": {
                "transformers": [
                    {"name": "RollingVolatilityTransformer", "parameters": {"window": 10}}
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

    res = orchestrator.run_experiment(config=config, data_table=sample_table, artifacts_dir=artifacts_dir)
    assert res.experiment_id == "EXP_CATALOG_AUTO"

    reg_file = artifacts_dir / "catalog" / "registry.json"
    assert reg_file.exists()

    registry = ExperimentRegistry(registry_file=reg_file)
    record = registry.get("EXP_CATALOG_AUTO")
    assert record is not None
    assert record.strategy_name == "MeanReversionStrategy"
    assert "sharpe_ratio" in record.metrics
