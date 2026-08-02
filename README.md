# ATHENA v2 — Quantitative Research Laboratory

![CI Build](https://github.com/ATHENA-Research-Lab/ATHENA/actions/workflows/ci.yml/badge.svg)
![Version](https://img.shields.io/badge/version-v0.1.0-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)
![Architecture](https://img.shields.io/badge/architecture-9--Level%20Layered-orange.svg)

> **ATHENA is a Quantitative Research Laboratory**, designed for mathematical feature discovery, statistical hypothesis validation, and execution drag simulation. It is **NOT** a trading bot, automated execution engine, or Expert Advisor (EA).

---

## 🏛️ System Architecture

ATHENA v2 adheres to a strict **9-Level Layered Architecture** with zero circular dependencies:

```text
Level 8: CLI & Entry Points (athena.cli)
Level 7: Experiment Orchestration, Reporting & Storage (athena.orchestrator, athena.reporting, athena.storage)
Level 6: Statistical Validation & Cross-Validation (athena.validation)
Level 5: Simulation & Drag Engine (athena.simulation)
Level 4: Strategy SDK & Signal Generators (athena.strategy)
Level 3: Feature Engineering & Zero-Leakage Audit (athena.features)
Level 2: Data Ingestion & Sanitization (athena.data)
Level 1: Pydantic Configuration Schemas (athena.config)
Level 0.5: Canonical Domain Models (athena.models)
Level 0: Core Infrastructure & Primitives (athena.core)
```

---

## 🚀 Quick Start

### Installation

```bash
git clone https://github.com/ATHENA-Research-Lab/ATHENA.git
cd ATHENA
python -m pip install -e .
```

### Run Experiment CLI

```bash
athena run --config examples/experiment_config.yaml --output artifacts/
```

### Validate Configuration

```bash
athena validate-config examples/experiment_config.yaml
```

---

## 🧪 Testing & Verification

Run the full unit and zero-leakage statistical test suite:

```bash
python -m pytest
```

---

## 📖 Documentation Architecture

Comprehensive documentation resides in `/docs`:

- [`00_README.md`](docs/00_README.md) — Documentation Architecture & Navigation Index
- [`01_Constitution.md`](docs/01_Constitution.md) — Core Engineering Directives & Non-Negotiable Directives
- [`02_Architecture.md`](docs/02_Architecture.md) — 9-Level Layered System Architecture Specifications
- [`03_Developer_Guide.md`](docs/03_Developer_Guide.md) — Git Workflow, Branching Strategy & Code Quality
- [`04_Research_Methodology.md`](docs/04_Research_Methodology.md) — PSR, DSR & Zero-Leakage Protocols
- [`05_Technical_Requirements.md`](docs/05_Technical_Requirements.md) — Hardware, Performance SLAs & Schemas
- [`06_Implementation_Roadmap.md`](docs/06_Implementation_Roadmap.md) — Level 0-8 Development Roadmap
- [`07_API_Reference.md`](docs/07_API_Reference.md) — Comprehensive Class & Function API Reference
- [`08_Experiment_Catalog.md`](docs/08_Experiment_Catalog.md) — Research Experiments & Reproducibility Matrix
- [`09_QA_Handbook.md`](docs/09_QA_Handbook.md) — Verification Procedures & Test Matrices

---

## 📜 License

This project is licensed under the [MIT License](LICENSE).
