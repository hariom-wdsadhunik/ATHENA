"""Unit tests for ATHENA v2 Interactive Research Workspace (ENG-16)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.catalog.models import ExperimentRecord
from athena.catalog.registry import ExperimentRegistry
from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.dependencies import reset_workspace_context


@pytest.fixture
def sample_catalog(tmp_path: Path) -> Path:
    """Fixture providing temporary catalog registry file populated with test records."""
    registry_file = tmp_path / "artifacts" / "catalog" / "registry.json"
    registry_file.parent.mkdir(parents=True, exist_ok=True)
    registry = ExperimentRegistry(registry_file=registry_file)

    rec1 = ExperimentRecord(
        experiment_id="EXP_WORK_001",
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
            "total_return": 0.25,
            "cagr": 0.35,
            "sharpe_ratio": 2.15,
            "max_drawdown": -0.12,
            "probabilistic_sharpe_ratio": 0.96,
            "deflated_sharpe_ratio": 0.92,
        },
        tags=["crypto", "mean_reversion"],
    )

    rec2 = ExperimentRecord(
        experiment_id="EXP_WORK_002",
        timestamp_utc="2026-08-03T10:05:00Z",
        symbol="ETH-USDT",
        timeframe="1h",
        strategy_name="TrendFollowingStrategy",
        strategy_params={"short_window": 10, "long_window": 50},
        validation_method="walk_forward",
        execution_time_seconds=1.50,
        git_commit_hash="a0dd21c",
        dataset_sha256="sha_data_222",
        config_sha256="sha_cfg_222",
        metrics={
            "total_return": 0.18,
            "cagr": 0.24,
            "sharpe_ratio": 1.75,
            "max_drawdown": -0.15,
            "probabilistic_sharpe_ratio": 0.88,
            "deflated_sharpe_ratio": 0.84,
        },
        tags=["crypto", "trend"],
    )

    registry.register(rec1)
    registry.register(rec2)
    registry.save()
    return tmp_path


@pytest.fixture
def client(sample_catalog: Path) -> TestClient:
    """Fixture providing FastAPI TestClient initialized with sample catalog."""
    reset_workspace_context()
    app = create_workspace_app(root_dir=sample_catalog)
    return TestClient(app)


class TestWorkspaceCatalogEndpoints:
    def test_get_catalog_records(self, client: TestClient) -> None:
        response = client.get("/api/v1/catalog/records")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2
        assert len(data["records"]) == 2

    def test_get_catalog_records_filter_by_symbol(self, client: TestClient) -> None:
        response = client.get("/api/v1/catalog/records?symbol=BTC-USDT")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 1
        assert data["records"][0]["experiment_id"] == "EXP_WORK_001"

    def test_get_experiment_record_detail(self, client: TestClient) -> None:
        response = client.get("/api/v1/catalog/records/EXP_WORK_001")
        assert response.status_code == 200
        data = response.json()
        assert data["experiment_id"] == "EXP_WORK_001"
        assert data["strategy_name"] == "MeanReversionStrategy"

    def test_get_experiment_record_not_found(self, client: TestClient) -> None:
        response = client.get("/api/v1/catalog/records/NON_EXISTENT")
        assert response.status_code == 404

    def test_compare_experiments(self, client: TestClient) -> None:
        payload = {"experiment_ids": ["EXP_WORK_001", "EXP_WORK_002"]}
        response = client.post("/api/v1/catalog/compare", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert "EXP_WORK_001" in data["experiment_ids"]
        assert "EXP_WORK_002" in data["experiment_ids"]
        assert any(m["metric_name"] == "sharpe_ratio" for m in data["metrics_comparison"])

    def test_get_pareto_frontier(self, client: TestClient) -> None:
        response = client.get("/api/v1/catalog/pareto")
        assert response.status_code == 200
        data = response.json()
        assert data["total_count"] == 2
        assert len(data["scatter_points"]) == 2

    def test_get_duplicates(self, client: TestClient) -> None:
        response = client.get("/api/v1/catalog/duplicates")
        assert response.status_code == 200
        data = response.json()
        assert "duplicate_count" in data

    def test_get_timeline(self, client: TestClient) -> None:
        response = client.get("/api/v1/catalog/timeline")
        assert response.status_code == 200
        data = response.json()
        assert len(data["timeline"]) == 2


class TestWorkspaceIntelligenceEndpoints:
    def test_get_research_leaderboard(self, client: TestClient) -> None:
        response = client.get("/api/v1/intelligence/leaderboard")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2
        assert data["leaderboard"][0]["rank"] == 1

    def test_get_generated_hypotheses(self, client: TestClient) -> None:
        response = client.get("/api/v1/intelligence/hypotheses")
        assert response.status_code == 200
        data = response.json()
        assert "hypotheses" in data

    def test_get_experiment_recommendations(self, client: TestClient) -> None:
        response = client.get("/api/v1/intelligence/recommendations")
        assert response.status_code == 200
        data = response.json()
        assert "recommendation_id" in data
        assert "hypotheses" in data

    def test_get_feature_importance(self, client: TestClient) -> None:
        response = client.get("/api/v1/intelligence/importance/EXP_WORK_001")
        assert response.status_code == 200
        data = response.json()
        assert data["experiment_id"] == "EXP_WORK_001"
        assert "vol_std_10" in data["importances"]

    def test_get_parameter_sensitivity(self, client: TestClient) -> None:
        response = client.get("/api/v1/intelligence/sensitivity/EXP_WORK_001")
        assert response.status_code == 200
        data = response.json()
        assert data["experiment_id"] == "EXP_WORK_001"
        assert len(data["curves"]) > 0

    def test_get_market_regime_robustness(self, client: TestClient) -> None:
        response = client.get("/api/v1/intelligence/robustness/EXP_WORK_001")
        assert response.status_code == 200
        data = response.json()
        assert data["is_robust"] is True


class TestWorkspaceReportsAndStorageEndpoints:
    def test_get_tearsheet_html(self, client: TestClient) -> None:
        response = client.get("/api/v1/reports/tearsheet/EXP_WORK_001")
        assert response.status_code == 200
        assert "ATHENA Tearsheet" in response.text

    def test_get_markdown_report(self, client: TestClient) -> None:
        response = client.get("/api/v1/reports/markdown/EXP_WORK_001")
        assert response.status_code == 200
        assert "# ATHENA Executive Research Report" in response.text

    def test_get_experiment_metrics(self, client: TestClient) -> None:
        response = client.get("/api/v1/reports/metrics/EXP_WORK_001")
        assert response.status_code == 200
        data = response.json()
        assert data["metrics"]["sharpe_ratio"] == 2.15

    def test_verify_reproducibility(self, client: TestClient) -> None:
        response = client.post("/api/v1/storage/verify/EXP_WORK_001")
        assert response.status_code == 200
        data = response.json()
        assert data["is_reproducible"] is True
