# Chapter 16: REST API Architecture & OpenAPI Specifications

## 1. Purpose

### Problem Solved
To enable browser UI clients, automated scripts, and third-party tools to interact with ATHENA without modifying Python core code, ATHENA exposes a comprehensive, fully typed **FastAPI REST API** (`src/athena/workspace/server/routes/`).

---

## 2. Router Directory & Endpoint Map

```
src/athena/workspace/server/routes/
├── catalog.py              # Experiment catalog queries, comparison, Pareto frontier
├── intelligence.py        # Feature importance, SHAP, parameter sensitivity, regimes
├── reports.py             # TearSheet HTML, Markdown reports, reproducibility checks
├── storage.py             # Physical artifact inspector endpoints
├── campaigns.py           # Campaign management REST routes
├── knowledge.py           # Knowledge graph, findings, and contradictions
├── scientist.py           # AI Scientist chat, EVOI plans, proposals
├── director.py            # Autonomous Director FSM status & human approval sign-off
└── datasets.py            # v3 Dataset Management Platform REST API
```

---

## 3. Dataset Management REST API Specifications (`routes/datasets.py`)

| Method | Route Endpoint | Description & Response Model | Status Codes |
|---|---|---|---|
| **GET** | `/api/v1/datasets` | List summary items for registered datasets. Supports optional `symbol` and `asset_class` filters. Model: `list[DatasetSummaryResponse]`. | `200 OK` |
| **GET** | `/api/v1/datasets/{id}` | Complete `DatasetMetadata` for dataset ID. Model: `DatasetMetadata`. | `200 OK`, `404 Not Found` |
| **GET** | `/api/v1/datasets/{id}/validation` | `DatasetValidationResult` quality report. Model: `DatasetValidationResult`. | `200 OK`, `404 Not Found` |
| **GET** | `/api/v1/datasets/{id}/statistics` | Analytical & storage metrics (`rows`, `columns`, `coverage`, `compression_ratio`, `file_size`, `parquet_size`, `health_score`). Model: `DatasetStatisticsResponse`. | `200 OK`, `404 Not Found` |
| **GET** | `/api/v1/datasets/{id}/preview` | Returns 100-row slice of OHLCV data from Parquet table. Model: `DatasetPreviewResponse`. | `200 OK`, `404 Not Found` |
| **GET** | `/api/v1/datasets/{id}/exploration` | Quantitative distributions (price, ATR, volume, returns), session breakdown, and market regimes. Model: `DatasetExplorationResponse`. | `200 OK`, `404 Not Found` |
| **POST** | `/api/v1/datasets/import` | Multipart CSV file upload with Form parameters. Converts, validates, fingerprints, stores, and registers dataset. Model: `DatasetMetadata`. | `201 Created`, `400 Bad Request`, `422 Validation Error` |
| **DELETE** | `/api/v1/datasets/{id}` | Permanently deletes raw CSV, Parquet file, validation JSON, metadata, and registry entry. Model: empty body. | `204 No Content`, `404 Not Found` |
| **GET** | `/api/v1/datasets/health` | Global platform metrics (`total_datasets`, `healthy_datasets`, `warning_datasets`, `average_health_score`, `total_rows`, `total_storage_bytes`). Model: `DatasetPlatformHealthResponse`. | `200 OK` |

---

## 4. Error Handling Hierarchy

Routes intercept exceptions and map them to standard HTTP status codes:
- **`400 Bad Request`**: Malformed input, invalid CSV upload format, or file processing error.
- **`404 Not Found`**: Dataset ID, experiment ID, or artifact file does not exist.
- **`422 Unprocessable Entity`**: FastAPI Pydantic schema validation failure.
- **`500 Internal Server Error`**: Unexpected system or storage exception.

---

## 5. Sequence Diagram: Multipart Import API Request Flow

```mermaid
sequenceDiagram
    autonumber
    participant UI as Browser UI / Client
    participant API as FastAPI Router (datasets.py)
    participant Temp as System Temp Directory
    participant Service as DatasetService (service.py)

    UI->>API: POST /api/v1/datasets/import (Multipart CSV + Form)
    API->>Temp: Write upload bytes to upload_uuid.csv
    API->>Service: import_dataset(temp_csv, symbol="EURUSD", timeframe="5m")
    Service->>Service: Convert, Validate, Fingerprint, Store, Register
    Service-->>API: DatasetMetadata Object
    API->>Temp: Remove temp_csv (finally block)
    API-->>UI: HTTP 201 Created (DatasetMetadata JSON)
```

---

## 6. Knowledge Check (10 Questions)

1. What framework hosts ATHENA's REST API?
2. Which router file handles dataset import, preview, and deletion endpoints?
3. What HTTP status code is returned on a successful dataset deletion?
4. How does `import_dataset_csv` handle temporary upload files?
5. What endpoint retrieves a 100-row preview slice of a Parquet dataset?
6. Which router provides Pareto frontier and experiment comparison endpoints?
7. What status code is returned when a dataset ID is not found in the registry?
8. How are OpenAPI route summaries and descriptions specified in FastAPI?
9. Which endpoint returns global platform health metrics?
10. What Pydantic model is returned by `GET /api/v1/datasets/{id}`?

---

## 7. Practical Exercises

### Exercise 16.1: Run REST API Unit Tests
Run `python -m pytest tests/unit/test_dataset_api.py` to verify all 9 dataset REST endpoints pass with 100% route coverage.
