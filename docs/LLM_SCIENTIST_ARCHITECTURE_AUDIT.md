# ATHENA v3 — Task 21 Phase 1 Optional LLM Scientist Architecture Audit

**Document Status:** Complete & Verified  
**Audit Target Commit:** `54f1b17`  
**Scope:** Phase 1 — Architecture & Integration Audit Only (Zero Source Code Changes)  
**Author:** ATHENA Implementation Engineering  

---

## 1. Executive Summary

This document presents the Phase 1 Architectural Audit for **ATHENA Task 21 — Optional LLM Scientist Integration**.

The objective of Task 21 is to evaluate how an optional Large Language Model (LLM) reasoning layer can be integrated into ATHENA's existing AI Scientist engine (`src/athena/scientist/`) to enhance hypothesis generation, literature/evidence synthesis, and research plan formulation, without compromising ATHENA's core design invariants:

* **Empirical Integrity:** Empirical data, backtest metrics (Sharpe, DSR, PSR, Drawdown), and dataset SHA-256 hashes remain the absolute source of truth. LLM outputs are **never** treated as empirical evidence.
* **Deterministic Fallback:** The entire ATHENA system must remain 100% functional when zero LLM providers are configured or when APIs are offline.
* **Mandatory Human Approval:** All LLM-generated experiment proposals must pass through ATHENA's `HumanApprovalGate` before campaign execution.
* **Zero Foreign Contamination:** Core research computation, backtesting, and validation engines remain isolated from provider-specific SDKs.

---

## 2. Ancestry & Test Suite Reconciliation

### Repository State Verification
* **Current HEAD:** `54f1b17` (`docs(ops): verify task20 and audit private deployment readiness`)
* **Current Branch:** `main`
* **Ancestry Chain:**  
  `54f1b17` $\to$ `8596385` (feat: knowledge graph visualizer) $\to$ `2a185ea` (docs: audit knowledge graph) $\to$ `51e14d0` $\to$ `898406e` $\to$ `e8c1a39` (fix: metric availability semantics) $\to$ `bc61099` (fix: autonomous loop hardening).
* **Ancestry Verdict:** Verified 100% linear descent. The Knowledge Graph commits (`2a185ea`, `8596385`, `54f1b17`) are direct linear descendants of the metric-integrity commit (`e8c1a39`).

### Test Count Reconciliation
* **Metric Integrity Commit (`e8c1a39`):** Reported 345 total collected test items when property test parameters were expanded.
* **Knowledge Graph Commit (`8596385`):** Unit test baseline of 332 passed tests + 11 new tests added in `tests/unit/test_knowledge_graph_visualizer.py` = 343 passed tests.
* **Empirical Head Verification (`54f1b17`):**
  * `python -m pytest`: **343 PASSED** in 28.76s.
  * `python -m pytest tests/integration/test_autonomous_loop.py`: **13 PASSED** in 2.60s.
  * `python -m mypy --strict src`: **Success (0 errors across 177 files)**.
  * `python -m ruff check src tests docs`: **All checks passed**.

---

## 3. Existing AI Scientist & Evidence Architecture

ATHENA's AI Scientist subsystem (`src/athena/scientist/`) currently implements a rule-based Bayesian reasoning engine:

```
+-----------------------------------------------------------------------------------+
|                           AI Scientist Subsystem (`src/athena/scientist/`)        |
|                                                                                   |
|  - Reasoning Engine (`reasoning.py`): End-to-end facade                             |
|  - Evidence Retriever (`evidence/retriever.py`): Zero-copy catalog lookup        |
|  - Citation Engine (`evidence/citations.py`): Verifies SHA-256 & metric evidence  |
|  - Recommender (`recommender.py`): Deterministic zero-hallucination proposals    |
|  - Planner (`planner.py`): EVOI (Expected Value of Information) ranking           |
|  - Confidence Explainer (`confidence.py`): Score breakdown generator              |
+-----------------------------------------------------------------------------------+
```

### Current Strengths
1. **Zero Hallucination:** `ScientistRecommender` synthesizes `ExperimentProposal` objects derived strictly from verified catalog records.
2. **Immutable Citations:** `Citation` models (`src/athena/scientist/models.py`) link every claim back to an experiment ID or finding ID with cryptographic SHA-256 hashes.
3. **Evidence Retriever:** `EvidenceRetriever` fetches bounded evidence bundles across `ExperimentCatalog` and `ResearchKnowledgeGraph`.

---

## 4. Current Gaps & Missing Abstractions

To support an optional LLM reasoning provider safely, Task 21 must address four key architectural gaps:

