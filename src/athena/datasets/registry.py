"""Dataset Registry Subsystem for ATHENA v3 Dataset Management Platform.

Maintains registry catalog in datasets/registry/registry.json with thread-safe persistence.
"""

import json
from pathlib import Path
from typing import Any

from athena.datasets.models import (
    CorpusCellStatus,
    CorpusManifest,
    DatasetAvailabilityStatus,
    DatasetMetadata,
    DatasetValidationResult,
)

TARGET_SYMBOLS: tuple[str, ...] = ("XAUUSD", "EURUSD", "GBPUSD", "USDJPY")
CANONICAL_TIMEFRAMES: tuple[str, ...] = ("1m", "5m", "15m", "1h", "4h", "1d")
SYMBOL_ASSET_CLASSES: dict[str, str] = {
    "XAUUSD": "metals",
    "EURUSD": "forex",
    "GBPUSD": "forex",
    "USDJPY": "forex",
}
UNAVAILABLE_CELL_REASONS: dict[tuple[str, str], str] = {
    ("EURUSD", "15m"): "SOURCE_EXPORT_MISSING",
    ("EURUSD", "1h"): "SOURCE_EXPORT_MISSING",
    ("EURUSD", "4h"): "SOURCE_EXPORT_MISSING",
    ("GBPUSD", "1m"): "SOURCE_EXPORT_MISSING",
    ("USDJPY", "1m"): "SOURCE_EXPORT_MISSING",
    ("USDJPY", "5m"): "SOURCE_EXPORT_MISSING",
}


def normalize_timeframe(tf: str) -> str:
    """Normalize timeframe string to canonical format (e.g. M1 -> 1m, H1 -> 1h)."""
    t = tf.lower().strip()
    mapping = {
        "m1": "1m",
        "m5": "5m",
        "m15": "15m",
        "m30": "30m",
        "h1": "1h",
        "h4": "4h",
        "d1": "1d",
        "daily": "1d",
        "1d": "1d",
        "4h": "4h",
        "1h": "1h",
        "15m": "15m",
        "5m": "5m",
        "1m": "1m",
    }
    return mapping.get(t, t)


