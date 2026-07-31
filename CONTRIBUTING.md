# Contributing to ATHENA v2

Thank you for your interest in contributing to ATHENA v2! ATHENA is a strictly governed quantitative research laboratory. All contributions must adhere to our engineering standards and constitutional directives.

---

## 🏛️ Guiding Directives

1. **Research Lab, Not Trading Bot**: ATHENA produces research artifacts and statistical validation reports. No execution logic, broker adapters, or order routing code will be accepted.
2. **Layered Architecture Discipline**: Respect the 9-Level Layered Architecture. Lower levels (e.g. `athena.core`) MUST NOT depend on higher levels (e.g. `athena.simulation`). Circular dependencies will fail CI.
3. **Immutability Policy**: Domain models in `athena.models` must remain frozen Pydantic models or PyArrow tables. State mutation in pipeline flows is prohibited.
4. **Zero-Leakage Guarantee**: Feature transformers must be audited for look-ahead temporal leakage.

---

## 🛠️ Development Workflow

### 1. Branching Strategy

We follow a GitFlow-inspired branching strategy:

- `main`: Production-ready releases tagged with Semantic Versioning (e.g., `v0.1.0`).
- `develop`: Integration branch for active feature development.
- `feature/<feature-name>`: Feature branches cut from `develop`.
- `fix/<bug-name>`: Bugfix branches cut from `develop`.
- `release/vX.Y.Z`: Release preparation branches.

### 2. Code Quality Checklist

Before submitting a Pull Request, ensure:

- [ ] 100% type hints compliant with `mypy --strict`.
- [ ] All unit and statistical tests pass via `pytest`.
- [ ] Code formatted according to `ruff`.
- [ ] Docstrings follow Google Python Style Guide.
- [ ] Documentation in `/docs` updated to reflect architectural changes.

---

## 📬 Pull Request Process

1. Open an issue describing the proposed change or bug fix.
2. Create a topic branch off `develop`.
3. Submit a Pull Request targeting `develop` using the provided PR template.
4. Require review approval from at least one core maintainer.
