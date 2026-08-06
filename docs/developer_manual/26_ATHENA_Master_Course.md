# ATHENA Master Engineering Course

The **ATHENA Master Engineering Course** is a 5-level structured curriculum designed to transform software engineers into world-class quantitative systems architects.

---

## Level 1: Beginner (Quantitative Framework Basics)

### Topics
- Core Architecture & Data Models (`src/athena/core/`)
- Pydantic Immutability (`model_config = ConfigDict(frozen=True)`)
- Exception Hierarchy (`AthenaError`, `DatasetError`, `FeatureError`)
- Environment Setup & Quality Gates (`ruff`, `mypy --strict`, `pytest`)

### Required Reading
- Chapter 1: Project Overview
- Chapter 2: System Architecture
- Chapter 5: v3 Dataset Management Platform

### Exercises
1. Run complete quality gate suite (`python -m ruff check src tests scratch`, `python -m mypy --strict src`, `python -m pytest`).
2. Import a raw CSV market dataset using `DatasetService` via Python API.
3. Inspect `DatasetMetadata` and `DatasetValidationResult` objects.

### Mini Project
- Write a Python script in `scratch/` that imports 3 MT5 CSV files (`XAUUSD`, `EURUSD`, `GBPUSD`), evaluates data quality health scores, and outputs a summary markdown table.

### Code Review Checklist
- [ ] No `for` loops used for basic row iteration.
- [ ] All Pydantic models set to `frozen=True`.
- [ ] 100% MyPy strict type annotations present.

### Completion Checklist
- [ ] Passed 289 unit tests.
- [ ] Ingested 3 market datasets cleanly.

---

## Level 2: Intermediate (Features & Signal Generation)

### Topics
- Feature Transformers (`FeatureTransformer`, RSI, ATR, Volatility, FracDiff)
- Zero-Leakage Auditing (`ZeroLeakageAudit`)
- Strategy SDK & Signal Representation (`SignalSeries` $[-1.0, +1.0]$)
- Vectorized Simulation & Linear Drag Slippage

### Required Reading
- Chapter 6: Feature Engineering Pipeline & Audit
- Chapter 7: Strategy SDK & Signal Models
- Chapter 8: Vectorized Simulation Engine & Drag Models

### Exercises
1. Build a custom `BollingerBandsFeatureTransformer` in `src/athena/features/transformers.py`.
2. Run `ZeroLeakageAudit` on your transformer to verify zero lookahead bias.
3. Implement a `DualEMABreakoutStrategy` in `src/athena/strategy/sdk.py`.

### Mini Project
- Create a complete feature pipeline combining RSI(14), Volatility(20), and your custom Bollinger Bands. Execute a backtest simulation on XAUUSD 5m data and plot equity curves using `SVGVisualizer`.

### Code Review Checklist
- [ ] Zero-leakage audit passes for all new feature transformers.
- [ ] Signal weights strictly bounded within $[-1.0, +1.0]$.
- [ ] Performance metrics match expected mathematical formulas.

### Completion Checklist
- [ ] Added 1 custom transformer with zero data leakage.
- [ ] Generated signals for 100,000+ market rows.

---

## Level 3: Advanced (Statistical Validation & Cataloging)

### Topics
- Combinatorial Purged Cross-Validation (CPCV)
- Purging and Embargoing Boundary Isolation
- Deflated Sharpe Ratio (DSR), Probabilistic Sharpe Ratio (PSR), PBO
- Experiment Catalog Persistence & Pareto Frontier Ranking

### Required Reading
- Chapter 9: Statistical Validation & Overfitting Prevention
- Chapter 10: Reporting Engine & Visualizations
- Chapter 11: Experiment Registry & Catalog

### Exercises
1. Configure a 6-split, 2-test fold CPCV evaluation for a strategy.
2. Calculate DSR and PSR scores over 50 strategy trial variants.
3. Compute the Pareto frontier across Sharpe Ratio vs Max Drawdown.

