# ATHENA v2 — Implementation Roadmap

This document outlines the multi-phase implementation roadmap for ATHENA v2 Quantitative Research Laboratory.

---

## 📍 Phase 1: Foundation Release (v0.1.0) — [COMPLETED]

- [x] Complete `/docs` documentation architecture (00-09 documents).
- [x] Level 0 Core Infrastructure (`athena.core` exceptions, registry, result, logging, events, metadata).
- [x] Level 0.5 Canonical Domain Models (`athena.models`).
- [x] Level 1 Configuration Engine (`athena.config`).
- [x] Level 2 Data Ingestion & Sanitization (`athena.data`).
- [x] Level 3 Feature Engineering & Zero-Leakage Audit (`athena.features`).
- [x] Level 4 Strategy SDK (`athena.strategy`).
- [x] Level 5 Simulation Engine & Drag Models (`athena.simulation`).
- [x] Level 6 Statistical Validation & CPCV (`athena.validation`).
- [x] Level 7 Storage & Reporting (`athena.storage`, `athena.reporting`).
- [x] Level 8 Pipeline Orchestrator & CLI (`athena.cli`).
- [x] Automated GitHub Actions CI workflow & release setup.

---

## 📍 Phase 2: Advanced Feature Engineering (v0.2.0)

- [ ] Microstructure feature transformers (Order Flow Imbalance, Volume-Weighted Average Price, Roll Spread).
- [ ] Wavelet decomposition and Hilbert-Huang transform feature modules.
- [ ] Automated feature selection based on Mean Decrease Impurity (MDI) and Single Feature Importance (SFI).
- [ ] Multi-asset correlation and cointegration feature pipelines.

---

## 📍 Phase 3: Machine Learning & Portfolio Optimization (v0.3.0)

- [ ] Meta-labeling framework for signal filtering (Triple Barrier Method).
- [ ] Hierarchical Risk Parity (HRP) portfolio optimization engine.
- [ ] Nested Clustered Optimization (NCO) for covariance matrix conditioning.
- [ ] Support for ONNX model inference within feature transformers.

---

## 📍 Phase 4: Distributed Computing & Cloud Integration (v0.4.0)

- [ ] Ray / Dask distributed computing backend for CPCV cross-validation.
- [ ] AWS S3 / Google Cloud Storage repository backends.
- [ ] Real-time research stream listener for paper testing.