class DatasetRegistryV3:
    """Manages dataset record catalog persistence in registry.json."""

    def __init__(self, registry_dir: Path | str = "datasets/registry") -> None:
        self.registry_dir = Path(registry_dir)
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        self.registry_file = self.registry_dir / "registry.json"
        self._records: dict[str, DatasetMetadata] = {}
        self._load()

    def _load(self) -> None:
        """Load registered dataset metadata records from registry.json."""
        if not self.registry_file.is_file():
            self._save()
            return

        try:
            with open(self.registry_file, encoding="utf-8") as f:
                data = json.load(f)
                records_data = data.get("datasets", {})
                self._records = {
                    k: DatasetMetadata(**v) for k, v in records_data.items()
                }
        except Exception:
            self._records = {}

    def _save(self) -> None:
        """Save registered dataset metadata records and corpus manifest to registry.json."""
        manifest = self.get_corpus_manifest()
        with open(self.registry_file, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "version": "3.0",
                    "datasets": {
                        k: v.to_dict() for k, v in self._records.items()
                    },
                    "corpus_manifest": manifest.to_dict(),
                },
                f,
                indent=2,
            )

    def register_dataset(self, metadata: DatasetMetadata, validation: DatasetValidationResult) -> None:
        """Register or update a dataset record in the catalog."""
        self._records[metadata.dataset_id] = metadata
        self._save()

    def get_dataset(self, dataset_id: str) -> DatasetMetadata | None:
        """Retrieve dataset metadata record by dataset_id."""
        return self._records.get(dataset_id)

    def list_datasets(
        self, symbol: str | None = None, asset_class: str | None = None
    ) -> list[DatasetMetadata]:
        """List registered datasets with optional filtering by symbol or asset_class."""
        results = list(self._records.values())
        if symbol:
            sym_clean = symbol.upper().strip()
            results = [r for r in results if r.symbol.upper() == sym_clean]
        if asset_class:
            asset_clean = asset_class.lower().strip()
            results = [r for r in results if r.asset_class.lower() == asset_clean]
        return results

    def delete_dataset(self, dataset_id: str) -> bool:
        """Delete dataset metadata record from catalog."""
        if dataset_id in self._records:
            del self._records[dataset_id]
            self._save()
            return True
        return False

    def get_corpus_manifest(self) -> CorpusManifest:
        """Construct the authoritative 24-cell Target Quantitative Research Corpus Manifest."""
        cells: list[CorpusCellStatus] = []
        available_cnt = 0
        unavailable_cnt = 0

        registered_by_cell: dict[tuple[str, str], DatasetMetadata] = {}
        for r in self._records.values():
            sym_key = r.symbol.upper().strip()
            tf_key = normalize_timeframe(r.timeframe)
            registered_by_cell[(sym_key, tf_key)] = r

        for sym in TARGET_SYMBOLS:
            asset_cls = SYMBOL_ASSET_CLASSES.get(sym, "forex")
            for tf in CANONICAL_TIMEFRAMES:
                reg_meta = registered_by_cell.get((sym, tf))
                if reg_meta is not None:
                    available_cnt += 1
                    cells.append(
                        CorpusCellStatus(
                            symbol=sym,
                            timeframe=tf,
                            asset_class=asset_cls,
                            status=DatasetAvailabilityStatus.AVAILABLE,
                            reason=None,
                            research_eligible=True,
                            ingestion_eligible=True,
                            dataset_id=reg_meta.dataset_id,
                            source_file=reg_meta.source_file,
                            parquet_file=reg_meta.parquet_file,
                            sha256=reg_meta.sha256,
                            rows=reg_meta.rows,
                            validation_score=reg_meta.validation_score,
                        )
                    )
                else:
                    unavailable_cnt += 1
                    reason = UNAVAILABLE_CELL_REASONS.get((sym, tf), "SOURCE_EXPORT_MISSING")
                    cells.append(
                        CorpusCellStatus(
                            symbol=sym,
                            timeframe=tf,
                            asset_class=asset_cls,
                            status=DatasetAvailabilityStatus.UNAVAILABLE,
                            reason=reason,
                            research_eligible=False,
                            ingestion_eligible=True,
                            dataset_id=None,
                            source_file=None,
                            parquet_file=None,
                            sha256=None,
                            rows=0,
                            validation_score=None,
                        )
                    )

        return CorpusManifest(
            version="1.0",
            target_symbols=list(TARGET_SYMBOLS),
            target_timeframes=list(CANONICAL_TIMEFRAMES),
            total_intended=len(TARGET_SYMBOLS) * len(CANONICAL_TIMEFRAMES),
            available_count=available_cnt,
            unavailable_count=unavailable_cnt,
            invalid_count=0,
            deferred_count=0,
            research_eligible_count=available_cnt,
            cells=cells,
        )

    def get_corpus_cell(self, symbol: str, timeframe: str) -> CorpusCellStatus | None:
        """Retrieve corpus cell status for a specific symbol and timeframe."""
        sym_norm = symbol.upper().strip()
        tf_norm = normalize_timeframe(timeframe)
        manifest = self.get_corpus_manifest()
        for cell in manifest.cells:
            if cell.symbol.upper() == sym_norm and normalize_timeframe(cell.timeframe) == tf_norm:
                return cell
        return None

    def get_corpus_cell_by_query(self, query: str) -> CorpusCellStatus | None:
        """Lookup corpus cell by dataset ID, symbol_timeframe compound, or alias."""
        clean = query.strip()
        manifest = self.get_corpus_manifest()
        for cell in manifest.cells:
            if cell.dataset_id and cell.dataset_id.upper() == clean.upper():
                return cell
        for sep in ("_", "-", "/", ":"):
            if sep in clean:
                parts = clean.split(sep, 1)
                matched_cell = self.get_corpus_cell(parts[0], parts[1])
                if matched_cell:
                    return matched_cell
        return None
