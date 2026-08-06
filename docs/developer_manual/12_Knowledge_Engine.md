# Chapter 12: Knowledge Engine & Contradiction Graph

## 1. Purpose

### Problem Solved
Quantitative research produces hundreds of isolated findings (e.g. "RSI oversold works on EURUSD 5m", "RSI oversold fails on XAUUSD 1h"). Without an automated knowledge aggregation system:
- Findings remain siloed in individual backtest output folders.
- Contradictions between experiments across different symbols or timeframes are overlooked.
- Bayesian evidence from multiple trials is not accumulated.

The **Knowledge Engine** (`src/athena/knowledge/`) extracts structured finding nodes, updates Bayesian evidence factors, detects contradicting hypotheses, and builds an interactive **Research Knowledge Graph**.

---

## 2. Architecture & File Structure

```
src/athena/knowledge/
├── __init__.py          # Knowledge Engine exports
├── extractor.py         # FindingExtractor rule-based extractor
├── evidence.py          # BayesianEvidenceAggregator
├── contradiction.py     # ContradictionDetector engine
├── confidence.py        # ConfidenceScorer metric
├── graph.py             # ResearchKnowledgeGraph builder
└── engine.py            # KnowledgeEngine master coordinator
```

---

## 3. Finding Node Model & Bayesian Accumulation

### Finding Node (`extractor.py`)
```python
class FindingNode(BaseModel):
    """Structured knowledge finding extracted from experiment catalog."""
    
    model_config = ConfigDict(frozen=True)

    finding_id: str = Field(description="Unique finding identifier (e.g. FND_000012)")
    finding_type: str = Field(description="Type: alpha_signal, feature_importance, stability")
    statement: str = Field(description="Human-readable finding statement")
    confidence_score: float = Field(description="Confidence score (0.0 - 1.0)")
    source_experiment_ids: list[str] = Field(description="Backlinking experiment IDs")
    contradicting_finding_ids: list[str] = Field(default_factory=list)
```

### Bayesian Evidence Accumulation (`evidence.py`)
Accumulates evidence factors across independent strategy trials using Bayes' Rule:

$$\text{Posterior Odds} = \text{Prior Odds} \times \prod_{i=1}^{K} \text{Bayes Factor}_i$$

$$\text{Bayes Factor}_i = \frac{P(\text{Data}_i \mid \mathcal{H}_1)}{P(\text{Data}_i \mid \mathcal{H}_0)} \approx \frac{\text{PSR}_i}{1 - \text{PSR}_i}$$

---

## 4. Contradiction Detector (`src/athena/knowledge/contradiction.py`)

Identifies conflicting findings across experiments. For example:
- Finding $A$: "RSI Mean Reversion generates $+1.8$ Sharpe on EURUSD 5m."
- Finding $B$: "RSI Mean Reversion generates $-0.5$ Sharpe on EURUSD 1h."

`ContradictionDetector` flags Finding $A$ and Finding $B$ with bidirectional contradiction links (`contradicting_finding_ids`).

---

## 5. Sequence Diagram: Knowledge Graph Build Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant Orch as ExperimentOrchestrator
    participant Know as KnowledgeEngine
    participant Ext as FindingExtractor
    participant Bayes as EvidenceAggregator
    participant Contra as ContradictionDetector
    participant Graph as ResearchKnowledgeGraph

    Orch->>Know: build_knowledge_graph(catalog_records)
    Know->>Ext: extract_findings(catalog_records)
    Ext-->>Know: List of FindingNodes
    Know->>Bayes: accumulate_evidence(findings)
    Bayes-->>Know: Updated Confidence Scores
    Know->>Contra: detect_contradictions(findings)
    Contra-->>Know: Contradiction Links
    Know->>Graph: build_graph(findings, contradictions)
    Graph-->>Orch: ResearchKnowledgeGraph Object
```

---

## 6. Knowledge Check (10 Questions)

1. What are the 4 core functions of the Knowledge Engine?
2. How is a `FindingNode` structured?
3. How does Bayesian evidence accumulation update posterior confidence?
4. What constitutes a contradiction between two findings in ATHENA?
5. What visual graph format is produced by `ResearchKnowledgeGraph`?
6. Which module handles automated extraction of findings from catalog records?
7. What formula approximates the Bayes Factor from Probabilistic Sharpe Ratio?
8. How are source experiments linked to extracted findings?
9. What REST endpoint exposes the knowledge graph to the SPA UI?
10. What exception is raised if an invalid prior probability is supplied to the evidence aggregator?

---

## 7. Practical Exercises

### Exercise 12.1: Run Knowledge Engine Unit Tests
Run `python -m pytest tests/unit/test_knowledge.py` to verify finding extraction, Bayesian updating, contradiction detection, and graph JSON serialization.