1. **Missing Provider Abstraction:** There is currently no `LLMProvider` interface or adapter mechanism.
2. **Unbounded Context Formatting:** `EvidenceRetriever` returns domain objects rather than a serializable, token-bounded `EvidenceBundle` prompt payload.
3. **Post-LLM Response Validation Gate:** No validation layer exists to verify that an LLM response contains only valid ATHENA citation IDs and supported strategy names.
4. **LLM Operational Metadata Isolation:** Operational metrics (tokens, latency, prompt version) must be tracked separately from empirical research performance metrics (Sharpe, DSR).

---

## 5. Proposed LLM Architecture & Boundary

```
                                    [ Human Researcher ]
                                             |
                                             v
                             +-------------------------------+
                             |    ScientistReasoningEngine   |
                             +-------------------------------+
                                             |
                     +-----------------------+-----------------------+
                     |                                               |
                     v                                               v
     +-------------------------------+               +-------------------------------+
     |  Deterministic Recommender    |               |      LLM Scientist Adapter    |
     |   (Rule-based Fallback)       |               |     (Optional Provider)       |
     +-------------------------------+               +-------------------------------+
                     |                                               |
                     |                                       +-------+-------+
                     |                                       |               |
                     |                                       v               v
                     |                                 OpenAI / Claude    Ollama / Local
                     |                                       |               |
                     |                                       +-------+-------+
                     |                                               |
                     |                                               v
                     |                               +-------------------------------+
                     |                               | Post-LLM Citation Validator   |
                     |                               +-------------------------------+
                     |                                               |
                     +-----------------------+-----------------------+
                                             |
                                             v
                             +-------------------------------+
                             |      ExperimentProposal       |
                             +-------------------------------+
                                             |
                                             v
                             +-------------------------------+
                             |      HumanApprovalGate        |
                             +-------------------------------+
                                             |
                                             v
                             +-------------------------------+
                             |   Research Execution Engine   |
                             +-------------------------------+
```

---

## 6. Provider Abstraction Recommendation

Introduce an abstract base interface `AbstractLLMProvider` in `src/athena/scientist/llm/provider.py`:

```python
class AbstractLLMProvider(ABC):
    @abstractmethod
    def generate_research_reasoning(
        self,
        context: EvidenceBundle,
        prompt_template: str,
    ) -> LLMProviderResponse:
        """Generate structured reasoning over a bounded ATHENA EvidenceBundle."""
        pass
```

### Provider Implementations
* `OpenAIProvider`: Calls OpenAI Chat Completions API with structured JSON schema outputs.
* `AnthropicProvider`: Calls Anthropic Messages API with tool-use JSON constraints.
* `OllamaProvider`: Calls local Ollama REST endpoint for zero-cloud private execution.
* `DeterministicFallbackProvider`: Invokes `ScientistRecommender` when no cloud/local LLM is configured.

---

## 7. Evidence Bundle & Grounding Contract

The LLM must never receive unstructured access to the filesystem. `EvidenceRetriever` will construct a token-bounded `EvidenceBundle`:

```python
class EvidenceBundle(BaseModel):
    query: str
    target_symbol: str
    target_timeframe: str
    available_findings: list[Finding]
    available_experiments: list[ExperimentRecord]
    active_contradictions: list[ContradictionAnalysis]
    allowed_strategy_names: list[str]
    allowed_feature_names: list[str]
    max_tokens: int = 4000
```

---

## 8. Citation & Provenance Validation Gate

Before any LLM-generated response is accepted into ATHENA, it must pass through `CitationValidator`:

1. **ID Verification:** Every `citation_id` in the LLM response must exist in the input `EvidenceBundle`.
2. **Strategy Name Verification:** The proposed strategy name must exist in ATHENA's `STRATEGY_REGISTRY`.
3. **Metric Integrity Verification:** Any numeric metric mentioned in the text must match the actual catalog value or be discarded.

If validation fails, ATHENA automatically falls back to `DeterministicFallbackProvider`.

---

## 9. Structured Output Schema

The LLM will be constrained to output JSON conforming to `ScientistLLMResponse`:

```python
class ScientistLLMResponse(BaseModel):
    reasoning_summary: str
    cited_experiment_ids: list[str]
    cited_finding_ids: list[str]
    contradiction_assessment: str
    proposed_hypothesis: str
    proposed_strategy_name: str
    proposed_parameters: dict[str, Any]
    uncertainty_notes: str
    token_usage: dict[str, int]
```

---

## 10. Human Approval Integration

All `ExperimentProposal` objects generated by the LLM Scientist pass through ATHENA's existing `HumanApprovalGate`:

$$\text{LLM Proposal} \xrightarrow{\text{Citation Validation}} \text{ExperimentProposal} \xrightarrow{\text{HumanApprovalGate}} \text{Single-Use Token} \xrightarrow{\text{Campaign Dispatch}}$$

