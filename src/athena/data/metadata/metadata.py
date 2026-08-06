"""Dataset Metadata & SHA-256 Fingerprinting Engine for ATHENA.

Generates immutable DatasetMetadata records and SHA-256 file checksums.
"""

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa
from pydantic import BaseModel, Field

from athena.data.validation.report import DatasetValidationReport


class DatasetMetadata(BaseModel):
    """Immutable metadata model for registered ATHENA datasets."""

    symbol: str
    asset_class: str
    timeframe: str
    broker: str
    export_date_utc: str
    first_candle_utc: str
    last_candle_utc: str
    row_count: int
    missing_candles_count: int
    duplicate_candles_count: int
    sha256_raw_csv: str
    sha256_processed_parquet: str
    timezone: str = "UTC"
    import_version: str = "v1"
    health_score: float = 100.0
    health_status: str = "EXCELLENT"
    custom_attributes: dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata model to dictionary."""
        return self.model_dump()


class MetadataGenerator:
    """Computes SHA-256 checksums and extracts DatasetMetadata from PyArrow tables."""

    @staticmethod
    def calculate_sha256(file_path: Path) -> str:
        """Calculate SHA-256 hash of a file on disk."""
        if not file_path.is_file():
            return ""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    def generate_metadata(
        self,
        table: pa.Table,
        raw_csv_path: Path,
        parquet_path: Path,
        symbol: str,
        asset_class: str,
        timeframe: str,
        broker: str,
        report: DatasetValidationReport,
        health_score: float,
        health_status: str,
        import_version: str = "v1",
    ) -> DatasetMetadata:
        """Extract metadata attributes from PyArrow table and file hashes."""
        row_cnt = table.num_rows

        if row_cnt > 0:
            ts_py = table["timestamp"].to_pylist()
            first_candle = ts_py[0].isoformat()
            last_candle = ts_py[-1].isoformat()
        else:
            first_candle = ""
            last_candle = ""

        raw_sha256 = self.calculate_sha256(raw_csv_path)
        parquet_sha256 = self.calculate_sha256(parquet_path)
        now_utc = datetime.now(tz=UTC).isoformat()

        return DatasetMetadata(
            symbol=symbol,
            asset_class=asset_class,
            timeframe=timeframe,
            broker=broker,
            export_date_utc=now_utc,
            first_candle_utc=first_candle,
            last_candle_utc=last_candle,
            row_count=row_cnt,
            missing_candles_count=report.missing_candles_count,
            duplicate_candles_count=report.duplicate_candles_count,
            sha256_raw_csv=raw_sha256,
            sha256_processed_parquet=parquet_sha256,
            timezone="UTC",
            import_version=import_version,
            health_score=health_score,
            health_status=health_status,
        )
