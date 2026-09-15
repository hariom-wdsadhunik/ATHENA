"""Focused unit & regression tests for Dataset Corpus Formalization and Research Safety Firewall (TASK-03)."""

import time
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.core.exceptions import DataIngestionError, DatasetUnavailableError
from athena.datasets.models import (
    CorpusManifest,
    DatasetAvailabilityStatus,
    DatasetMetadata,
)
from athena.datasets.service import DatasetService
from athena.models.research_job import ResearchJobStatus
from athena.research.execution import ResearchExecutionEngine
from athena.research.r001.data_contract import R001DataContract
from athena.research.r002.orchestrator import CONFIRMATORY_DATASET_IDS, SECONDARY_4H_DATASET_IDS
from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.routes import datasets as datasets_route_module


@pytest.fixture
def service() -> DatasetService:
    """Provide DatasetService against repository datasets directory."""
    return DatasetService(base_dir=Path("datasets"))


@pytest.fixture
def api_client() -> Generator[TestClient, None, None]:
    """Provide TestClient against workspace application with canonical dataset service."""
    orig_service = datasets_route_module.service
    datasets_route_module.service = DatasetService(base_dir=Path("datasets"))
    app = create_workspace_app()
    try:
        yield TestClient(app)
    finally:
        datasets_route_module.service = orig_service


def test_available_dataset_accepted_and_research_eligible(service: DatasetService) -> None:
    """Verify an available valid dataset is accepted by research validation."""
    meta = service.validate_for_research("DS_000001")
    assert isinstance(meta, DatasetMetadata)
    assert meta.dataset_id == "DS_000001"
    assert meta.symbol == "XAUUSD"
    assert meta.timeframe == "1m"
    assert meta.status == DatasetAvailabilityStatus.AVAILABLE
    assert meta.research_eligible is True
    assert meta.rows > 0


def test_unavailable_dataset_rejected_by_firewall(service: DatasetService) -> None:
    """Verify all 6 unavailable combinations are rejected with explicit diagnostic context."""
    unavailable_queries = [
        ("EURUSD_15M", "EURUSD", "15m"),
        ("EURUSD_1H", "EURUSD", "1h"),
        ("EURUSD_4H", "EURUSD", "4h"),
        ("GBPUSD_1M", "GBPUSD", "1m"),
        ("USDJPY_1M", "USDJPY", "1m"),
        ("USDJPY_5M", "USDJPY", "5m"),
    ]

    for query, expected_sym, expected_tf in unavailable_queries:
        with pytest.raises(DatasetUnavailableError) as exc_info:
            service.validate_for_research(query)

        err = exc_info.value
        assert err.context["symbol"] == expected_sym
        assert err.context["timeframe"] == expected_tf
        assert err.context["status"] == DatasetAvailabilityStatus.UNAVAILABLE.value
        assert err.context["reason"] == "SOURCE_EXPORT_MISSING"
        assert "remediation" in err.context
        assert "unavailable" in str(err).lower()


def test_unknown_dataset_rejected(service: DatasetService) -> None:
    """Verify completely unknown dataset ID is rejected cleanly."""
    with pytest.raises(DatasetUnavailableError) as exc_info:
        service.validate_for_research("DS_999999")

    err = exc_info.value
    assert err.context["dataset_id"] == "DS_999999"
    assert err.context["status"] == DatasetAvailabilityStatus.MISSING.value
    assert err.context["reason"] == "DATASET_NOT_REGISTERED"


def test_zero_byte_placeholder_cannot_be_imported(tmp_path: Path) -> None:
    """Verify zero-byte placeholder CSV file cannot be imported into dataset registry."""
    zero_file = tmp_path / "zero_bytes.csv"
    zero_file.write_bytes(b"")

    svc = DatasetService(base_dir=tmp_path)
    with pytest.raises(DataIngestionError) as exc_info:
        svc.import_dataset(
            source_path=zero_file,
            symbol="EURUSD",
            timeframe="15m",
        )

    assert "empty (0 bytes)" in str(exc_info.value)


def test_no_dataset_substitution_occurs(service: DatasetService) -> None:
    """Verify requesting an unavailable cell does not substitute an available sibling timeframe."""
    cell_15m = service.get_corpus_cell("EURUSD", "15m")
    assert cell_15m is not None
    assert cell_15m.status == DatasetAvailabilityStatus.UNAVAILABLE
    assert cell_15m.dataset_id is None
    assert cell_15m.research_eligible is False

    # Check available sibling exists independently
    cell_5m = service.get_corpus_cell("EURUSD", "5m")
    assert cell_5m is not None
    assert cell_5m.status == DatasetAvailabilityStatus.AVAILABLE
    assert cell_5m.dataset_id == "DS_000008"
    assert cell_5m.research_eligible is True