### Mini Project
- Execute a 100-variant hyperparameter grid search. Pass results through CPCV, calculate DSR/PBO, auto-register non-dominated candidates in `artifacts/catalog/registry.json`, and export an HTML TearSheet.

### Code Review Checklist
- [ ] CPCV folds correctly apply purging and embargoing.
- [ ] Pareto frontier logic correctly identifies non-dominated candidates.
- [ ] HTML TearSheets render pure inline SVG charts cleanly.

### Completion Checklist
- [ ] Successfully computed CPCV and DSR over 100 trials.
- [ ] Exported 1 standalone HTML TearSheet.

---

## Level 4: Expert (AI Scientist & Autonomous Director)

### Topics
- Knowledge Engine & Contradiction Graph (`ResearchKnowledgeGraph`)
- AI Research Scientist & Expected Value of Information (EVOI)
- Citation Verification Engine (`CitationEngine`)
- Autonomous Research Director 7-State FSM & Human Approval Gate

### Required Reading
- Chapter 12: Knowledge Engine & Contradiction Graph
- Chapter 13: AI Research Scientist Subsystem
- Chapter 14: Autonomous Research Director Subsystem
- Chapter 15: Campaign Engine & Batch Execution

### Exercises
1. Build a `ResearchKnowledgeGraph` from 20 catalog experiment records.
2. Estimate EVOI (information gain in bits) for 5 candidate research proposals.
3. Execute a 7-state Director FSM cycle with a simulated human approval sign-off.

### Mini Project
- Build a 500-hypothesis batch campaign using `CampaignEngine`. Execute in checkpointed batches of 25 variants, update Bayesian evidence scores, and generate an executive sprint report.

### Code Review Checklist
- [ ] Every AI Scientist claim includes verified `[EXP_XXXXXX]` backlinks.
- [ ] Director FSM strictly enforces the `GATE_WAITING` state before executing high-risk campaign operations.
- [ ] Campaign engine correctly restores state from `campaign_ledger.json` checkpoints.

### Completion Checklist
- [ ] Executed 500-hypothesis sprint campaign cleanly.
- [ ] Verified Zero-Hallucination citations across all generated proposals.

---

## Level 5: Architect (Full System Integration & Extensions)

### Topics
- FastAPI Workspace REST API Routers
- WebSocket Live Event Broadcast Infrastructure
- Vanilla ES Module SPA UI & Hash Routing
- Performance Profiling & Production Deployment

### Required Reading
- Chapter 16: REST API Architecture & OpenAPI Specifications
- Chapter 17: WebSocket Real-Time Infrastructure
- Chapter 18: Interactive Workspace SPA UI Architecture
- Chapter 19: Performance Engineering & Optimization
- Chapter 20: Testing & Verification Strategy
- Chapter 21: Debugging & Troubleshooting Guide
- Chapter 22: Extending ATHENA (Developer Recipes)
- Chapter 23: Common Engineering Pitfalls & Sharp Edges
- Chapter 24: Architectural Decision Records (ADRs)
- Chapter 25: Framework Glossary & Quantitative Definitions

### Exercises
1. Implement a custom REST API endpoint in `src/athena/workspace/server/routes/`.
2. Add a live WebSocket broadcast event listener in `src/athena/workspace/static/js/ws.js`.
3. Scaffold a new interactive SPA view component in `src/athena/workspace/static/js/components/`.

### Mini Project
- Build an end-to-end ATHENA v3 Extension: Add a custom feature, a strategy, a REST endpoint, and an interactive SPA UI widget. Verify that 100% of unit tests pass, MyPy strict type checks pass, and Ruff lint checks pass cleanly.

### Code Review Checklist
- [ ] 100% MyPy `--strict` compliance across all source files.
- [ ] All 289 unit tests pass in `pytest`.
- [ ] SPA UI component builds using pure Vanilla ES Modules with zero framework dependencies.
- [ ] All 25 chapters of the ATHENA Developer Manual fully understood.

### Completion Checklist
- [ ] Completed ATHENA Architect Certification! 🎓
