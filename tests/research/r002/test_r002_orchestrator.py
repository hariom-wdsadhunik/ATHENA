"""Integration tests for ATHENA R002 Master Study Orchestrator."""

from datetime import date

import numpy as np

from athena.research.r002.models import (
    GateStatus,
    SessionTriplet,
)
from athena.research.r002.orchestrator import (
    CONFIRMATORY_DATASET_IDS,
    SECONDARY_4H_DATASET_IDS,
    R002Orchestrator,
)


def generate_mock_triplets(
    n_days: int = 150,
    l_mean: float = 0.015,
    a_mean: float = 0.008,
    ny_mean: float = 0.014,
    seed: int = 42,
) -> list[SessionTriplet]:
    """Generate mock SessionTriplet list for study testing."""
    rng = np.random.default_rng(seed)
    triplets = []
    for _ in range(n_days):
        a = float(rng.normal(a_mean, 0.001))
        l_val = float(rng.normal(l_mean, 0.002))
        ny = float(rng.normal(ny_mean, 0.002))
        triplets.append(
            SessionTriplet(
                trading_date=date(2025, 1, 1),
                asian_nsr=max(0.001, a),
                london_nsr=max(0.001, l_val),
                ny_nsr=max(0.001, ny),
            )
        )
    return triplets


def test_orchestrator_full_study_execution():
    """Verify complete R002 study execution across confirmatory and secondary datasets."""
    # Build mock dictionary with all 11 confirmatory datasets and 3 secondary 4H datasets
    mock_registry_data = {}

    # 11 Confirmatory datasets
    for i, d_id in enumerate(sorted(CONFIRMATORY_DATASET_IDS)):
        # Extract symbol
        if "XAUUSD" in d_id:
            sym = "XAUUSD"
        elif "EURUSD" in d_id:
            sym = "EURUSD"
        elif "GBPUSD" in d_id:
            sym = "GBPUSD"
        else:
            sym = "USDJPY"

        tf = d_id.split("_")[3].lower()
        trips = generate_mock_triplets(n_days=120, seed=100 + i)
        mock_registry_data[d_id] = (sym, tf, trips, 120, 0)

    # 3 Secondary 4H datasets
    for i, d_id in enumerate(sorted(SECONDARY_4H_DATASET_IDS)):
        if "XAUUSD" in d_id:
            sym = "XAUUSD"
        elif "GBPUSD" in d_id:
            sym = "GBPUSD"
        else:
            sym = "USDJPY"

        trips = generate_mock_triplets(n_days=120, seed=200 + i)
        mock_registry_data[d_id] = (sym, "4h", trips, 120, 0)

    # Execute study with small bootstrap count for fast test execution
    study_res = R002Orchestrator.execute_study(
        dataset_triplets=mock_registry_data,
        fwer_alpha=0.01,
        operational_floor=100,
        bootstrap_iterations=50,
        random_seed=42,
    )

    # 1. Scope & Count Verifications
    assert study_res.confirmatory_datasets_count == 11
    assert study_res.secondary_datasets_count == 3
    assert study_res.total_confirmatory_tests == 33  # 11 * 3
    assert study_res.scientific_firewall_confirmed is True

    # 2. Multiplicity & 4H Isolation Verification
    # Every confirmatory dataset must have adjusted p-values from the M=33 family
    for d_id in CONFIRMATORY_DATASET_IDS:
        res = study_res.dataset_results[d_id]
        assert res.is_confirmatory is True
        for c_res in res.contrasts.values():
            assert np.isfinite(c_res.p_value_adj)
            # Holm adjusted p >= raw p
            assert c_res.p_value_adj >= c_res.p_value_raw

    # Every secondary 4H dataset must be marked is_confirmatory=False
    for d_id in SECONDARY_4H_DATASET_IDS:
        res = study_res.dataset_results[d_id]
        assert res.is_confirmatory is False

    # 3. Robustness Gates Verification
    assert study_res.gate1.status in (GateStatus.PASS, GateStatus.FAIL)
    assert study_res.gate2.status in (GateStatus.PASS, GateStatus.FAIL)
    assert study_res.gate3.status in (GateStatus.PASS, GateStatus.FAIL)
    assert study_res.gate4.status in (GateStatus.PASS, GateStatus.FAIL)
