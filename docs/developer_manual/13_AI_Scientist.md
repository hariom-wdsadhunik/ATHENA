# Chapter 13: AI Research Scientist Subsystem

## 1. Purpose

### Problem Solved
Quantitative research requires prioritizing which strategy hypotheses to test next out of an infinite search space of indicators, parameters, and timeframes. Naive grid search or random guessing wastes compute on uninformative experiments.

The **AI Research Scientist Subsystem** (`src/athena/scientist/`) acts as an autonomous quantitative reasoning agent. It uses **Expected Value of Information (EVOI)** mathematics, zero-hallucination citation verification, and Bayesian research planning to propose high-yield experiment proposals.

---

## 2. Architecture & File Structure

```
src/athena/scientist/
├── __init__.py          # AI Scientist exports
├── retriever.py         # EvidenceRetriever catalog search & citation lookup
├── analyzer.py          # ContradictionAnalyzer root cause classifier
├── evoi.py              # InformationGainEstimator & EVOI calculation engine
├── planner.py           # BayesianResearchPlanner for EVOI-ranked plans
├── recommender.py       # ScientistRecommender proposal generator
├── citation.py          # CitationEngine for zero-hallucination verification
├── confidence.py        # ConfidenceExplainer breakdown generator
├── reasoning.py         # ResearchReasoningEngine master facade
└── adapter.py           # CampaignScientistAdapter for campaign conversion
```

---

## 3. Expected Value of Information (EVOI) Engine (`src/athena/scientist/evoi.py`)

EVOI measures the reduction in entropy (information gain in bits) that an experiment provides regarding a research hypothesis:

$$\text{EVOI}(\mathcal{E}) = H(\mathcal{H}) - \mathbb{E}_{\mathcal{O}}[H(\mathcal{H} \mid \mathcal{O})]$$

Where:
- $H(\mathcal{H})$: Prior entropy of hypothesis space $\mathcal{H}$.
- $\mathbb{E}_{\mathcal{O}}[H(\mathcal{H} \mid \mathcal{O})]$: Expected posterior entropy given experiment outcome $\mathcal{O}$.

```python
class InformationGainEstimator:
    """Calculates information gain (in bits) and EVOI for proposed experiments."""
    
    def estimate_information_gain(self, hypothesis_space: list[dict[str, Any]]) -> float:
        # Computes Shannon entropy H = -sum(p * log2(p))
```

---

## 4. Citation Verification Engine (`src/athena/scientist/citation.py`)

To eliminate LLM hallucinations, `CitationEngine` verifies that every finding or proposal statement contains explicit, immutable backlinks (`[EXP_XXXXXX]`) to registered catalog experiments.

```python
class CitationEngine:
    """Verifies that all scientific claims link to real, reproducible catalog experiments."""
    
    def verify_citation(self, claim_text: str, catalog: ExperimentCatalog) -> bool:
        # 1. Extract EXP_XXXXXX regex tokens
        # 2. Check existence in catalog registry
        # 3. Assert metrics match catalog record exactly
```

---

## 5. Master Facade (`src/athena/scientist/reasoning.py`)

`ResearchReasoningEngine` coordinates the entire AI Scientist workflow:
```python
class ResearchReasoningEngine:
    """Master facade for AI Research Scientist capabilities."""

    def propose_experiments(self, top_k: int = 5) -> list[ExperimentProposal]:
        # 1. Inspect knowledge graph & catalog
        # 2. Identify knowledge gaps and high-contradiction areas
        # 3. Compute EVOI for candidate proposals
        # 4. Return top-k EVOI-ranked ExperimentProposal objects
```

---

## 6. Sequence Diagram: AI Scientist Reasoning Flow

```mermaid
sequenceDiagram
    autonumber
    participant UI as Workspace UI / REST API
    participant Reason as ResearchReasoningEngine
    participant EVOI as InformationGainEstimator
    participant Rec as ScientistRecommender
    participant Cite as CitationEngine

    UI->>Reason: propose_experiments(top_k=5)
    Reason->>Rec: generate_candidate_proposals()
    Rec-->>Reason: Candidate Proposals List
    loop For each Proposal
        Reason->>EVOI: estimate_information_gain(proposal)
        EVOI-->>Reason: EVOI Score (bits)
        Reason->>Cite: verify_citation(proposal)
        Cite-->>Reason: Citation Verified
    end
    Reason->>Reason: Sort by EVOI Descending
    Reason-->>UI: Top-5 EVOI-Ranked ExperimentProposals
```

---

## 7. Knowledge Check (10 Questions)

1. What mathematical concept is used by the AI Scientist to rank proposals?
2. How is Shannon entropy computed over hypothesis outcome probabilities?
3. What is the role of `CitationEngine`?
4. How does `ContradictionAnalyzer` classify causes of conflicting backtests?
5. What adapter converts scientist proposals into executable campaign hypotheses?
6. Which module estimates information gain in bits?
7. What regex pattern is used by `CitationEngine` to extract experiment backlinks?
8. What happens if a proposal text contains invalid or unverified citations in strict mode?
9. Name three capabilities exposed by `ResearchReasoningEngine`.
10. Which REST endpoint exposes AI Scientist reasoning to the SPA UI?

---

## 8. Practical Exercises

### Exercise 13.1: Run AI Scientist Unit Tests
Run `python -m pytest tests/unit/test_scientist.py` to verify EVOI calculations, proposal ranking, citation auditing, and reasoning engine handlers.