def test_research_execution_firewall_fails_closed_on_unavailable_dataset() -> None:
    """Verify ResearchExecutionEngine fails closed when an unavailable dataset is requested."""
    engine = ResearchExecutionEngine()
    req = {
        "question": "Hypothesis on unavailable dataset",
        "dataset_id": "EURUSD_15M",
        "strategy_name": "MeanReversionStrategy",
        "max_experiments": 5,
        "parameters": [],
    }

    job = engine.submit_job(req)

    # Wait up to 5 seconds for execution loop to transition
    max_wait = 5.0
    start = time.time()
    final_job = None
    while time.time() - start < max_wait:
        final_job = engine.get_job(job.job_id)
        if final_job and final_job.status == ResearchJobStatus.FAILED:
            break
        time.sleep(0.1)

    assert final_job is not None
    assert final_job.status == ResearchJobStatus.FAILED
    assert final_job.progress.completed_experiments == 0
    assert "firewall rejected" in (final_job.progress.error_message or "")


def test_all_18_valid_datasets_remain_valid(service: DatasetService) -> None:
    """Verify all 18 canonical datasets (DS_000001 through DS_000018) are present and valid."""
    for i in range(1, 19):
        ds_id = f"DS_{i:06d}"
        meta = service.get_dataset(ds_id)
        assert meta is not None, f"Dataset {ds_id} not found"
        assert meta.status == DatasetAvailabilityStatus.AVAILABLE
        assert meta.research_eligible is True
        assert meta.rows > 0

        # Physical files verification
        parquet_path = service.storage.base_dir / meta.parquet_file
        raw_path = service.storage.base_dir / meta.source_file
        assert parquet_path.is_file() and parquet_path.stat().st_size > 0
        assert raw_path.is_file() and raw_path.stat().st_size > 0


def test_r001_and_r002_dataset_references_unchanged() -> None:
    """Verify R001 data contract and R002 dataset constant sets are unchanged."""
    # R001 contract verification
    r001_contract = R001DataContract()
    ref = r001_contract.verify_dataset("DS_000001", expected_symbol="XAUUSD")
    assert ref.dataset_id == "DS_000001"
    assert ref.symbol == "XAUUSD"

    # R002 dataset sets verification
    assert len(CONFIRMATORY_DATASET_IDS) == 11
    assert "DS_METALS_XAUUSD_1M_V1" in CONFIRMATORY_DATASET_IDS
    assert "DS_FOREX_EURUSD_1M_V3" in CONFIRMATORY_DATASET_IDS

    assert len(SECONDARY_4H_DATASET_IDS) == 3
    assert "DS_METALS_XAUUSD_4H_V5" in SECONDARY_4H_DATASET_IDS
    assert "DS_FOREX_GBPUSD_4H_V4" in SECONDARY_4H_DATASET_IDS
    assert "DS_FOREX_USDJPY_4H_V4" in SECONDARY_4H_DATASET_IDS


def test_corpus_manifest_serialization_roundtrip(service: DatasetService) -> None:
    """Verify CorpusManifest and CorpusCellStatus serialize and deserialize cleanly."""
    manifest = service.get_corpus_manifest()
    d = manifest.to_dict()

    assert isinstance(d, dict)
    assert d["total_intended"] == 24
    assert d["available_count"] == 18
    assert d["unavailable_count"] == 6

    # Roundtrip validation
    reconstructed = CorpusManifest.model_validate(d)
    assert reconstructed.total_intended == 24
    assert len(reconstructed.cells) == 24
    assert reconstructed.available_count == 18


def test_corpus_matrix_counts_are_exact(service: DatasetService) -> None:
    """Verify exact target matrix breakdown: 24 total, 18 available, 6 unavailable, 0 invalid."""
    manifest = service.get_corpus_manifest()

    assert manifest.total_intended == 24
    assert manifest.available_count == 18
    assert manifest.unavailable_count == 6
    assert manifest.invalid_count == 0
    assert manifest.deferred_count == 0
    assert manifest.research_eligible_count == 18

    # Detailed cell breakdown
    symbols = {"XAUUSD", "EURUSD", "GBPUSD", "USDJPY"}
    timeframes = {"1m", "5m", "15m", "1h", "4h", "1d"}

    seen_pairs: set[tuple[str, str]] = set()
    for cell in manifest.cells:
        pair = (cell.symbol, cell.timeframe)
        assert pair not in seen_pairs, f"Duplicate matrix cell: {pair}"
        seen_pairs.add(pair)
        assert cell.symbol in symbols
        assert cell.timeframe in timeframes

    assert len(seen_pairs) == 24


def test_corpus_api_endpoint(api_client: TestClient) -> None:
    """Verify /api/v1/datasets/corpus REST API returns authoritative corpus manifest."""
    res = api_client.get("/api/v1/datasets/corpus")
    assert res.status_code == 200
    data = res.json()

    assert data["total_intended"] == 24
    assert data["available_count"] == 18
    assert data["unavailable_count"] == 6
    assert data["research_eligible_count"] == 18
    assert len(data["cells"]) == 24

    # Verify list datasets includes status and research_eligible
    list_res = api_client.get("/api/v1/datasets")
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert len(list_data) == 18
    for ds in list_data:
        assert ds["status"] == "AVAILABLE"
        assert ds["research_eligible"] is True
