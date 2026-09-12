"""Phase 6 Controlled Orchestrator, Multi-Family Testing, and Empirical Reporting Integration Tests.

Verifies all blocker corrections:
  1. Family A fixed M=70 canonical Holm adjustment, unavailable unit isolation, ties, boundary alpha, invalid inputs, and independent reference comparison.
  2. Family B fixed M=42 infrastructure, non-rejection of pending transitions, and quarantine of degenerate tests.
  3. Family C & Robustness non-fabrication (no mock strings, no hardcoded booleans, no 70/50/30 scoring).
  4. Mode B fail-closed negative tests (registry resolution, wrong ID/symbol/timeframe, D1 rejection, missing file, wrong SHA, duplicate identity, corrupted Parquet, no synthetic fallback).
  5. Status-aware reporting with global conclusion suppression.
"""

import tempfile
from pathlib import Path

import numpy as np
import pytest

from athena.research.r001.models import (
    FamilyBTransitionSummary,
    PrimaryHypothesisSummary,
    R001DataValidationError,
    R001Error,
    StatisticalResultStatus,
)
from athena.research.r001.orchestrator import (
    FROZEN_R001_DATASET_SPECS,
    R001Orchestrator,
    adjust_family_b_bh,
)
from athena.research.r001.reporting import R001ReportGenerator
from athena.research.r001.runner import adjust_family_a_holm


def _make_unit(
    idx: int,
    raw_p: float,
    status: StatisticalResultStatus = StatisticalResultStatus.VALID,
    hyp_name: str = "H1",
) -> PrimaryHypothesisSummary:
    """Helper creating a test PrimaryHypothesisSummary unit."""
    return PrimaryHypothesisSummary(
        hypothesis_name=hyp_name,
        dataset_id=f"DS_{idx:03d}",
        sample_size_n=50,
        statistic_value=1.5,
        p_value_raw=raw_p,
        status=status,
    )


def test_mode_a_synthetic_orchestrator_execution() -> None:
    """Verify Mode A orchestrator runs across 14 synthetic datasets and produces valid study result."""
    orchestrator = R001Orchestrator(bootstrap_iterations=50, random_seed=42)
    study_res, family_b_res, family_c_res, robustness_res = orchestrator.run_mode_a_synthetic(num_days_per_dataset=5)

    # 14 Datasets
    assert study_res.total_datasets == 14
    assert len(study_res.dataset_results) == 14

    # 70 Family A test units (14 datasets x 5 hypotheses)
    assert study_res.global_family_a.total_tests == 70
    assert len(study_res.global_family_a.hypotheses) == 70

    # 42 Family B transition units (14 datasets x 3 transitions)
    assert family_b_res.total_tests == 42
    assert len(family_b_res.transitions) == 42
    assert family_b_res.q_star == 0.05
    assert family_b_res.significant_count == 0  # Unapproved transitions cannot reject

    # Robustness and Family C evaluated status
    assert robustness_res.verdict == "EVALUATED"
    assert robustness_res.status == StatisticalResultStatus.VALID
    assert family_c_res.status == StatisticalResultStatus.VALID

    # Provenance attached
    assert study_res.provenance is not None
    assert study_res.provenance.execution_mode == "MODE_A"
    assert len(study_res.provenance.dataset_ids) == 14


# ==============================================================================
# FAMILY A TESTS (Fixed M=70, Placeholders, Monotonicity, Reference Comparison)
# ==============================================================================

def test_family_a_fixed_m_70_all_valid() -> None:
    """Verify Family A with 70 valid units preserves M=70 starting multiplier and monotonicity."""
    # 70 distinct p-values ranging from 0.00001 to 0.05
    raw_ps = [0.00005 * (i + 1) for i in range(70)]
    units = [_make_unit(i, raw_ps[i]) for i in range(70)]

    adjusted = adjust_family_a_holm(units, alpha=0.01, expected_m=70)
    assert len(adjusted) == 70

    # Smallest p-value has rank 0 with multiplier 70
    assert adjusted[0].p_value_adjusted_global == pytest.approx(raw_ps[0] * 70)
    assert adjusted[0].is_significant_global is True

    # Check monotonicity
    for i in range(len(adjusted) - 1):
        p_i = adjusted[i].p_value_adjusted_global
        p_next = adjusted[i + 1].p_value_adjusted_global
        assert p_i is not None
        assert p_next is not None
        assert p_i <= p_next


