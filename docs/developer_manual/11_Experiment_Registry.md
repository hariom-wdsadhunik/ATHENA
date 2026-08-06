# Chapter 11: Experiment Registry & Catalog

## 1. Purpose

### Problem Solved
As quantitative teams execute thousands of strategy backtests, managing experiment results becomes chaotic. Without a centralized catalog:
- Duplicate strategy variants are run repeatedly, wasting compute.
- Sub-optimal strategies are promoted because non-dominated (Pareto optimal) candidates cannot be efficiently identified.
- Experiments cannot be verified for reproducibility.

The **Experiment Registry & Catalog** (`src/athena/catalog/`) provides atomic CRUD persistence, full-text & multi-criteria search, Pareto frontier ranking, exact duplicate detection, and reproducibility verification.

---

## 2. Architecture & File Structure

```
src/athena/catalog/
├── __init__.py          # Catalog exports
├── registry.py          # ExperimentRegistry atomic JSON persistence
├── search.py            # ExperimentCatalog search & multi-criteria filter
├── ranker.py            # Composite scoring & Pareto frontier ranking engine
├── exporter.py          # Exporter for Markdown, CSV, HTML, and JSON
└── reproducibility.py   # ReproducibilityVerifier digest checker
```

---

## 3. Data Schema & Models (`src/athena/catalog/registry.py`)

```python
class ExperimentRecord(BaseModel):
    """Immutable catalog record of an executed quantitative experiment."""
    
    model_config = ConfigDict(frozen=True)

    experiment_id: str = Field(description="Unique identifier (e.g. EXP_000142)")
    config_hash: str = Field(description="SHA-256 digest of ExperimentConfig")
    dataset_id: str = Field(description="Associated Dataset ID (e.g. DS_000001)")
    symbol: str = Field(description="Ticker symbol")
    timeframe: str = Field(description="Timeframe resolution")
    sharpe_ratio: float = Field(description="Annualised Sharpe Ratio")
    max_drawdown: float = Field(description="Maximum Peak-to-Trough Drawdown")
    win_rate: float = Field(description="Percentage of winning trades")
    dsr_score: float = Field(description="Deflated Sharpe Ratio score")
    is_pareto_optimal: bool = Field(default=False, description="Pareto frontier indicator")
    created_at: str = Field(description="ISO-8601 UTC timestamp")
```

---

## 4. Pareto Frontier Ranking Engine (`src/athena/catalog/ranker.py`)

Identifies non-dominated strategy candidates across multi-objective criteria (maximizing Sharpe Ratio while minimizing Max Drawdown):

$$\text{Candidate } A \succ B \iff (\text{Sharpe}_A \ge \text{Sharpe}_B \land \text{DD}_A \le \text{DD}_B) \land (\text{Sharpe}_A > \text{Sharpe}_B \lor \text{DD}_A < \text{DD}_B)$$

```python
class ParetoRanker:
    """Calculates non-dominated Pareto frontier points across multi-objective metrics."""
    
    def compute_pareto_frontier(self, records: list[ExperimentRecord]) -> list[ExperimentRecord]:
        # 1. Evaluate objective vectors (Sharpe, -Drawdown)
        # 2. Identify non-dominated records
        # 3. Mark is_pareto_optimal = True
```

---

## 5. Sequence Diagram: Catalog Registration & Pareto Ranking

```mermaid
sequenceDiagram
    autonumber
    participant Orch as ExperimentOrchestrator
    participant Reg as ExperimentRegistry
    participant Rank as ParetoRanker
    participant Disk as Artifact Storage (registry.json)

    Orch->>Reg: register_experiment(experiment_result)
    Reg->>Reg: Compute SHA-256 Hash & Check Duplicate
    Reg->>Rank: compute_pareto_frontier(all_records)
    Rank-->>Reg: Updated Records with Pareto Flags
    Reg->>Disk: Atomic write to registry.json
    Disk-->>Reg: Write Confirmed
    Reg-->>Orch: Registered ExperimentRecord
```

---

## 6. Knowledge Check (10 Questions)

1. What file persists the experiment catalog on disk?
2. What regex format is used for experiment IDs?
3. How does `ParetoRanker` define a non-dominated experiment?
4. What cryptographic check is performed by `ReproducibilityVerifier`?
5. How are exact duplicate experiments detected?
6. Which module handles catalog search and regex filtering?
7. What formats can be exported by `CatalogExporter`?
8. How is multi-criteria sorting specified in `ExperimentCatalog.search()`?
9. What Pydantic configuration protects `ExperimentRecord` from mutation?
10. Which function updates the catalog registry file atomically?

---

## 7. Practical Exercises

### Exercise 11.1: Run Catalog Unit Tests
Run `python -m pytest tests/unit/test_catalog.py` to verify registry CRUD operations, search filters, and Pareto frontier math.