Zero direct execution is allowed. The human researcher retains 100% control over research campaigns.

---

## 11. Deterministic Fallback & Failure Matrix

| Failure Condition | Action | Fallback Strategy | System Status |
| :--- | :--- | :--- | :--- |
| No API key configured | Fallback | `DeterministicFallbackProvider` | **Operational** |
| Provider timeout / 5xx | Fallback | Log warning, return rule-based proposal | **Operational** |
| Malformed JSON output | Fallback | Log warning, return rule-based proposal | **Operational** |
| Invalid Citation ID | Fallback | Reject response, return rule-based proposal | **Operational** |
| Network offline | Fallback | Use local Ollama or rule-based fallback | **Operational** |

---

## 12. Architectural Fit Audit & Readiness Scores

| Subsystem | Readiness Score | Justification | Required Before Task 21 |
| :--- | :---: | :--- | :---: |
| **Data Engine (`athena.data`)** | **GREEN** | Parquet data loading and sanitization fully hardened. | No |
| **Research Execution (`athena.research`)** | **GREEN** | Thread-safe campaign lifecycle and execution engine. | No |
| **Validation Engine (`athena.validation`)** | **GREEN** | Walk Forward, CPCV, and Monte Carlo engines verified. | No |
| **Evidence System (`athena.scientist.evidence`)** | **GREEN** | Citation engine and `EvidenceRetriever` ready. | No |
| **Knowledge Engine (`athena.knowledge`)** | **GREEN** | Pydantic graph models and contradiction detector verified. | No |
| **AI Scientist (`athena.scientist`)** | **YELLOW** | Requires `AbstractLLMProvider` & `EvidenceBundle` abstractions. | Yes (Task 21.1) |
| **Director & Approval Gate (`athena.director`)** | **GREEN** | `HumanApprovalGate` and replay protection verified. | No |
| **Campaign Manager (`athena.models.campaign`)** | **GREEN** | Campaign lifecycle and REST endpoints fully operational. | No |

---

## 13. Scope Limits & Non-Goals

* **NO** live broker trade execution or order placement.
* **NO** replacing Python backtesting/validation engines with LLM judgment.
* **NO** direct LLM campaign dispatching without human approval.
* **NO** mandatory cloud LLM subscription required to run ATHENA.
* **NO** mixing LLM operational token metrics with empirical backtest performance metrics.

---

## 14. 7-Gate Acceptance Checklist (Task 21)

* **GATE 1 — FUNCTIONAL:** Optional LLM reasoning generates valid, grounded `ExperimentProposal` objects.
* **GATE 2 — FAILURE:** Seamless fallback to `ScientistRecommender` on provider timeout, API failure, or malformed JSON.
* **GATE 3 — REGRESSION:** All 343 unit/integration tests pass cleanly without requiring an active LLM API key.
* **GATE 4 — SCIENTIFIC INTEGRITY:** Un-cited or fabricated LLM assertions are rejected by `CitationValidator`.
* **GATE 5 — LAYERING:** Provider-specific SDKs are isolated inside `src/athena/scientist/llm/providers/`.
* **GATE 6 — DOCUMENTATION:** Updated technical debt, decision log, and developer documentation.
* **GATE 7 — GIT:** Clean git commits dual-pushed to `main` and `develop`.

---

## 15. Phased Implementation Roadmap

* **Task 21.1 — Provider Abstraction Interface (`AbstractLLMProvider` & `LLMProviderResponse`)**
* **Task 21.2 — Evidence Bundle & Grounding Engine (`EvidenceBundleBuilder`)**
* **Task 21.3 — Structured Output Schema (`ScientistLLMResponse`)**
* **Task 21.4 — Post-LLM Citation Validation Gate (`CitationValidator`)**
* **Task 21.5 — Deterministic Fallback Integration (`DeterministicFallbackProvider`)**
* **Task 21.6 — Local Ollama & Cloud Provider Adapters (`OllamaProvider`, `OpenAIProvider`)**
* **Task 21.7 — Human Approval Gate Wiring (`ExperimentProposal` conversion)**
* **Task 21.8 — Workspace REST Routes & UI Setting Controls**
* **Task 21.9 — Comprehensive Unit & Mock Provider Test Suite**
* **Task 21.10 — Quality Gate Verification & Audit Report**

---

## 16. Final Verdict & Readiness Assessment

**VERDICT: APPROVED FOR TASK 21 PHASE 2 IMPLEMENTATION**

ATHENA's architecture is fully mature and ready for optional LLM Scientist integration. The existing evidence retrieval, citation engine, knowledge graph, and human approval boundaries provide an ideal foundation for grounding LLM reasoning safely while guaranteeing 100% scientific integrity and deterministic fallback capabilities.
