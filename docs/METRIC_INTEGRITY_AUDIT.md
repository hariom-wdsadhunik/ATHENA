# ATHENA v3 — Metric Integrity Verification Audit

## 1. Overview

This document records the results of the post-hardening Metric Integrity Audit on the ATHENA v3 Autonomous Research Loop (`D:\Athena`).

The objective of this audit is to verify that ATHENA strictly distinguishes:
1. **Real Calculated Zero (`0.0`)**: A strategy evaluated via simulation/validation whose computed metric value is genuinely 0.0.
2. **Unavailable / Not Calculated (`None`)**: A metric that was not computed because simulation was not run, dataset was unavailable, or execution failed prior to metric calculation.

---

## 2. 0.0 Semantics Audit Table

| Location | Metric | Initial Implementation | Meaning Identified | Corrected Representation |
|---|---|---|---|---|
| `src/athena/research/execution.py` (L407-409) | `sharpe_ratio`, `max_drawdown`, `dsr_score` | Initialized to `0.0` | **Default / Not Calculated** | Initialized to `None` (`float \| None = None`). Set to float only upon simulation completion. |
| `src/athena/director/bridge/completion_callback.py` (L43-44) | `sharpe_val`, `dsr_val` | `float(latest_res.get("...", 0.0))` | **Default / Not Calculated** | Extracted directly as `float \| None`. |
| `src/athena/models/campaign.py` (L40-42) | `best_sharpe`, `average_dsr`, `average_sharpe` | `Field(0.0, ...)` | **Default / Not Calculated** | Updated model schema to `float \| None = Field(None, ...)`. |
| `src/athena/models/campaign.py` (L61-63) | `CampaignSummary` metrics | `Field(0.0, ...)` | **Default / Not Calculated** | Updated model schema to `float \| None = Field(None, ...)`. |
| `src/athena/workspace/server/routes/campaigns.py` (L241-243) | `average_sharpe`, `average_dsr`, `best_sharpe` | `camp.get("average_sharpe", 1.85)` | **Synthetic Fallback Constant** | Replaced with `camp.get("average_sharpe")` preserving `None`. |
| `src/athena/workspace/server/routes/experiments.py` (L27-36) | `dsr_score`, `win_rate`, `sortino`, etc. | `m.get("dsr_score", 0.85)` | **Synthetic Fallback Constant** | Extracted via helper `fmt_metric()` returning `None` if missing. |
| `src/athena/scientist/evidence/retriever.py` (L63-65) | `sharpe_ratio`, `deflated_sharpe_ratio` | `f"Sharpe={m.get('sharpe_ratio', 0.0):.2f}"` | **Fallback Format** | Formatted as `"Sharpe=UNAVAILABLE"` when metric is `None`. |

---

## 3. Scientific Integrity & Campaign Aggregation Rules

1. **Calculated Zero**: If an experiment runs and outputs `Sharpe = 0.0`, it is stored as `0.0` (type `float`). It is aggregated into `average_sharpe` and evaluated by Director/Scientist.
2. **Unavailable Metrics**: If an experiment fails or simulation does not run, metric values remain `None`.
3. **Aggregation Isolation**: Campaign metrics (`average_sharpe`, `average_dsr`, `best_sharpe`) aggregate **ONLY** valid calculated non-`None` metrics. Missing/failed experiments with `None` metrics do not dilute calculated averages or degrade campaign `best_sharpe`.
4. **Zero-Evidence Safety**: A campaign with 0 valid experiments or 0 calculated metrics maintains `average_sharpe = None`, `average_dsr = None`, `best_sharpe = None`.
5. **Downstream Safety**: Director prioritization, Knowledge Engine finding extraction, and AI Scientist evidence retrieval ignore `None` metrics and do not convert unavailable status into zero or synthetic evidence.

---

## 4. Quality Gate Evidence

- **`ruff`**: 0 errors across `src`, `tests`, `docs`.
- **`mypy --strict`**: 0 errors across 177 source files.
- **`pytest`**: 345 passed across unit and integration test suites (0 failures).
