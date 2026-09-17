# ATHENA Version Governance

**Document Version:** v1.1.0
**Status:** RATIFIED
**Date:** 2026-09-17
**Decision:** MODEL A — DUAL VERSION SEMANTICS
**Classification:** Institutional Governance Policy

---

## Current Release

- **Official Release Tag**: `refs/tags/v1.0.0`
- **Annotated Tag Object**: `7378b930e6ff1bf69f9e82da7b6de9e73db352a9`
- **Tagged Commit Hash**: `a4056c298ca300ec59822171cad6477f9c50a805`
- **Release Verification**: Verified 100% green across independent final release gates (`TASK-06`).
- **Milestone Scope**: First production milestone release of the ATHENA Quantitative Research Laboratory, establishing complete R001 and R002 empirical closures, the 9-level layered system architecture, the closed autonomous research loop, and the 24-cell multi-symbol market dataset corpus.

---

## Current Package Version

- **PEP 621 Package Declaration**: `pyproject.toml` declares `version = "2.0.0"`
- **Package Description**: `"ATHENA v2 — Quantitative Research Laboratory"`
- **Workspace REST API Health Endpoint**: `/api/v1/health` returns `{"status": "healthy", "version": "2.0.0", ...}`
- **Workspace Web UI Navbar**: Header badge renders `v2.0.0`
- **Backup System Manifest**: `scripts/backup_athena.ps1` records `"athena_version" = "2.0.0"`
- **Research Reporting Engine**: `src/athena/reporting/builder.py` records `athena_version="2.0.0"`

---

## Version Surfaces

Below is the complete inventory of all ATHENA version surfaces across repository code, configuration, documentation, scripts, and test suites:

| Location | Surface Type | Declared Version | Semantic Role | Source of Truth? |
|---|---|---|---|---|
| `git tag v1.0.0` | Git Annotated Tag | `v1.0.0` | Platform Milestone Release | **Yes** (Platform Release) |
| `README.md` (line 6) | Shields Badge | `v1.0.0` | External Platform Status | No (Reflects Git tag) |
| `pyproject.toml` (line 7) | PEP 621 Metadata | `2.0.0` | Python Distribution Package | **Yes** (Package Metadata) |
| `pyproject.toml` (line 8) | Package Description | `"ATHENA v2..."` | Architecture Generation | Informational |
| `src/athena/workspace/server/app.py` (line 34) | FastAPI Metadata | `2.0.0` | OpenAPI / REST App Spec | Derived from Package |
| `src/athena/workspace/server/app.py` (line 68) | Health Route Response | `2.0.0` | Live Service Health API | Derived from Package |
| `src/athena/workspace/static/index.html` (line 42) | UI Header Badge | `v2.0.0` | Workspace UI User Display | Derived from App Spec |
| `scripts/backup_athena.ps1` (line 211) | PowerShell Manifest | `2.0.0` | Disaster Recovery Manifest | Derived from pyproject |
| `src/athena/reporting/builder.py` (line 227) | Report Metadata | `2.0.0` | Empirical Report Provenance | Derived from Package |
| `tests/unit/test_workspace_ui.py` (line 36) | Pytest Assertion | `2.0.0` | UI Health Route Contract | Validation Contract |
| `tests/unit/test_backup_restore.py` (line 130) | Pytest Assertion | `2.0.0` | Backup Manifest Contract | Validation Contract |
| `tests/test_reporting_enhancement.py` (line 332) | Pytest Assertion | `2.0.0` | Report Spec Contract | Validation Contract |
| `docs/00_README.md` through `09_QA_Handbook.md` | Doc Header Metadata | `v2.0.0` | Technical Specification Suite | **Yes** (Architecture v2) |
| `docs/02_Architecture.md` (line 3) | Doc Header Metadata | `v1.0.0` | Architectural Reference | Aligned to Release v1.0 |
| `docs/07_API_Reference.md` (line 3) | Doc Header Metadata | `v1.0.0` | Public Interface Reference | Aligned to Release v1.0 |
| `docs/V1_1_BACKLOG.md` (line 13) | Backlog Header | `v1.0.0` (Pkg `2.0.0`) | Post-Release Roadmap | Explicit Dual Record |
| `CHANGELOG.md` (line 13) | Keep a Changelog | `v1.0.0` | Release Progression History | Release Journal |