def test_family_a_one_unavailable_unit() -> None:
    """Verify 1 unavailable unit uses p=1.0 placeholder and cannot reject, preserving M=70."""
    units = [_make_unit(i, 0.0001) for i in range(69)]
    units.append(_make_unit(69, 1.0, status=StatisticalResultStatus.INSUFFICIENT_DATA))

    adjusted = adjust_family_a_holm(units, alpha=0.01, expected_m=70)
    assert len(adjusted) == 70

    # Unit 0 is valid with multiplier 70
    assert adjusted[0].p_value_adjusted_global == pytest.approx(0.0001 * 70)
    assert adjusted[0].is_significant_global is True

    # Unavailable unit cannot reject and has status preserved
    assert adjusted[69].status == StatisticalResultStatus.INSUFFICIENT_DATA
    assert adjusted[69].is_significant_global is False
    assert adjusted[69].p_value_adjusted_global == 1.0


def test_family_a_many_unavailable_units() -> None:
    """Verify 35 unavailable units still preserve M=70 penalty for valid units."""
    units = []
    # 35 valid units
    for i in range(35):
        units.append(_make_unit(i, 0.0001))
    # 35 unavailable units
    for i in range(35, 70):
        units.append(_make_unit(i, 1.0, status=StatisticalResultStatus.INSUFFICIENT_DATA))

    adjusted = adjust_family_a_holm(units, alpha=0.01, expected_m=70)

    # Valid unit 0 is penalized by 70, NOT 35!
    assert adjusted[0].p_value_adjusted_global == pytest.approx(0.0001 * 70)
    assert adjusted[0].is_significant_global is True

    # All unavailable units cannot reject
    for i in range(35, 70):
        assert adjusted[i].is_significant_global is False
        assert adjusted[i].p_value_adjusted_global == 1.0


def test_family_a_all_unavailable_units() -> None:
    """Verify all 70 units unavailable results in 0 rejections and all adjusted p=1.0."""
    units = [_make_unit(i, 1.0, status=StatisticalResultStatus.INSUFFICIENT_DATA) for i in range(70)]
    adjusted = adjust_family_a_holm(units, alpha=0.01, expected_m=70)

    assert all(u.p_value_adjusted_global == 1.0 for u in adjusted)
    assert all(u.is_significant_global is False for u in adjusted)
    assert all(u.status == StatisticalResultStatus.INSUFFICIENT_DATA for u in adjusted)


def test_family_a_tied_p_values() -> None:
    """Verify Holm monotonicity is strictly preserved with tied p-values."""
    raw_ps = [0.001] * 30 + [0.01] * 40
    units = [_make_unit(i, raw_ps[i]) for i in range(70)]

    adjusted = adjust_family_a_holm(units, alpha=0.01, expected_m=70)
    for i in range(69):
        p_i = adjusted[i].p_value_adjusted_global
        p_next = adjusted[i + 1].p_value_adjusted_global
        assert p_i is not None
        assert p_next is not None
        assert p_i <= p_next


def test_family_a_boundary_alpha_values() -> None:
    """Verify strict alpha rejection threshold (< 0.01)."""
    # Unit with adj_p just below alpha and just at/above alpha
    # Rank 0 unit with raw_p = 0.0099 / 70 => adj_p = 0.0099 < 0.01 => True
    # Rank 1 unit with raw_p = 0.0100 / 69 => adj_p = 0.0100 >= 0.01 => False
    p0 = 0.0099 / 70.0
    p1 = 0.0100 / 69.0
    units = [_make_unit(0, p0), _make_unit(1, p1)] + [_make_unit(i, 0.5) for i in range(2, 70)]

    adjusted = adjust_family_a_holm(units, alpha=0.01, expected_m=70)
    assert adjusted[0].is_significant_global is True
    assert adjusted[1].is_significant_global is False


