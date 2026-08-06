"""Immutable Dataset Registry Data Models for ATHENA.

Defines Pydantic registry containers for dataset records and master dataset index catalog.
"""

from typing import Any

from pydantic import BaseModel, Field

from athena.data.metadata.metadata import DatasetMetadata


class DatasetRecord(BaseModel):
    """Immutable registered dataset record entry."""

    dataset_id: str
    symbol: str
    asset_class: str
    timeframe: str
    current_version: str = "v1"
    health_score: float
    health_status: str
    raw_path: str
    parquet_path: str
    raw_sha256: str
    parquet_sha256: str
    metadata: DatasetMetadata
    created_at_utc: str
    tags: list[str] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize dataset record to dictionary."""
        return self.model_dump()


class DatasetRegistryModel(BaseModel):
    """Master registry container tracking all registered ATHENA datasets."""

    version: str = "1.0"
    updated_at_utc: str
    datasets: dict[str, DatasetRecord] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize registry model to dictionary."""
        return self.model_dump()