---

## Historical Evidence

An audit of the Git revision history from repository genesis reveals the following trajectory:

1. **Initial Foundation (2026-07-31)**:
   - Commit `67041368eb130eb7552869a028679f9dd012fbca` initialized the repository with:
     ```toml
     [project]
     name = "athena"
     version = "2.0.0"
     description = "ATHENA v2 — Quantitative Research Laboratory"
     ```
   - Simultaneously, Git tag `v0.1.0` was placed at commit `67041368eb130eb7552869a028679f9dd012fbca`.
   - The foundational technical documentation suite (`docs/00_README.md` through `docs/09_QA_Handbook.md`) was authored declaring `Document Version: v2.0.0` to denote "ATHENA Generation 2" (the modern research platform succeeding an earlier prototype).
2. **Empirical Milestones (2026-08 through 2026-09)**:
   - Tag `r001-empirical-complete` was established at commit `95f8425` upon scientific completion of Study R001.
   - Throughout research programs R001 and R002, `pyproject.toml` remained unchanged at `version = "2.0.0"`.
3. **Maturity Audit & v1.0 Synchronization (2026-09-15)**:
   - `docs/FINAL_INTEGRATION_MATURITY_AUDIT.md` evaluated repository readiness for the "ATHENA v1.0" platform production release milestone.
   - Task `TASK-04 / ENG-13` synchronized `docs/02_Architecture.md` and `docs/07_API_Reference.md`, updating their document versions to `v1.0.0` while preserving `2.0.0` in the API health route specification.
4. **License Alignment & v1.0 Release Tagging (2026-09-16)**:
   - Task `TASK-05` aligned the license metadata in `pyproject.toml` to MIT (`a4056c298ca300ec59822171cad6477f9c50a805`).
   - Task `TASK-06` executed the independent release gate and created the annotated Git tag `v1.0.0` pointing to commit `a4056c298ca300ec59822171cad6477f9c50a805`.
   - Task `TASK-07` documented in `docs/V1_1_BACKLOG.md`: `- Release Version: v1.0.0 (Package athena v2.0.0 per PEP 621)`.

---

## Versioning Models Considered

### Model A: Dual Semantics (Platform Milestone vs. Architecture Generation)
- **Platform Release Tag**: `v1.0.0` (advancing to `v1.0.1`, `v1.1.0`, etc.)
- **Python Package Version**: `2.0.0` (advancing to `2.0.1`, `2.1.0`, etc.)
- **Rationale**: Separates repository-level operational release milestones (v1.0 platform maturity) from internal codebase generation ("ATHENA v2" architecture).
- **Precedent**: Established on day 1 (tag `v0.1.0` alongside `version = "2.0.0"`).

### Model B: Unified Release Alignment (All Surfaces Align to v1.0.x)
- **Platform Release Tag**: `v1.0.0`
- **Python Package Version**: `1.0.0` (advancing to `1.0.1`, `1.1.0`, etc.)
- **Rationale**: Eliminates cognitive divergence between Git tags and `pyproject.toml`. External consumers cloning `v1.0.0` install package `athena==1.0.0`.
- **Precedent**: Standard practice in open-source Python libraries.

### Model C: Coordinated Major Generation (All Surfaces Align to v2.x)
- **Platform Release Tag**: Advance next tag directly to `v2.0.0` or `v2.0.1`
- **Python Package Version**: `2.0.0`
- **Rationale**: Retains the established "ATHENA v2" identity across all surfaces and documentation, retiring the "v1.0" milestone label for all future release tags.

---

## Repository Evidence

The repository exhibits evidence supporting both Model A and Model B:

1. **Evidence for Model A**:
   - The dual numbering existed from the very first commit (`6704136` had tag `v0.1.0` and package `2.0.0`).
   - Active unit tests explicitly test and enforce `"version": "2.0.0"` in API routes, backup manifests, and report builders.
   - `docs/V1_1_BACKLOG.md` explicitly recognized `Release Version: v1.0.0 (Package athena v2.0.0 per PEP 621)`.
