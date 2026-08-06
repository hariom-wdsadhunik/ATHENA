# Chapter 15: Campaign Engine & Batch Execution

## 1. Purpose

### Problem Solved
Quantitative research requires evaluating hundreds or thousands of hypothesis variants in batch campaigns (e.g. testing 500 indicator variants across multiple symbols and timeframes). Running these ad-hoc leads to memory exhaustion, loss of execution state on crashes, and duplicate work.

The **Campaign Engine** (`src/athena/campaign/`) provides DAG dependency scheduling, topological sorting, checkpoint persistence, deduplication, and Bayesian evidence ledger accumulation across large experiment batches.

---

## 2. Architecture & File Structure

```
src/athena/campaign/
├── __init__.py          # Campaign Engine exports
├── models.py            # CampaignConfig, HypothesisVariant, CampaignLedger models
├── accumulator.py       # BayesianEvidenceAccumulator for campaign evidence
├── deduplicator.py      # DuplicateExperimentDetector digest checker
├── scheduler.py         # CampaignScheduler DAG topological sorter
└── engine.py            # CampaignEngine master batch executor
```

---

## 3. Campaign Data Models (`src/athena/campaign/models.py`)

```python
class HypothesisVariant(BaseModel):
    """Single hypothesis candidate inside a campaign."""
    
    model_config = ConfigDict(frozen=True)

    hypothesis_id: str = Field(description="Unique identifier (e.g. HYP_000102)")
    category: str = Field(description="Category: session_behavior, volatility, mean_reversion")
    symbol: str = Field(description="Ticker symbol")
    timeframe: str = Field(description="Timeframe resolution")
    parameters: dict[str, Any] = Field(description="Strategy hyperparameter map")
    parent_hypothesis_ids: list[str] = Field(default_factory=list)


class CampaignConfig(BaseModel):
    """Specification for a multi-hypothesis research sprint campaign."""
    
    model_config = ConfigDict(frozen=True)

    campaign_id: str = Field(description="Campaign ID (e.g. CMP_000001)")
    campaign_name: str = Field(description="Human-readable sprint name")
    hypotheses: list[HypothesisVariant] = Field(description="Array of 500+ hypothesis variants")
    batch_size: int = Field(default=25, description="Checkpoint batch size")
```

---

## 4. DAG Scheduler & Checkpoint Engine (`src/athena/campaign/scheduler.py` & `engine.py`)

1. **Topological Sort**: Resolves dependencies (`parent_hypothesis_ids`) between hypotheses to ensure prerequisite features/experiments execute first.
2. **Deduplication**: `DuplicateExperimentDetector` computes SHA-256 digests for each variant and skips previously evaluated experiments.
3. **Batch Checkpointing**: Executes hypotheses in batches (e.g. $25$ variants per batch) and writes checkpoint state (`campaign_ledger.json`) after every batch.
4. **Bayesian Evidence Accumulator**: Dynamically updates campaign belief state as backtests pass or fail.

---

## 5. Sequence Diagram: Campaign Batch Execution

```mermaid
sequenceDiagram
    autonumber
    participant UI as Workspace UI / CLI
    participant Engine as CampaignEngine
    participant Sched as CampaignScheduler
    participant Dedup as DuplicateDetector
    participant Orch as ExperimentOrchestrator
    participant Ledger as CampaignLedger

    UI->>Engine: run_campaign(config)
    Engine->>Sched: topological_sort(config.hypotheses)
    Sched-->>Engine: Ordered Execution Queue
    loop For each Batch of 25 Hypotheses
        Engine->>Dedup: filter_duplicates(batch)
        Dedup-->>Engine: New Unique Variants
        loop For each Variant in Batch
            Engine->>Orch: run_experiment(variant_config)
            Orch-->>Engine: ExperimentResult
        end
        Engine->>Ledger: save_checkpoint(batch_results)
        Ledger-->>Engine: Checkpoint Saved
    end
    Engine-->>UI: Campaign Summary Report (Total, Accepted, Rejected)
```

---

## 6. Knowledge Check (10 Questions)

1. What problem does the Campaign Engine solve?
2. What model defines an individual hypothesis variant?
3. How does `CampaignScheduler` order hypotheses with dependencies?
4. What is the default checkpoint batch size in `CampaignConfig`?
5. How does `DuplicateExperimentDetector` skip redundant experiments?
6. Which module maintains the persistent campaign evidence ledger?
7. What happens if a campaign execution crashes mid-way?
8. Name 5 categories of hypothesis variants used in ATHENA research sprints.
9. What method updates Bayesian belief scores as hypotheses complete?
10. Which REST endpoint exposes campaign status to the UI?

---

## 7. Practical Exercises

### Exercise 15.1: Run Campaign Unit Tests
Run `python -m pytest tests/unit/test_campaign.py` to verify DAG sorting, deduplication, batch checkpointing, and Bayesian evidence accumulation.