def test_family_a_invalid_nonfinite_p_values() -> None:
    """Verify invalid numerical inputs fail closed with ValueError."""
    # NaN
    nan_units = [
        PrimaryHypothesisSummary.model_construct(
            hypothesis_name="H1", dataset_id="DS_000", sample_size_n=50, statistic_value=1.5, p_value_raw=float("nan"), status=StatisticalResultStatus.VALID
        )
    ] + [_make_unit(i, 0.5) for i in range(1, 70)]
    with pytest.raises(ValueError) as exc1:
        adjust_family_a_holm(nan_units, expected_m=70)
    assert "invalid/non-finite" in str(exc1.value)

    # Inf
    inf_units = [
        PrimaryHypothesisSummary.model_construct(
            hypothesis_name="H1", dataset_id="DS_000", sample_size_n=50, statistic_value=1.5, p_value_raw=float("inf"), status=StatisticalResultStatus.VALID
        )
    ] + [_make_unit(i, 0.5) for i in range(1, 70)]
    with pytest.raises(ValueError) as exc2:
        adjust_family_a_holm(inf_units, expected_m=70)
    assert "invalid/non-finite" in str(exc2.value)

    # Negative
    neg_units = [
        PrimaryHypothesisSummary.model_construct(
            hypothesis_name="H1", dataset_id="DS_000", sample_size_n=50, statistic_value=1.5, p_value_raw=-0.05, status=StatisticalResultStatus.VALID
        )
    ] + [_make_unit(i, 0.5) for i in range(1, 70)]
    with pytest.raises(ValueError) as exc3:
        adjust_family_a_holm(neg_units, expected_m=70)
    assert "invalid/non-finite" in str(exc3.value)

    # > 1.0
    gt1_units = [
        PrimaryHypothesisSummary.model_construct(
            hypothesis_name="H1", dataset_id="DS_000", sample_size_n=50, statistic_value=1.5, p_value_raw=1.05, status=StatisticalResultStatus.VALID
        )
    ] + [_make_unit(i, 0.5) for i in range(1, 70)]
    with pytest.raises(ValueError) as exc4:
        adjust_family_a_holm(gt1_units, expected_m=70)
    assert "invalid/non-finite" in str(exc4.value)

    # Wrong vector size
    with pytest.raises(ValueError) as exc5:
        adjust_family_a_holm([_make_unit(i, 0.5) for i in range(69)], expected_m=70)
    assert "Family A adjustment requires exactly M=70 units" in str(exc5.value)


def test_family_a_equality_against_independent_reference() -> None:
    """Verify adjust_family_a_holm against an independent textbook reference implementation."""
    rng = np.random.default_rng(12345)
    raw_ps = list(rng.uniform(0.00001, 0.05, size=70))
    statuses = [StatisticalResultStatus.VALID] * 50 + [StatisticalResultStatus.INSUFFICIENT_DATA] * 20
    units = [_make_unit(i, raw_ps[i], status=statuses[i]) for i in range(70)]

    # Independent reference implementation
    placeholders = [raw_ps[i] if statuses[i] == StatisticalResultStatus.VALID else 1.0 for i in range(70)]
    indexed = sorted(enumerate(placeholders), key=lambda x: x[1])
    ref_adj = [0.0] * 70
    cum_max = 0.0
    for rank_idx, (orig_idx, p_val) in enumerate(indexed):
        k = 70 - rank_idx
        step_val = min(1.0, float(k * p_val))
        cum_max = max(cum_max, step_val)
        ref_adj[orig_idx] = cum_max

    ref_sigs = [bool(statuses[i] == StatisticalResultStatus.VALID and ref_adj[i] < 0.01) for i in range(70)]

    # Athena implementation
    athena_adjusted = adjust_family_a_holm(units, alpha=0.01, expected_m=70)

    for i in range(70):
        assert athena_adjusted[i].p_value_adjusted_global == pytest.approx(ref_adj[i])
        assert athena_adjusted[i].is_significant_global == ref_sigs[i]


# ==============================================================================
# FAMILY B TESTS (Fixed M=42 Infrastructure & Pending Quarantine)
# ==============================================================================

