"""Dataset Management REST API Routes for ATHENA Workspace Server (v3 Sprint 1 Part 2).

Exposes all dataset platform capabilities (listing, detail, validation, statistics,
multipart upload import, deletion, platform health overview) via FastAPI endpoints,
reusing DatasetService and DatasetRegistryV3 from src/athena/datasets/.
"""

import contextlib
import json
import tempfile
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field

from athena.core.exceptions import AthenaError
from athena.datasets.models import DatasetMetadata, DatasetValidationResult
from athena.datasets.service import DatasetService

router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])
service = DatasetService()


class DatasetSummaryResponse(BaseModel):
    """Summary representation of a registered dataset for catalog listing."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str = Field(description="Unique sequential dataset identifier (e.g. DS_000001)")
    dataset_name: str = Field(description="Human-readable dataset name")
    symbol: str = Field(description="Market ticker symbol (e.g. EURUSD)")
    asset_class: str = Field(description="Asset class (forex, metals, crypto, indices)")
    timeframe: str = Field(description="Timeframe resolution (e.g. 5m, 1h)")
    rows: int = Field(description="Total number of market rows")
    health_score: float = Field(description="Dataset health score (0-100)")
    imported_at: str = Field(description="ISO-8601 UTC timestamp of dataset import")


class DatasetStatisticsResponse(BaseModel):
    """Detailed analytical and storage statistics for a dataset."""

    model_config = ConfigDict(frozen=True)

    rows: int = Field(description="Total row count")
    columns: int = Field(description="Total column count")
    coverage: str = Field(description="Temporal coverage range description")
    compression_ratio: float = Field(description="ZSTD compression ratio (raw_size / parquet_size)")
    file_size: int = Field(description="Raw CSV file size in bytes")
    parquet_size: int = Field(description="Compressed Parquet file size in bytes")
    health_score: float = Field(description="Dataset health score (0-100)")


class DatasetPlatformHealthResponse(BaseModel):
    """Global platform health and storage metrics across all registered datasets."""

    model_config = ConfigDict(frozen=True)

    total_datasets: int = Field(description="Total registered dataset count")
    healthy_datasets: int = Field(description="Count of datasets with health score >= 75.0")
    warning_datasets: int = Field(description="Count of datasets with health score < 75.0")
    average_health_score: float = Field(description="Mean health score across all datasets")
    total_rows: int = Field(description="Aggregate row count across all datasets")
    total_storage_bytes: int = Field(description="Aggregate storage bytes consumed by datasets")


@router.get(
    "",
    response_model=list[DatasetSummaryResponse],
    summary="List registered datasets",
    description="Returns a list of all registered dataset summary items, with optional filtering by symbol and asset_class.",
    responses={
        200: {
            "description": "List of dataset summary items",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "dataset_id": "DS_000001",
                            "dataset_name": "EURUSD_5M_DS_000001",
                            "symbol": "EURUSD",
                            "asset_class": "forex",
                            "timeframe": "5m",
                            "rows": 175111,
                            "health_score": 94.2,
                            "imported_at": "2026-08-06T21:40:00Z",
                        }
                    ]
                }
            },
        }
    },
)
def list_datasets(
    symbol: str | None = Query(None, description="Filter datasets by ticker symbol (e.g. EURUSD)"),
    asset_class: str | None = Query(None, description="Filter datasets by asset class (e.g. forex, metals)"),
) -> list[DatasetSummaryResponse]:
    """List all registered dataset summaries matching optional filters."""
    records = service.list_datasets(symbol=symbol, asset_class=asset_class)
    return [
        DatasetSummaryResponse(
            dataset_id=r.dataset_id,
            dataset_name=r.dataset_name,
            symbol=r.symbol,
            asset_class=r.asset_class,
            timeframe=r.timeframe,
            rows=r.rows,
            health_score=r.validation_score,
            imported_at=r.imported_at,
        )
        for r in records
    ]


@router.get(
    "/health",
    response_model=DatasetPlatformHealthResponse,
    summary="Get platform dataset health overview",
    description="Returns global dataset storage, row count, health score averages, and health status metrics.",
    responses={
        200: {
            "description": "Global dataset health overview metrics",
            "content": {
                "application/json": {
                    "example": {
                        "total_datasets": 5,
                        "healthy_datasets": 4,
                        "warning_datasets": 1,
                        "average_health_score": 93.5,
                        "total_rows": 1200000,
                        "total_storage_bytes": 45000000,
                    }
                }
            },
        }
    },
)
def get_platform_health() -> DatasetPlatformHealthResponse:
    """Calculate platform health summary metrics across all registered datasets."""
    records = service.list_datasets()
    if not records:
        return DatasetPlatformHealthResponse(
            total_datasets=0,
            healthy_datasets=0,
            warning_datasets=0,
            average_health_score=100.0,
            total_rows=0,
            total_storage_bytes=0,
        )

    total_ds = len(records)
    healthy_cnt = sum(1 for r in records if r.validation_score >= 75.0)
    warning_cnt = sum(1 for r in records if r.validation_score < 75.0)
    avg_score = round(sum(r.validation_score for r in records) / total_ds, 2)
    tot_rows = sum(r.rows for r in records)

    tot_bytes = 0
    for r in records:
        raw_p = service.storage.base_dir / r.source_file
        pq_p = service.storage.base_dir / r.parquet_file
        if raw_p.is_file():
            tot_bytes += raw_p.stat().st_size
        if pq_p.is_file():
            tot_bytes += pq_p.stat().st_size

    return DatasetPlatformHealthResponse(
        total_datasets=total_ds,
        healthy_datasets=healthy_cnt,
        warning_datasets=warning_cnt,
        average_health_score=avg_score,
        total_rows=tot_rows,
        total_storage_bytes=tot_bytes,
    )


@router.get(
    "/{dataset_id}",
    response_model=DatasetMetadata,
    summary="Get dataset metadata",
    description="Returns complete DatasetMetadata for the specified dataset ID.",
    responses={
        200: {"description": "Complete DatasetMetadata object"},
        404: {"description": "Dataset not found"},
    },
)
def get_dataset_metadata(dataset_id: str) -> DatasetMetadata:
    """Retrieve full DatasetMetadata record by dataset ID."""
    metadata = service.get_dataset(dataset_id)
    if not metadata:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset not found: {dataset_id}",
        )
    return metadata


@router.get(
    "/{dataset_id}/validation",
    response_model=DatasetValidationResult,
    summary="Get dataset validation result",
    description="Returns DatasetValidationResult quality report associated with the specified dataset ID.",
    responses={
        200: {"description": "DatasetValidationResult quality report"},
        404: {"description": "Dataset or validation result not found"},
    },
)
def get_dataset_validation(dataset_id: str) -> DatasetValidationResult:
    """Retrieve DatasetValidationResult report for dataset ID."""
    metadata = service.get_dataset(dataset_id)
    if not metadata:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset not found: {dataset_id}",
        )

    val_path = service.storage.validation_dir / f"{dataset_id}.json"
    if not val_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Validation result file not found for dataset: {dataset_id}",
        )

    try:
        with open(val_path, encoding="utf-8") as f:
            data = json.load(f)
            return DatasetValidationResult(**data)
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load validation result: {err}",
        ) from err


@router.get(
    "/{dataset_id}/statistics",
    response_model=DatasetStatisticsResponse,
    summary="Get dataset statistics",
    description="Returns analytical and storage metrics including compression ratio and raw vs. Parquet file sizes.",
    responses={
        200: {"description": "Dataset statistics metrics"},
        404: {"description": "Dataset not found"},
    },
)
def get_dataset_statistics(dataset_id: str) -> DatasetStatisticsResponse:
    """Calculate and return dataset statistics and compression metrics."""
    metadata = service.get_dataset(dataset_id)
    if not metadata:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset not found: {dataset_id}",
        )

    raw_path = service.storage.base_dir / metadata.source_file
    pq_path = service.storage.base_dir / metadata.parquet_file

    raw_bytes = raw_path.stat().st_size if raw_path.is_file() else 0
    pq_bytes = pq_path.stat().st_size if pq_path.is_file() else 0

    comp_ratio = round(raw_bytes / max(1, pq_bytes), 2)
    coverage_str = f"{metadata.start_timestamp} to {metadata.end_timestamp}"

    return DatasetStatisticsResponse(
        rows=metadata.rows,
        columns=len(metadata.columns),
        coverage=coverage_str,
        compression_ratio=comp_ratio,
        file_size=raw_bytes,
        parquet_size=pq_bytes,
        health_score=metadata.validation_score,
    )


@router.post(
    "/import",
    response_model=DatasetMetadata,
    status_code=status.HTTP_201_CREATED,
    summary="Import dataset CSV",
    description="Accepts multipart CSV upload, processes through DatasetService, cleans up temporary upload file, and returns DatasetMetadata.",
    responses={
        201: {"description": "Dataset successfully imported and registered"},
        400: {"description": "Invalid CSV file or import failure"},
        422: {"description": "Validation error"},
    },
)

def import_dataset_csv(
    file: UploadFile = File(..., description="Raw MT5/TradingView market CSV export file"),
    symbol: str = Form(..., description="Market ticker symbol (e.g. EURUSD)"),
    timeframe: str = Form(..., description="Timeframe resolution (e.g. 5m, 1h, 1d)"),
    asset_class: str = Form("forex", description="Asset class (forex, metals, crypto, indices)"),
    broker: str = Form("MetaTrader 5", description="Broker or data vendor name"),
    timezone: str = Form("UTC", description="Data timezone standard"),
    notes: str = Form("", description="Researcher notes"),
) -> DatasetMetadata:
    """Import uploaded CSV dataset into Dataset Management Platform."""
    if not file.filename or not file.filename.lower().endswith((".csv", ".txt")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Upload file must have .csv or .txt extension.",
        )

    # Save uploaded file content to temporary file
    temp_dir = Path(tempfile.gettempdir())
    temp_file = temp_dir / f"upload_{uuid4().hex}_{file.filename}"

    try:
        content = file.file.read()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded CSV file is empty (0 bytes).",
            )
        temp_file.write_bytes(content)

        metadata = service.import_dataset(
            source_path=temp_file,
            symbol=symbol,
            timeframe=timeframe,
            asset_class=asset_class,
            broker=broker,
            timezone=timezone,
            notes=notes,
        )
        return metadata
    except HTTPException:
        raise
    except AthenaError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dataset import failed: {err}",
        ) from err
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error during dataset import: {err}",
        ) from err
    finally:
        if temp_file.is_file():
            with contextlib.suppress(Exception):
                temp_file.unlink()


@router.delete(
    "/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete dataset",
    description="Permanently deletes metadata, validation result, raw CSV, Parquet file, and catalog entry for dataset_id.",
    responses={
        204: {"description": "Dataset successfully deleted"},
        404: {"description": "Dataset not found"},
    },
)
def delete_dataset(dataset_id: str) -> Response:
    """Delete registered dataset record and its physical storage files."""
    deleted = service.delete_dataset(dataset_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset not found: {dataset_id}",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
