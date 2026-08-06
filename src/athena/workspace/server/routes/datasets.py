"""Dataset Browser REST routes for ATHENA Workspace Server (ENG-22)."""

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from athena.data.service import DataManagementService

router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])
service = DataManagementService()


class DatasetImportRequest(BaseModel):
    """Import dataset request model."""

    source_path: str
    symbol: str
    timeframe: str
    asset_class: str
    source_type: str = "mt5"
    broker: str = "MetaTrader 5"


@router.get("")
def list_datasets(
    symbol: str | None = Query(None, description="Filter by ticker symbol"),
    asset_class: str | None = Query(None, description="Filter by asset class"),
    min_health_score: float = Query(0.0, description="Minimum Health Score threshold"),
) -> dict[str, Any]:
    """List registered datasets matching filter criteria."""
    records = service.list_datasets(symbol=symbol, asset_class=asset_class, min_health_score=min_health_score)
    return {
        "datasets": [r.to_dict() for r in records],
        "total_count": len(records),
    }


@router.get("/{dataset_id}")
def get_dataset_info(dataset_id: str) -> dict[str, Any]:
    """Retrieve metadata detail for registered dataset ID."""
    try:
        record = service.get_dataset(dataset_id)
        return record.to_dict()
    except Exception as err:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}") from err


@router.post("/import")
def import_dataset(request: DatasetImportRequest) -> dict[str, Any]:
    """Import raw CSV dataset into ATHENA Data Layer."""
    try:
        record = service.import_dataset(
            source_path=request.source_path,
            symbol=request.symbol,
            timeframe=request.timeframe,
            asset_class=request.asset_class,
            source_type=request.source_type,
            broker=request.broker,
        )
        return {
            "status": "success",
            "message": f"Dataset successfully imported and registered: {record.dataset_id}",
            "record": record.to_dict(),
        }
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err)) from err


@router.post("/{dataset_id}/verify")
def verify_dataset(dataset_id: str) -> dict[str, Any]:
    """Verify raw CSV and processed Parquet SHA256 checksums on disk."""
    try:
        is_valid = service.verify_dataset_integrity(dataset_id)
        return {
            "dataset_id": dataset_id,
            "integrity_valid": is_valid,
        }
    except Exception as err:
        raise HTTPException(status_code=404, detail=f"Dataset error: {err}") from err