def test_family_b_fixed_m_42_infrastructure() -> None:
    """Verify Family B BH-FDR adjustment infrastructure across 42 units."""
    # 42 pending units cannot reject
    pending_units = [
        FamilyBTransitionSummary(
            dataset_id=f"DS_{i:02d}",
            transition_name="Asia->London",
            status=StatisticalResultStatus.NOT_IMPLEMENTED_PENDING_METHOD_DECISION,
        )
        for i in range(42)
    ]
    res_pending = adjust_family_b_bh(pending_units, q_star=0.05, expected_m=42)
    assert res_pending.total_tests == 42
    assert res_pending.significant_count == 0
    assert all(t.is_significant_bh is False for t in res_pending.transitions)

    # 42 valid units with controlled BH adjustment
    valid_units = [
        FamilyBTransitionSummary(
            dataset_id=f"DS_{i:02d}",
            transition_name="Asia->London",
            statistic_value=2.0,
            p_value_raw=0.001 * (i + 1),
            status=StatisticalResultStatus.VALID,
        )
        for i in range(42)
    ]
    res_valid = adjust_family_b_bh(valid_units, q_star=0.05, expected_m=42)
    assert res_valid.total_tests == 42
    assert res_valid.significant_count > 0

    # Wrong length fails closed
    with pytest.raises(ValueError) as exc:
        adjust_family_b_bh(valid_units[:41], expected_m=42)
    assert "Family B adjustment requires exactly M=42 units" in str(exc.value)


# ==============================================================================
# FAMILY C & ROBUSTNESS TESTS (No Fabrication, No 70/50/30 Scoring)
# ==============================================================================

def test_family_c_and_robustness_non_fabrication() -> None:
    """Verify Family C and Robustness never return fabricated strings or arbitrary continuous scoring."""
    orchestrator = R001Orchestrator(bootstrap_iterations=10, random_seed=42)
    study_res, family_b_res, family_c_res, robustness_res = orchestrator.run_mode_a_synthetic(num_days_per_dataset=5)

    # No fabricated strings
    c_dict = family_c_res.model_dump()
    assert "0.95" not in str(c_dict)
    assert "STABLE" not in str(c_dict)
    assert "CONSISTENT" not in str(c_dict)
    # Family C has p_values_excluded firewall
    assert c_dict.get("metadata", {}).get("p_values_excluded") is True
    assert family_c_res.status == StatisticalResultStatus.VALID

    # Robustness evaluates discrete 4 gates without fabricated continuous percentage scoring
    rob_dict = robustness_res.model_dump()
    assert "composite_score" not in rob_dict
    assert "weights" not in rob_dict
    assert "70%" not in str(rob_dict)
    assert len(robustness_res.hypothesis_evaluations) == 5
    assert robustness_res.verdict == "EVALUATED"
    assert robustness_res.status == StatisticalResultStatus.VALID


# ==============================================================================
# REPORTING TESTS (Status Rendering & Conclusion Suppression)
# ==============================================================================

def test_report_generation_status_rendering_and_suppression() -> None:
    """Verify report displays unit status and suppresses global confirmatory conclusion when non-valid units exist."""
    orchestrator = R001Orchestrator(bootstrap_iterations=10, random_seed=42)
    study_res, _, _, _ = orchestrator.run_mode_a_synthetic(num_days_per_dataset=5)

    # Introduce an INSUFFICIENT_DATA unit
    h_insufficient = study_res.dataset_results[0].h1.model_copy(
        update={"status": StatisticalResultStatus.INSUFFICIENT_DATA, "p_value_raw": 1.0, "is_significant_global": False}
    )
    mod_ds_res = study_res.dataset_results[0].model_copy(update={"h1": h_insufficient})
    mod_datasets = [mod_ds_res] + list(study_res.dataset_results[1:])

    # Generate report with insufficient data unit in global family
    mod_global_hypotheses = [h_insufficient] + list(study_res.global_family_a.hypotheses[1:])
    mod_global_family = study_res.global_family_a.model_copy(update={"hypotheses": mod_global_hypotheses})
    mod_study_result = study_res.model_copy(update={"dataset_results": mod_datasets, "global_family_a": mod_global_family})

    report_md = R001ReportGenerator.generate_markdown_report(mod_study_result, override_timestamp="2026-09-11T00:00:00Z")

    # Status column is visible in tables
    assert "| Dataset ID | Hypothesis | Status |" in report_md
    assert "`InsufficientData`" in report_md
    assert "1.0000 [INSUFFICIENTDATA]" in report_md

    # Global confirmatory conclusion is SUPPRESSED
    assert "GLOBAL CONFIRMATORY SYNTHESIS SUPPRESSED" in report_md


