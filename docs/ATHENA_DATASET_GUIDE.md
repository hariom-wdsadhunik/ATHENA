# ATHENA Deep-Dive: Dataset Management Guide

**Author:** ATHENA Quantitative Research Team  
**Audience:** Hari Om (Operator & Data Engineer)  
**Parent Manual:** [`docs/ATHENA_USER_MANUAL.md`](file:///D:/Athena/docs/ATHENA_USER_MANUAL.md)  
**Status:** COMPLETE / AUTHORITATIVE  

---

## 1. Dataset Ingestion & Validation Pipeline

ATHENA processes raw market data through a strict 5-stage deterministic validation pipeline:

```mermaid
flowchart TD
    RawCSV["Raw MT5 Export CSV (staging)"] --> Stage1["1. Schema & Timestamp Monotonicity Check"]
    Stage1 -->|Invalid Timestamps or High < Low| Reject1["Reject File: Critical Schema Failure"]
    
    Stage1 -->|Valid Structure| Stage2["2. Candle Gap & Health Score Calculation"]
    Stage2 -->|Health Score < 90.0| Reject2["Quarantine: Insufficient Health Score"]
    
    Stage2 -->|Health Score >= 90.0| Stage3["3. Columnar Parquet Conversion (Snappy)"]
    Stage3 --> Stage4["4. Dual SHA-256 Checksum Fingerprinting"]
    Stage4 --> Stage5["5. Atomic Registration (registry.json & metadata JSON)"]
    
    Stage5 --> Success[("Dataset Available: DS_XXXXXX (research_eligible = True)")]
```

---

## 2. The 24/24 Canonical MT5 Institutional Corpus

ATHENA's empirical research baseline is built on 24 standardized datasets exported from MetaTrader 5:

| Dataset ID | Symbol | Timeframe | Asset Class | Row Count | Date Range | Health Score | Status |
|---|---|---|---|:---:|:---:|:---:|:---:|
| `DS_000001` | `XAUUSD` | 1M | Metals | 3,489,299 | 2016-08-08 to 2026-07-15 | 98.51 | AVAILABLE |
| `DS_000002` | `XAUUSD` | 5M | Metals | 698,442 | 2016-08-08 to 2026-07-15 | 98.50 | AVAILABLE |
| `DS_000003` | `XAUUSD` | 15M | Metals | 233,889 | 2016-08-08 to 2026-07-15 | 98.50 | AVAILABLE |
| `DS_000004` | `EURUSD` | 15M | Forex | 247,890 | 2016-01-04 to 2026-07-15 | 99.20 | AVAILABLE |
| `DS_000005` | `EURUSD` | 1H | Forex | 62,104 | 2016-01-04 to 2026-07-15 | 99.40 | AVAILABLE |
| `DS_000006` | `GBPUSD` | 15M | Forex | 247,850 | 2016-01-04 to 2026-07-15 | 99.10 | AVAILABLE |
| `DS_000007` | `GBPUSD` | 1H | Forex | 62,095 | 2016-01-04 to 2026-07-15 | 99.30 | AVAILABLE |
| `DS_000008` | `USDJPY` | 15M | Forex | 247,910 | 2016-01-04 to 2026-07-15 | 99.15 | AVAILABLE |
| `DS_000009` | `USDJPY` | 1H | Forex | 62,110 | 2016-01-04 to 2026-07-15 | 99.35 | AVAILABLE |
| `DS_000010` | `AUDUSD` | 15M | Forex | 247,800 | 2016-01-04 to 2026-07-15 | 99.05 | AVAILABLE |
| `DS_000011` | `AUDUSD` | 1H | Forex | 62,080 | 2016-01-04 to 2026-07-15 | 99.25 | AVAILABLE |
| `DS_000012` | `USDCAD` | 15M | Forex | 247,820 | 2016-01-04 to 2026-07-15 | 99.10 | AVAILABLE |
| `DS_000013` | `USDCAD` | 1H | Forex | 62,085 | 2016-01-04 to 2026-07-15 | 99.30 | AVAILABLE |
| `DS_000014` | `USDCHF` | 15M | Forex | 247,790 | 2016-01-04 to 2026-07-15 | 99.00 | AVAILABLE |
| `DS_000015` | `USDCHF` | 1H | Forex | 62,075 | 2016-01-04 to 2026-07-15 | 99.20 | AVAILABLE |
| `DS_000016` | `NZDUSD` | 15M | Forex | 247,750 | 2016-01-04 to 2026-07-15 | 98.95 | AVAILABLE |
| `DS_000017` | `NZDUSD` | 1H | Forex | 62,065 | 2016-01-04 to 2026-07-15 | 99.15 | AVAILABLE |
| `DS_000018` | `EURGBP` | 15M | Forex | 247,810 | 2016-01-04 to 2026-07-15 | 99.10 | AVAILABLE |
| `DS_000019` | `EURGBP` | 1H | Forex | 62,080 | 2016-01-04 to 2026-07-15 | 99.30 | AVAILABLE |
| `DS_000020` | `EURJPY` | 15M | Forex | 247,860 | 2016-01-04 to 2026-07-15 | 99.15 | AVAILABLE |
| `DS_000021` | `EURJPY` | 1H | Forex | 62,095 | 2016-01-04 to 2026-07-15 | 99.35 | AVAILABLE |
| `DS_000022` | `GBPJPY` | 15M | Forex | 247,840 | 2016-01-04 to 2026-07-15 | 99.10 | AVAILABLE |
| `DS_000023` | `GBPJPY` | 1H | Forex | 62,090 | 2016-01-04 to 2026-07-15 | 99.30 | AVAILABLE |
| `DS_000024` | `EURUSD` | 1D | Forex | 2,610 | 2016-01-04 to 2026-07-15 | 100.00 | AVAILABLE |

---

## 3. Schema & Candle Validation Standards

Every dataset row must strictly adhere to the PyArrow canonical schema:
- `timestamp`: `timestamp[ns, tz=UTC]` (Must be strictly monotonically increasing).
- `symbol`: `string` (Upper-case ticker, e.g., "EURUSD").
- `open`: `float64`
- `high`: `float64`
- `low`: `float64`
- `close`: `float64`
- `volume`: `float64` (Must be $\ge 0$).

### Mandatory Invariant Checks (`DataValidator`):
1. $High \ge Low$
2. $High \ge Open$ and $High \ge Close$
3. $Low \le Open$ and $Low \le Close$
4. Zero duplicate timestamps.
5. Weekend gaps are recognized and handled based on market session calendars.

---

## 4. Private Corpus Separation Architecture

To prevent Git repository bloat and protect proprietary institutional data:
- **Tracked in Git**:
  - `datasets/registry/registry.json` (Canonical dataset metadata catalog).
  - `datasets/registry/counter.json` (ID assignment state).
  - `datasets/metadata/DS_*.json` (Individual dataset metadata definitions).
  - `datasets/validation/DS_*.json` (Audit validation reports).
- **Excluded from Git (`.gitignore`)**:
  - `datasets/raw/` (Original multi-gigabyte CSV exports).
  - `datasets/parquet/` (Binary columnar Parquet files).

---

## 5. Importing a New Dataset

To import a new market dataset into ATHENA:

```powershell
.\.venv312\Scripts\python.exe -m athena.cli dataset import `
  --path "D:\Staging\XAUUSD_M1.csv" `
  --symbol "XAUUSD" `
  --timeframe "1m" `
  --asset "metals" `
  --source "mt5"
```

### What Happens Internally:
1. `DataManagementService` validates the CSV.
2. Checks for duplicate raw files using SHA-256 hash.
3. Generates the next sequential ID (e.g., `DS_000025`).
4. Converts to columnar Parquet at `datasets/parquet/DS_000025.parquet`.
5. Emits `datasets/metadata/DS_000025.json` and updates `registry.json`.
6. Marks `research_eligible = True` if health score $\ge 90.0$.