2. **Evidence for Model B**:
   - `README.md` displays `![Version](https://img.shields.io/badge/version-v1.0.0-blue.svg)`.
   - Core architecture and API references were updated to `Document Version: v1.0.0` during pre-release synchronization.
   - Python ecosystem conventions strongly favor 1:1 parity between Git release tags and `pyproject.toml` version.

Because no formal Architecture Decision Record (ADR) explicitly ratified the dual-semantics model prior to v1.0 tagging, **repository evidence remains ambiguous regarding long-term architectural intent**.

---

## Ratified Decision: Model A (Dual Version Semantics)

> [!NOTE]
> **GOVERNANCE DECISION RATIFIED BY PROJECT OWNER**
> Under TASK-10 mandate, the project owner has formally selected and ratified **MODEL A — DUAL VERSION SEMANTICS** as the authoritative repository versioning policy.

### Core Policy:
1. **Git Release Tags**: Represent **ATHENA Platform Milestone Releases** (`v1.0.0`, `v1.1.0`, `v1.2.0`, etc.).
2. **Python Package Version**: Declares **ATHENA Architecture and Codebase Generation** (`2.0.0` for ATHENA v2).
3. **Internal Package Surfaces**: All package-derived surfaces (FastAPI app metadata, `/api/v1/health` response, Workspace UI navbar badge, disaster recovery backup manifest, report builder provenance, and associated unit test assertions) report `2.0.0` without alteration.
4. **Platform Baseline**: `v1.0.0` is the first formal integrated platform release and remains permanently immutable at commit `a4056c298ca300ec59822171cad6477f9c50a805`.
5. **Future Releases**: Future platform milestone releases continue under the `v1.x` sequence (`v1.1.0`, etc.) unless an explicit, future architecture milestone dictates otherwise.

---

## Contributor Versioning Rules

1. **Platform Releases**: Tracked via Git annotated release tags (`vMAJOR.MINOR.PATCH`, e.g., `v1.0.0`, `v1.1.0`).
2. **Package / Architecture Generation**: Declared in `pyproject.toml` (`version = "2.0.0"` for ATHENA v2). Identifies the codebase architecture generation.
3. **No Automatic Version Coupling**: Do NOT increment or alter `pyproject.toml` package version merely because a platform milestone tag is created.
4. **Package Generation Governance**: Any alteration to the package version requires explicit version-governance review and project owner authorization.
5. **Platform Release Tagging**: A formal platform milestone release requires an annotated Git tag following a clean independent release gate.
6. **Tag Immutability**: Never delete, move, retag, or overwrite an existing release tag.
7. **Documentation Disambiguation**: Technical documentation must explicitly distinguish whether it refers to the platform release milestone (`v1.0.0`) or the codebase architecture generation (`ATHENA v2 / 2.0.0`).

---

## Consequences of Each Model

| Dimension | Option A (Dual Semantics) | Option B (Unified v1.x) | Option C (Unified v2.x) |
|---|---|---|---|
| **Code Churn** | None (0 files modified) | Moderate (~8 code/doc/test files) | Minimal (doc updates only) |
| **Test Impact** | 0 test changes | Updates 3 test files (`test_workspace_ui.py`, `test_backup_restore.py`, `test_reporting_enhancement.py`) | 0 test changes |
| **API Contract** | Preserves `/api/v1/health` returning `2.0.0` | Breaking change for clients checking `version == "2.0.0"` | Preserves `/api/v1/health` returning `2.0.0` |
| **PyPI / Distribution** | Version is `2.0.0` | Downgrades version from `2.0.0` to `1.0.0` (can cause wheel cache priority issues if ever distributed) | Version remains `2.0.0` |
| **External Clarity** | Requires explaining platform milestone vs codebase generation | Maximum clarity (tag matches package) | High clarity (retires v1.0 label) |

---

## Release Tag Immutability

Under ALL models, the following rule is absolute and permanent:

> [!CAUTION]
> **GIT TAG `v1.0.0` IS PERMANENTLY IMMUTABLE**
> The Git tag `v1.0.0` points strictly to commit `a4056c298ca300ec59822171cad6477f9c50a805`.
> It MUST NEVER be deleted, moved, retagged, or overwritten under any circumstance.
> Any version alignment decided by the project owner will be implemented via normal forward commits on `main` for subsequent tags (`v1.0.1`, `v1.1.0`, or `v2.0.1`).
