# ATHENA Deep-Dive: AI Research Scientist Guide

**Author:** ATHENA Quantitative Research Team  
**Audience:** Hari Om (Quantitative Researcher)  
**Parent Manual:** [`docs/ATHENA_USER_MANUAL.md`](file:///D:/Athena/docs/ATHENA_USER_MANUAL.md)  
**Status:** COMPLETE / AUTHORITATIVE  

---

## 1. AI Scientist Architecture Overview

The AI Research Scientist (`athena.scientist`) serves as an automated quantitative research assistant. Unlike generic conversational LLMs, the ATHENA Scientist is governed by a **Zero-Hallucination Architecture**:

```mermaid
flowchart TD
    UserQuery["User / Director Research Query"] --> QueryEngine["ResearchReasoningEngine"]
    QueryEngine --> Retriever["EvidenceRetriever: Search Catalog & KG"]
    Retriever --> EvidenceBundle["Assemble EvidenceBundle (Verified Metrics Only)"]
    EvidenceBundle --> LLMChoice{"NVIDIA API Key Available?"}
    
    LLMChoice -->|Yes| NVIDIA["NVIDIA AI Foundation API (Llama 3 70B Instruct)"]
    LLMChoice -->|No / Offline| Deterministic["DeterministicScientist (Rule-Based Synthesis)"]
    
    NVIDIA --> Draft["Draft LLM Response"]
    Deterministic --> FinalAnswer["Final Statistically Grounded Answer"]
    
    Draft --> Validator["CitationValidator (Audit Experiment IDs & Numbers)"]
    Validator --> AuditCheck{"All Claims Cited & Accurate?"}
    
    AuditCheck -->|Valid| FinalAnswer
    AuditCheck -->|Uncited or Hallucinated Metric| Fallback["Intercept & Fallback to DeterministicScientist"]
    
    FinalAnswer --> Output["ScientistAnswer (with Confidence & Citations)"]
```

---

## 2. Scientist & Director Relationship

The Scientist and Director operate as a strategic pair:

```mermaid
sequenceDiagram
    autonumber
    participant Director as Autonomous Research Director (ENG-20)
    participant Gate as Human Approval Gate
    participant Scientist as AI Research Scientist (ENG-19)
    participant Catalog as Experiment Catalog
    participant KG as Knowledge Graph

    Director->>Catalog: Query current empirical coverage
    Director->>Scientist: "Propose next research initiatives for EURUSD"
    Scientist->>Catalog: Retrieve completed experiment metrics
    Scientist->>Scientist: Calculate Information Gain & Bayesian Entropy
    Scientist-->>Director: Return Ranked ValidatedResearchProposals
    Director->>Director: Calculate Expected Value of Research (EVR)
    Director->>Gate: Request Approval Token for top initiative
    Gate-->>Director: Operator grants sign-off
    Director->>Catalog: Execute campaign & store results
    Catalog->>KG: Update nodes and edges
    KG-->>Scientist: Long-term memory refreshed
```

---

## 3. The Zero-Hallucination Citation Engine

The central scientific protection of `athena.scientist` is the `CitationValidator` (`athena.scientist.citation`):

### How Claims Are Verified:
1. **Metric Claims**: When the LLM asserts:  
   *"Experiment EXP_001 achieved a Sharpe ratio of 1.85 and DSR of 0.96"*  
   The validator parses the claim, loads the physical `report.json` for `EXP_001`, and compares the reported numbers against disk records.
2. **Tolerance Threshold**: Metrics must match within $\pm 0.001$.
3. **Uncited Evidence Error**: If the LLM generates a statement about market performance without citing an existing `experiment_id`, the validator raises `UncitedEvidenceError` and suppresses the output.

---

## 4. Evidence Bundles & Information Gain

Before sending context to an LLM, the `EvidenceBundleBuilder` packages:
- The top $K$ relevant experiment records.
- Historical Sharpe, DSR, and max drawdown distributions.
- Registered contradictions from the Knowledge Graph.
- Context bounds metadata (`BundleBoundsMetadata`) enforcing token limits.

### Information Gain Estimation
`InformationGainEstimator` computes the reduction in Shannon entropy across competing hypotheses. An experiment proposal that can decisively falsify two competing hypotheses receives a significantly higher utility score than an incremental parameter tweak.

---

## 5. Provider Configuration & Offline Fallback

### 1. NVIDIA AI Foundation Integration
- Configured in `.env`:
  ```env
  NVIDIA_API_KEY=nvapi-your-real-key
  ```
- Endpoint: Hosted Llama-3-70B-Instruct inference.
- Opt-in integration tests: `pytest -m "live_nvidia"`.

### 2. Deterministic Scientist (Offline Fallback)
If the host has no internet connection or `NVIDIA_API_KEY` is omitted:
- ATHENA seamlessly activates `DeterministicScientist`.
- Queries are answered using rule-based statistical summarization templates.
- Zero external API dependencies required for 100% functional research.
