# Chapter 5: v3 Dataset Management Platform

## 1. Purpose

### The Gatekeeper of ATHENA
Market data ingestion is the single most vulnerable stage in any quantitative research system. Corrupted timestamps, non-monotonic candles, high/low price logic violations, or unverified files destroy backtest reliability.

The **v3 Dataset Management Platform** (`src/athena/datasets/`) forms the **exclusive gateway** through which market data enters ATHENA. It enforces strict validation rules, streaming SHA-256 fingerprinting, ZSTD Parquet storage conversion, and atomic registry persistence.

---

## 2. Architecture & Subsystem Modules

```
src/athena/datasets/
├── __init__.py          # Facade exports
├── models.py            # Immutable Pydantic models (DatasetMetadata, DatasetValidationResult)
├── validator.py         # Multi-rule DatasetValidator & health scoring engine
├── fingerprint.py       # FingerprintEngine (SHA-256 computation & DS_000001 auto-increment ID)
├── converter.py         # DatasetConverter (CSV ingestion & PyArrow ZSTD Parquet converter)
├── storage.py           # StorageEngine (manages raw/, parquet/, metadata/, validation/, registry/ folders)
├── registry.py          # DatasetRegistryV3 (manages persistent registry/registry.json catalog)
└── service.py           # DatasetService (master facade orchestrating full import pipeline)
```

---

## 3. Storage Hierarchy

```
datasets/
├── raw/                 # Immutable copy of original CSV uploads
├── parquet/             # ZSTD compressed PyArrow Parquet files
├── metadata/            # Individual DS_XXXXXX.json metadata specs
├── validation/          # Individual DS_XXXXXX.json quality audit reports
└── registry/            # registry.json catalog index & counter.json
```

---

## 4. Pipeline Execution & Ingestion Flow

$$\text{Import CSV} \xrightarrow{\text{Convert}} \text{PyArrow Table} \xrightarrow{\text{Validate}} \text{Quality Score} \xrightarrow{\text{Fingerprint}} \text{SHA256 \& DS\_ID} \xrightarrow{\text{Store}} \text{Artifacts} \xrightarrow{\text{Register}} \text{Catalog JSON}$$

### 1. Ingestion & Conversion (`converter.py`)
Reads CSV exports using MT5/TradingView column definitions, casts timestamps into UTC nanoseconds, and creates standard PyArrow schema:
`[timestamp: timestamp[ns, tz=UTC], open: float64, high: float64, low: float64, close: float64, volume: float64]`.

### 2. Multi-Rule Validation Engine (`validator.py`)
Evaluates 6 vectorized data quality rules:
1. **Duplicate Timestamps**: Counts non-unique datetime rows.
2. **Unordered Timestamps**: Detects non-monotonic timestamp sequences.
3. **Missing Timestamps**: Counts gap intervals based on timeframe resolution (`1m`, `5m`, `15m`, `1h`, `1d`).
4. **OHLC Logic Violations**: Checks $High \ge \max(Open, Close)$, $Low \le \min(Open, Close)$, $High \ge Low$.
5. **Null / NaN Values**: Counts missing value cells across schema.
6. **Non-Positive Volume**: Identifies negative or zero volume records.

Calculates Health Score ($0.0 - 100.0$):
$$\text{HealthScore} = \max\left(0.0, 100.0 - (10 \times \text{invalid\_ohlc} + 5 \times \text{duplicates} + 2 \times \text{unordered} + 0.1 \times \text{gaps})\right)$$

### 3. Fingerprinting & ID Generation (`fingerprint.py`)
Computes streaming 64KB chunk SHA-256 cryptographic digest of the raw CSV file and generates thread-safe sequential ID (`DS_000001`, `DS_000002`).

---

## 5. Master Facade (`src/athena/datasets/service.py`)

```python
class DatasetService:
    """Master facade interface for dataset import, validation, retrieval, and deletion."""
    
    def import_dataset(
        self,
        source_path: Path,
        symbol: str,
        timeframe: str,
        asset_class: str = "forex",
        broker: str = "MetaTrader 5",
        timezone: str = "UTC",
        notes: str = "",
    ) -> DatasetMetadata:
        # 1. Convert CSV to PyArrow Table
        # 2. Validate quality & compute health score
        # 3. Calculate SHA-256 fingerprint & generate DS_XXXXXX ID
        # 4. Save raw CSV, Parquet file, metadata JSON, and validation JSON
        # 5. Register in dataset registry JSON
        # 6. Return immutable DatasetMetadata
```

---

## 6. Sequence Diagram: Ingestion Pipeline

```mermaid
sequenceDiagram
    autonumber
    participant Client as REST API / CLI
    participant Service as DatasetService
    participant Converter as DatasetConverter
    participant Validator as DatasetValidator
    participant Fingerprint as FingerprintEngine
    participant Storage as StorageEngine
    participant Registry as DatasetRegistryV3

    Client->>Service: import_dataset(csv_path, symbol="EURUSD")
    Service->>Converter: parse_csv(csv_path)
    Converter-->>Service: PyArrow Table
    Service->>Validator: validate(table, timeframe="5m")
    Validator-->>Service: DatasetValidationResult (Score: 98.5)
    Service->>Fingerprint: compute_sha256(csv_path) & next_dataset_id()
    Fingerprint-->>Service: SHA-256 Digest & "DS_000001"
    Service->>Storage: store_raw(), store_parquet(), store_metadata()
    Storage-->>Service: Storage Paths
    Service->>Registry: register_dataset(metadata)
    Registry-->>Service: Updated Catalog
    Service-->>Client: DatasetMetadata object
```

---

## 7. Knowledge Check (10 Questions)

1. What are the 5 subfolders managed by `StorageEngine` in `datasets/`?
2. Which Pydantic model stores dataset quality metrics like duplicate rows and health score?
3. How is the dataset SHA-256 hash computed?
4. What regex pattern validates dataset IDs in `DatasetMetadata`?
5. How is dataset health score computed in `DatasetValidator`?
6. Which compression format and level are used for storing market time-series Parquet files?
7. What OHLC logic bounds are checked by `DatasetValidator`?
8. Where is the dataset catalog index persisted?
9. Can raw CSV source files be modified after import?
10. What facade class coordinates the 6-stage ingestion pipeline?

---

## 8. Practical Exercises

### Exercise 5.1: Run v3 Dataset Performance Benchmark
Execute `python scratch/benchmark_v3_datasets.py` to benchmark ingestion throughput and validation latency on a real MT5 CSV file.

### Exercise 5.2: Unit Test Verification
Run `python -m pytest tests/unit/test_datasets_v3.py` to verify all dataset models, validators, fingerprinters, storage engines, and services pass cleanly.
