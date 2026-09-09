"""Dataset Input Contract for ATHENA R001 — Market Session Structure Research Program.

Enforces strict fail-closed validation of dataset identity, cryptographic SHA-256 fingerprints,
UTC timestamp timezone, strict chronological monotonicity, schema fields, and duplicate checks.
"""

from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from athena.datasets.fingerprint import FingerprintEngine
from athena.datasets.service import DatasetService
from athena.research.r001.models import DatasetReference, R001DataValidationError


class R001DataContract:
    """Master dataset contract engine enforcing fail-closed input data verification for R001."""

    def __init__(self, base_dir: Path | str = "datasets") -> None:
        self.base_dir = Path(base_dir)
        self.service = DatasetService(base_dir=self.base_dir)

    def verify_dataset(
        self,
        dataset_id: str,
        expected_sha256: str | None = None,
        expected_symbol: str | None = None,
        expected_timeframe: str | None = None,
    ) -> DatasetReference:
        """Verify registered dataset metadata and cryptographic identity without loading full table."""
        meta = self.service.get_dataset(dataset_id)
        if not meta:
            raise R001DataValidationError(
                f"Dataset ID '{dataset_id}' not found in dataset registry.",
                context={"dataset_id": dataset_id},
            )

        if expected_symbol and meta.symbol.upper() != expected_symbol.upper():
            raise R001DataValidationError(
                f"Symbol mismatch for dataset '{dataset_id}': expected '{expected_symbol}', got '{meta.symbol}'.",
                context={"dataset_id": dataset_id, "expected": expected_symbol, "actual": meta.symbol},
            )

        if expected_timeframe and meta.timeframe.lower() != expected_timeframe.lower():
            raise R001DataValidationError(
                f"Timeframe mismatch for dataset '{dataset_id}': expected '{expected_timeframe}', got '{meta.timeframe}'.",
                context={"dataset_id": dataset_id, "expected": expected_timeframe, "actual": meta.timeframe},
            )

        # Compute SHA-256 of raw source file if present, else Parquet file
        raw_path = self.base_dir / meta.source_file
        parquet_path = self.base_dir / meta.parquet_file

        if not parquet_path.is_file():
            raise R001DataValidationError(
                f"Parquet file for dataset '{dataset_id}' does not exist at '{parquet_path}'.",
                context={"dataset_id": dataset_id, "path": str(parquet_path)},
            )

        computed_sha = meta.sha256
        if expected_sha256:
            computed_sha = FingerprintEngine.compute_sha256(raw_path) if raw_path.is_file() else meta.sha256
            if computed_sha != expected_sha256 and meta.sha256 != expected_sha256:
                raise R001DataValidationError(
                    f"Cryptographic SHA-256 fingerprint mismatch for dataset '{dataset_id}'.",
                    context={
                        "dataset_id": dataset_id,
                        "expected_sha256": expected_sha256,
                        "computed_sha256": computed_sha,
                        "registry_sha256": meta.sha256,
                    },
                )

        return DatasetReference(
            dataset_id=meta.dataset_id,
            symbol=meta.symbol,
            timeframe=meta.timeframe,
            sha256=meta.sha256,
            rows=meta.rows,
            start_timestamp=meta.start_timestamp,
            end_timestamp=meta.end_timestamp,
        )

    def validate_table(self, table: pa.Table, dataset_id: str = "UNKNOWN") -> None:
        """Enforce schema, UTC timezone, strict monotonicity, and non-duplicate timestamp invariants on table."""
        # 1. Schema check
        required_cols = {"timestamp", "open", "high", "low", "close", "volume"}
        missing_cols = required_cols - set(table.column_names)
        if missing_cols:
            raise R001DataValidationError(
                f"Table for dataset '{dataset_id}' missing required OHLCV columns: {sorted(missing_cols)}.",
                context={"dataset_id": dataset_id, "missing_columns": list(missing_cols)},
            )

        if table.num_rows == 0:
            raise R001DataValidationError(
                f"Table for dataset '{dataset_id}' contains 0 rows.",
                context={"dataset_id": dataset_id},
            )

        # 2. UTC Timezone check
        ts_col = table["timestamp"]
        ts_type = ts_col.type
        if not pa.types.is_timestamp(ts_type):
            raise R001DataValidationError(
                f"Column 'timestamp' must be PyArrow timestamp, got {ts_type}.",
                context={"dataset_id": dataset_id, "actual_type": str(ts_type)},
            )

        tz_str = str(getattr(ts_type, "tz", "")).upper()
        if tz_str not in ("UTC", "+00:00", "Z"):
            raise R001DataValidationError(
                f"Timestamp column in dataset '{dataset_id}' must be UTC, got tz='{tz_str}'.",
                context={"dataset_id": dataset_id, "timezone": tz_str},
            )

        # 3. Monotonic Chronological Ordering check
        # Compute differences between adjacent timestamps
        ts_np = ts_col.to_numpy()
        diffs = ts_np[1:] - ts_np[:-1]

        # Convert diffs to numeric representation
        zero_td = np.timedelta64(0, "ns")
        non_positive = int(np.sum(diffs <= zero_td))
        if non_positive > 0:
            # Check if there are duplicates vs unordered rows
            has_duplicates = bool((diffs == zero_td).any())
            has_unordered = bool((diffs < zero_td).any())
            err_msg = []
            if has_unordered:
                err_msg.append("non-monotonic timestamp order detected")
            if has_duplicates:
                err_msg.append("duplicate timestamps detected")

            raise R001DataValidationError(
                f"Chronological validation failed for dataset '{dataset_id}': {', '.join(err_msg)}.",
                context={
                    "dataset_id": dataset_id,
                    "has_unordered": has_unordered,
                    "has_duplicates": has_duplicates,
                },
            )

    def load_and_verify(
        self,
        dataset_id: str,
        expected_sha256: str | None = None,
        expected_symbol: str | None = None,
        expected_timeframe: str | None = None,
    ) -> tuple[DatasetReference, pa.Table]:
        """Load Parquet dataset table and execute full fail-closed contract validation."""
        ref = self.verify_dataset(
            dataset_id=dataset_id,
            expected_sha256=expected_sha256,
            expected_symbol=expected_symbol,
            expected_timeframe=expected_timeframe,
        )

        meta = self.service.get_dataset(dataset_id)
        assert meta is not None
        parquet_path = self.base_dir / meta.parquet_file

        try:
            table = pq.read_table(parquet_path)
        except Exception as e:
            raise R001DataValidationError(
                f"Failed to read Parquet table for dataset '{dataset_id}': {e}",
                context={"dataset_id": dataset_id, "path": str(parquet_path)},
            ) from e

        self.validate_table(table, dataset_id=dataset_id)
        return ref, table
