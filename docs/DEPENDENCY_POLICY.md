# ATHENA v2 — Institutional Dependency Management Policy

**Document Version:** v1.0.0  
**Status:** Approved Engineering Policy  
**Classification:** Institutional Technical Policy  

---

## 1. Purpose & Scope

This document defines the formal dependency management policy, versioning strategy, review workflow, and breaking-change checklist for **ATHENA v2**.

All software components, CI workflows, developer environments, and automated pipelines must strictly comply with this policy.

---

## 2. Source of Truth

The machine-readable configuration file **`pyproject.toml`** (PEP 621 compliant) is the **single source of truth** for all package dependencies and development tool configurations.

No secondary requirements file (`requirements.txt`, `Pipfile`, `environment.yml`) shall be created or maintained in the repository.

---

## 3. Dependency Versioning Strategy

ATHENA v2 enforces **Major Bounded Semantic Versioning Ranges (`pkg>=X.Y.Z,<(X+1).0.0`)** for all runtime and development dependencies.

### Policy Rationale
1. **Scientific Repeatability**: Prevents unannounced upstream major releases (e.g., Pydantic v3, NumPy 3.x) from breaking underlying mathematical array structures or floating-point representations.
2. **CI Stability**: Shields continuous integration build runs from breaking overnight due to third-party major API overhauls.
3. **Security Patches**: Allows automatic installation of non-breaking minor and patch bugfixes without requiring manual version bumps.

---

## 4. Runtime Dependencies Catalog

| Package Name | Bounded Constraint | Purpose / Module Rationale |
|:---|:---:|:---|
| `pydantic` | `>=2.7.0,<3.0.0` | Immutability policies, data schema validation, and YAML configuration parsing (`athena.config`, `athena.models`). |
| `pyyaml` | `>=6.0,<7.0` | Low-level YAML stream parsing for experiment configuration files (`athena.config`). |
| `pyarrow` | `>=15.0.0,<24.0.0` | Primary immutable columnar memory data model and Parquet storage layer (`athena.data`, `athena.storage`). |
| `numpy` | `>=1.26.0,<3.0.0` | Vectorized numerical operations, fractional differentiation, and sliding window transformations (`athena.features`). |
| `scipy` | `>=1.12.0,<2.0.0` | Statistical distributions, probability functions, and numerical stability checks (`athena.validation`). |
| `pandas` | `>=2.2.0,<4.0.0` | Time-series alignment and tabular data manipulation support (`athena.data`). |
| `structlog` | `>=24.1.0,<26.0.0` | Structured JSON logging with contextual metadata bindings (`athena.core.logging`). |
| `typer` | `>=0.12.0,<1.0.0` | CLI argument parsing, option validation, and command dispatch (`athena.cli`). |
| `fastapi` | `>=0.110.0,<1.0.0` | REST API workspace server (`athena.workspace.server`). |
| `uvicorn` | `>=0.28.0,<1.0.0` | ASGI web server for workspace REST API (`athena.workspace.server`). |
| `python-multipart` | `>=0.0.12,<1.0.0` | Multipart form data and file upload parsing (`athena.workspace.server.routes.datasets`). |

---

## 5. Development & Testing Dependencies Catalog

| Package Name | Bounded Constraint | Purpose / Module Rationale |
|:---|:---:|:---|
| `pytest` | `>=8.0.0,<10.0.0` | Main test runner and test assertion suite (`tests/`). |
| `pytest-cov` | `>=4.1.0,<7.0.0` | Automated test coverage measuring and HTML/XML reporting. |
| `hypothesis` | `>=6.100.0,<8.0.0` | Property-based testing for domain models and mathematical invariants. |
| `mypy` | `>=1.9.0,<2.0.0` | Institutional strict static type checker (`--strict` flag enforced). |
| `ruff` | `>=0.4.0,<1.0.0` | Ultra-fast PEP 8 linter, import sorter, and code style checker. |
| `types-pyyaml` | `>=6.0.12,<7.0.0` | Static type stub annotations for PyYAML stream parsing. |

---

## 6. Dependency Review & Upgrade Procedure

### Routine Maintenance
1. Review outdated packages quarterly via `pip list --outdated`.
2. Minor and patch version upgrades (`pkg>=1.26.0` to `pkg>=1.27.0`) may be submitted directly via Pull Request after passing full CI validation.

### Major Version Upgrade Workflow
Upgrading across a major semantic version boundary (e.g., `pydantic` 2.x to 3.x, or `numpy` 2.x to 3.x) requires:
1. **Architecture Decision Record (ADR)**: Create an ADR evaluating API changes, migration complexity, performance implications, and potential breaking changes.
2. **Feature Branch Verification**: Execute full unit, statistical, and zero-leakage test suites on an isolated feature branch.
3. **Benchmarking**: Verify that transformation and backtest latency metrics conform to non-functional technical requirements ([05_Technical_Requirements.md](05_Technical_Requirements.md)).

---

## 7. Breaking-Change Checklist

Before merging any dependency update PR, verify:

- [ ] `pip install -e .[dev]` completes without version conflicts.
- [ ] `pytest` passes 100% of unit and statistical tests.
- [ ] `mypy --strict src/` reports zero type errors.
- [ ] `ruff check src/ tests/` reports zero lint warnings.
- [ ] `pyproject.toml` contains bounded major upper limits (`<(X+1).0.0`).
- [ ] `docs/05_Technical_Requirements.md` and `docs/decisions/ADR-0001-core-technology-stack-and-type-system.md` match `pyproject.toml`.