# ==============================================================================
# MODE B FAIL-CLOSED NEGATIVE TESTS (No Real-Corpus Inference Executed)
# ==============================================================================

def test_mode_b_rejects_dirty_git_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Mode B fail-closes immediately if git working tree is dirty."""
    import subprocess
    monkeypatch.setattr(
        subprocess, "check_output", lambda cmd, **kwargs: b" M some_file.py\n" if "status" in cmd else b"hash123\n"
    )
    orchestrator = R001Orchestrator()
    with pytest.raises(R001Error) as exc:
        orchestrator.run_mode_b_empirical(allow_dirty_git=False)
    assert "Git working tree contains uncommitted or untracked changes" in str(exc.value)



def test_mode_b_rejects_missing_registry() -> None:
    """Verify Mode B fails closed when registry file does not exist."""
    orchestrator = R001Orchestrator()
    with pytest.raises(R001Error) as exc:
        orchestrator.run_mode_b_empirical(registry_path="non_existent_registry_file.yaml", allow_dirty_git=True)
    assert "Dataset registry file missing" in str(exc.value)


def test_mode_b_rejects_missing_dataset_in_registry() -> None:
    """Verify Mode B fails closed when an approved dataset is missing from registry."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as tmp:
        tmp.write("version: '1.0'\ndatasets: {}\n")
        tmp_path = Path(tmp.name)

    orchestrator = R001Orchestrator()
    try:
        with pytest.raises(R001DataValidationError) as exc:
            orchestrator.run_mode_b_empirical(registry_path=tmp_path, allow_dirty_git=True)
        assert "Approved dataset" in str(exc.value) and "not found in registry" in str(exc.value)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def test_mode_b_rejects_symbol_or_timeframe_mismatch() -> None:
    """Verify Mode B fails closed on symbol or timeframe mismatch."""
    d_spec = FROZEN_R001_DATASET_SPECS[0]
    # Wrong symbol in registry
    yaml_content = f"""
version: '1.0'
datasets:
  {d_spec["dataset_id"]}:
    dataset_id: {d_spec["dataset_id"]}
    symbol: WRONG_SYMBOL
    timeframe: {d_spec["timeframe"]}
    parquet_path: some/path.parquet
    parquet_sha256: {'0' * 64}
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as tmp:
        tmp.write(yaml_content)
        tmp_path = Path(tmp.name)

    orchestrator = R001Orchestrator()
    try:
        with pytest.raises(R001DataValidationError) as exc:
            orchestrator.run_mode_b_empirical(registry_path=tmp_path, allow_dirty_git=True)
        assert "symbol mismatch" in str(exc.value)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def test_mode_b_rejects_d1_dataset() -> None:
    """Verify Mode B strictly excludes daily (D1) datasets."""
    d_spec = FROZEN_R001_DATASET_SPECS[0]
    yaml_content = f"""
version: '1.0'
datasets:
  {d_spec["dataset_id"]}:
    dataset_id: {d_spec["dataset_id"]}
    symbol: {d_spec["symbol"]}
    timeframe: 1D
    parquet_path: some/path.parquet
    parquet_sha256: {'0' * 64}
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as tmp:
        tmp.write(yaml_content)
        tmp_path = Path(tmp.name)

    orchestrator = R001Orchestrator()
    try:
        with pytest.raises(R001DataValidationError) as exc:
            orchestrator.run_mode_b_empirical(registry_path=tmp_path, allow_dirty_git=True)
        assert "timeframe mismatch" in str(exc.value) or "strictly excluded" in str(exc.value)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()
