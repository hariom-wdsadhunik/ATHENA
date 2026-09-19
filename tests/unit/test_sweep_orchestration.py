"""Comprehensive unit and property test suite for ATHENA Multi-Experiment Orchestrator (ENG-11)."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import numpy as np
import pyarrow as pa
import pytest
from typer.testing import CliRunner

from athena.cli import app
from athena.config import ExperimentConfig
from athena.core.exceptions import AthenaOptimizationError
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.optimization.builder import SearchSpace
from athena.orchestration.checkpoint import SweepCheckpointManager
from athena.orchestration.engine import (
    MultiExperimentOrchestrator,
    apply_parameters_to_config,
    compute_sweep_digest,
)
from athena.orchestration.exceptions import (
    SweepGuardrailError,
    SweepResumeError,
)
from athena.orchestration.models import (
    SweepConfig,
    SweepResult,
    SweepStatus,
    TrialStatus,
)


def create_sample_ohlcv_table(num_bars: int = 100) -> pa.Table:
    """Create deterministic in-memory OHLCV PyArrow table with >= 30 bars for DSR/PSR validation."""
    base_time = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
    timestamps = [base_time + timedelta(minutes=i) for i in range(num_bars)]
    # Create sine-wave pattern for positive and distinct trades across parameters
    closes = [100.0 + 5.0 * np.sin(i / 5.0) + (i % 3) * 0.5 for i in range(num_bars)]
    highs = [c + 2.0 for c in closes]
    lows = [c - 2.0 for c in closes]
    opens = [c - 0.5 for c in closes]

    return pa.Table.from_arrays(
        [
            pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
            pa.array(["BTCUSDT"] * num_bars, type=pa.string()),
            pa.array(opens, type=pa.float64()),
            pa.array(highs, type=pa.float64()),
            pa.array(lows, type=pa.float64()),
            pa.array(closes, type=pa.float64()),
            pa.array([10.0] * num_bars, type=pa.float64()),
        ],
        schema=OHLCV_PYARROW_SCHEMA,
    )


def create_base_experiment_config_dict() -> dict[str, Any]:
    """Create valid base experiment configuration dictionary."""
    return {
        "experiment_id": "exp_base_sweep",
        "researcher": "Quantitative Researcher",
        "dataset": {
            "symbol": "BTCUSDT",
            "timeframe": "1m",
            "start_date": "2024-01-01T00:00:00Z",
            "end_date": "2024-01-01T02:00:00Z",
            "source_uri": "dummy.parquet",
        },
        "feature_pipeline": {
            "transformers": [
                {"name": "FractionalDiffTransformer", "parameters": {"d": 0.4}},
                {"name": "RollingZScoreTransformer", "parameters": {"window": 20}},
            ]
        },
        "strategy": {
            "class_name": "MeanReversionStrategy",
            "parameters": {"zscore_col": "zscore_20", "entry_threshold": 1.5},
        },
        "simulation": {"initial_capital": 100000.0},
        "validation": {"benchmark_sharpe": 0.0, "confidence_level": 0.95, "trials_count": 1},
    }


class TestSweepExpansionAndGuardrails:
    """Tests 1-10: Search space expansion, PRNG determinism, and resource guardrails."""

    def test_01_deterministic_grid_expansion(self) -> None:
        """1. Verify grid search expands full Cartesian product with deterministic ordering."""
        space = SearchSpace({
            "param_a": [10, 20],
            "param_b": ["x", "y", "z"],
        })
        combos = space.generate_grid_combinations()
        assert len(combos) == 6
        assert combos[0] == {"param_a": 10, "param_b": "x"}
        assert combos[1] == {"param_a": 10, "param_b": "y"}
        assert combos[2] == {"param_a": 10, "param_b": "z"}
        assert combos[3] == {"param_a": 20, "param_b": "x"}
        assert combos[4] == {"param_a": 20, "param_b": "y"}
        assert combos[5] == {"param_a": 20, "param_b": "z"}

    def test_02_grid_combination_count(self) -> None:
        """2. Verify calculate_total_combinations accurately computes product size."""
        space = SearchSpace({
            "a": [1, 2, 3],
            "b": [10, 20],
            "c": [100, 200, 300, 400],
        })
        assert space.calculate_total_combinations() == 24

    def test_03_deterministic_random_sampling(self) -> None:
        """3. Verify random search sampling with explicit generator is deterministic."""
        space = SearchSpace({
            "period": {"type": "int", "low": 10, "high": 50, "step": 5},
            "factor": {"type": "float", "low": 0.01, "high": 0.05, "num": 5},
        })
        rng1 = np.random.default_rng(4242)
        samples1 = space.sample_random_combinations(n_iter=5, rng=rng1)

        rng2 = np.random.default_rng(4242)
        samples2 = space.sample_random_combinations(n_iter=5, rng=rng2)

        assert len(samples1) == 5
        assert samples1 == samples2

    def test_04_random_seed_reproducibility(self) -> None:
        """4. Verify different seeds produce different sequences, identical seeds match."""
        space = SearchSpace({"val": list(range(100))})
        s_a1 = space.sample_random_combinations(10, rng=np.random.default_rng(123))
        s_a2 = space.sample_random_combinations(10, rng=np.random.default_rng(123))
        s_b = space.sample_random_combinations(10, rng=np.random.default_rng(999))
        assert s_a1 == s_a2
        assert s_a1 != s_b

    def test_05_invalid_parameter_validation(self) -> None:
        """5. Verify empty candidate lists or malformed distribution types are rejected."""
        with pytest.raises(AthenaOptimizationError, match="cannot be empty"):
            SearchSpace({"bad_param": []})

        with pytest.raises(AthenaOptimizationError, match="Unsupported distribution spec type"):
            SearchSpace({"bad_spec": {"type": "nonexistent_distribution"}})

    def test_06_empty_search_space_rejection(self) -> None:
        """6. Verify empty search space dictionary is rejected."""
        with pytest.raises(AthenaOptimizationError, match="cannot be empty"):
            SearchSpace({})

        with pytest.raises(SweepGuardrailError, match="cannot be empty"):
            SweepConfig(
                sweep_id="SWP_EMPTY",
                base_config=create_base_experiment_config_dict(),
                search_space={},
            )

    def test_07_500_trial_standard_ceiling(self) -> None:
        """7. Verify trial counts <= 500 are allowed normally, but > 500 require authorization."""
        # 400 combinations -> allowed
        cfg_ok = SweepConfig(
            sweep_id="SWP_400",
            base_config=create_base_experiment_config_dict(),
            search_space={"p": list(range(400))},
            search_type="grid",
        )
        assert cfg_ok.n_trials == 10

        # 600 combinations without allow_extended_trials -> rejected
        with pytest.raises(SweepGuardrailError, match="exceeds standard limit of 500"):
            SweepConfig(
                sweep_id="SWP_600",
                base_config=create_base_experiment_config_dict(),
                search_space={"p": list(range(600))},
                search_type="grid",
                allow_extended_trials=False,
            )

    def test_08_2000_trial_absolute_ceiling(self) -> None:
        """8. Verify trial counts > 2000 are ALWAYS rejected even with authorization."""
        with pytest.raises(SweepGuardrailError, match="exceeds absolute maximum ceiling of 2000"):
            SweepConfig(
                sweep_id="SWP_2500",
                base_config=create_base_experiment_config_dict(),
                search_space={"p": list(range(2500))},
                search_type="grid",
                allow_extended_trials=True,
            )

    def test_09_extended_trial_authorization(self) -> None:
        """9. Verify 501-2000 trials are permitted when explicitly authorized."""
        cfg_extended = SweepConfig(
            sweep_id="SWP_1000",
            base_config=create_base_experiment_config_dict(),
            search_space={"p": list(range(1000))},
            search_type="grid",
            allow_extended_trials=True,
            operator_identity="admin_operator",
        )
        assert cfg_extended.allow_extended_trials is True

    def test_10_autonomous_extended_trial_rejection(self) -> None:
        """10. Verify autonomous execution mode strictly forbids extended trial overrides."""
        with pytest.raises(SweepGuardrailError, match="Autonomous sweeps cannot exceed 500 trials"):
            SweepConfig(
                sweep_id="SWP_AUTONOMOUS_FAIL",
                base_config=create_base_experiment_config_dict(),
                search_space={"p": list(range(600))},
                search_type="grid",
                allow_extended_trials=True,
                is_autonomous=True,
            )


class TestExecutionResilienceAndCircuitBreakers:
    """Tests 11-18: Execution semantics, failure isolation, circuit breakers, and resume."""

    def test_11_candidate_parameter_application(self) -> None:
        """11. Verify parameters are applied to base config accurately without mutating original."""
        base_dict = create_base_experiment_config_dict()
        base_cfg = ExperimentConfig.model_validate(base_dict)

        params = {"entry_threshold": 2.5, "new_param": 42}
        cand_cfg = apply_parameters_to_config(base_cfg, params, "trial_0001")

        assert cand_cfg.experiment_id == "trial_0001"
        assert cand_cfg.strategy.parameters["entry_threshold"] == 2.5
        assert cand_cfg.strategy.parameters["new_param"] == 42
        # Original remains untouched
        assert base_cfg.experiment_id == "exp_base_sweep"
        assert base_cfg.strategy.parameters["entry_threshold"] == 1.5

    def test_12_candidate_failure_isolation(self, tmp_path: Path) -> None:
        """12. Verify a failing trial records FAILED status without crashing remaining sweep."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_FAIL_ISOLATION",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 999.0, 1.5]},  # 999 will fail in mock
            search_type="grid",
        )
        data_table = create_sample_ohlcv_table(60)
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        with patch("athena.orchestration.engine.DataLoader.load_ohlcv", return_value=data_table), \
             patch("athena.orchestration.engine.DataCleaner.clean_ohlcv", return_value=data_table):

            # Patch runner to simulate failure on 999.0 parameter
            call_count = 0

            def mock_execute(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
                nonlocal call_count
                call_count += 1
                cfg_inst = ExperimentConfig.from_yaml(config_path)
                if cfg_inst.strategy.parameters.get("entry_threshold") == 999.0:
                    raise RuntimeError("Simulated indicator convergence error on trial #2")

                mock_sim = MagicMock()
                mock_sim.sharpe_ratio = 1.8
                mock_sim.total_return = 0.15
                mock_sim.max_drawdown = -0.05
                # Equity table with 40 points
                mock_sim.equity_table = {"equity": pa.array([100000.0 * (1.0 + 0.001 * i) for i in range(40)])}

                mock_val = MagicMock()
                return {
                    "experiment_id": cfg_inst.experiment_id,
                    "simulation_result": mock_sim,
                    "validation_result": mock_val,
                    "artifact_dir": str(tmp_path / "artifacts" / cfg_inst.experiment_id),
                }

            with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_execute):
                result = orchestrator.run_sweep(cfg)

        assert result.status == SweepStatus.COMPLETED
        assert result.n_planned == 3
        assert result.n_attempted == 3
        assert result.n_successful == 2
        assert result.n_failed == 1
        assert result.trials[1].status == TrialStatus.FAILED
        assert result.trials[1].error_type == "RuntimeError"

    def test_13_consecutive_failures_circuit_breaker(self, tmp_path: Path) -> None:
        """13. Verify 5 consecutive failures trip circuit breaker and transition to ABORTED."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_CONSECUTIVE_FAIL",
            base_config=base_dict,
            search_space={"p": list(range(10))},
            search_type="grid",
            consecutive_failure_limit=3,  # Lower for test
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=RuntimeError("Continuous failure")):
            result = orchestrator.run_sweep(cfg)

        assert result.status == SweepStatus.ABORTED
        assert "consecutive failure limit reached" in (result.abort_reason or "")
        assert result.n_attempted == 3
        assert result.n_failed == 3

    def test_14_failure_rate_threshold_circuit_breaker(self, tmp_path: Path) -> None:
        """14. Verify failure rate > threshold after minimum trials trips circuit breaker."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_RATE_FAIL",
            base_config=base_dict,
            search_space={"p": list(range(10))},
            search_type="grid",
            min_trials_for_failure_rate=4,
            max_failure_rate=0.25,
            consecutive_failure_limit=10,
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        call_idx = 0

        def alternating_fail(*args: Any, **kwargs: Any) -> dict[str, Any]:
            nonlocal call_idx
            call_idx += 1
            if call_idx in (1, 2):  # 2 of first 4 fail -> 50% > 25%
                raise ValueError("Trial error")
            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 1.0
            mock_sim.total_return = 0.05
            mock_sim.max_drawdown = -0.02
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i for i in range(35)])}
            return {
                "experiment_id": f"trial_{call_idx}",
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=alternating_fail):
            result = orchestrator.run_sweep(cfg)

        assert result.status == SweepStatus.ABORTED
        assert "failure rate" in (result.abort_reason or "")
        assert result.n_attempted == 4

    def test_15_checkpoint_atomicity(self, tmp_path: Path) -> None:
        """15. Verify checkpoint manager uses atomic rename and produces valid JSON."""
        sweep_dir = tmp_path / "sweep_ckpt_test"
        mgr = SweepCheckpointManager(sweep_dir)
        ckpt_file = mgr.save_checkpoint(
            sweep_id="SWP_TEST_CKPT",
            status=SweepStatus.RUNNING,
            configuration_digest="abcd1234",
            search_type="grid",
            search_seed=42,
            n_planned=10,
            last_completed_index=2,
            completed_trials=["t_0", "t_1", "t_2"],
            failed_trials=[],
            skipped_trials=[],
        )
        assert ckpt_file.is_file()
        assert not (sweep_dir / "checkpoint.json.tmp").exists()
        with ckpt_file.open("r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["sweep_id"] == "SWP_TEST_CKPT"
        assert data["n_successful"] == 3

    def test_16_resume_skips_completed_trials(self, tmp_path: Path) -> None:
        """16. Verify resume protocol skips completed trials and executes remaining candidates."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_RESUME",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 1.5, 2.0, 2.5]},
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        executed_ids: list[str] = []

        def mock_runner_exec(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            cfg_inst = ExperimentConfig.from_yaml(config_path)
            executed_ids.append(cfg_inst.experiment_id)
            if len(executed_ids) == 2:
                raise KeyboardInterrupt("Simulated process interruption after 2 trials")

            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 1.5
            mock_sim.total_return = 0.10
            mock_sim.max_drawdown = -0.05
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i for i in range(35)])}
            return {
                "experiment_id": cfg_inst.experiment_id,
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        # Run 1: interrupted
        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_runner_exec), \
             pytest.raises(KeyboardInterrupt):
            orchestrator.run_sweep(cfg, resume=False)

        assert len(executed_ids) == 2  # First succeeded, second was interrupted
        first_completed_id = cfg.sweep_id + "_trial_0000"
        assert first_completed_id in executed_ids

        # Run 2: resume with normal runner
        executed_resumed: list[str] = []

        def mock_resumed_exec(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            cfg_inst = ExperimentConfig.from_yaml(config_path)
            executed_resumed.append(cfg_inst.experiment_id)
            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 1.5
            mock_sim.total_return = 0.10
            mock_sim.max_drawdown = -0.05
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i for i in range(35)])}
            return {
                "experiment_id": cfg_inst.experiment_id,
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_resumed_exec):
            result = orchestrator.run_sweep(cfg, resume=True)

        assert result.status == SweepStatus.COMPLETED
        # The first trial was already done and skipped!
        assert first_completed_id not in executed_resumed
        assert len(executed_resumed) == 3  # Remaining 3 trials ran

    def test_17_resume_fails_on_digest_mismatch(self, tmp_path: Path) -> None:
        """17. Verify resume fails closed if search space or config changed."""
        base_dict = create_base_experiment_config_dict()
        cfg1 = SweepConfig(
            sweep_id="SWP_DIGEST_FAIL",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 2.0]},
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(output_base_dir=tmp_path / "sweeps")
        # Save a checkpoint with cfg1
        mgr = SweepCheckpointManager(tmp_path / "sweeps" / "SWP_DIGEST_FAIL")
        mgr.save_checkpoint(
            sweep_id="SWP_DIGEST_FAIL",
            status=SweepStatus.RUNNING,
            configuration_digest="original_digest_hash_123",
            search_type="grid",
            search_seed=42,
            n_planned=2,
            last_completed_index=0,
            completed_trials=["t_0"],
            failed_trials=[],
            skipped_trials=[],
        )

        with pytest.raises(SweepResumeError, match="Configuration digest mismatch on resume"):
            orchestrator.run_sweep(cfg1, resume=True)

    def test_18_idempotency_and_no_overwrite(self, tmp_path: Path) -> None:
        """18. Verify repeating a completed sweep under resume does not rerun completed trials."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_IDEMPOTENT",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 2.0]},
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        run_calls = 0

        def mock_runner_exec(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            nonlocal run_calls
            run_calls += 1
            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 1.2
            mock_sim.total_return = 0.05
            mock_sim.max_drawdown = -0.01
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i for i in range(35)])}
            return {
                "experiment_id": f"trial_{run_calls}",
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_runner_exec):
            res1 = orchestrator.run_sweep(cfg)
            assert res1.status == SweepStatus.COMPLETED
            assert run_calls == 2

            # Repeat with resume=True
            res2 = orchestrator.run_sweep(cfg, resume=True)
            assert res2.status == SweepStatus.COMPLETED
            assert run_calls == 2  # 0 additional executions!


class TestDSRScientificContract:
    """Tests 19-23: Deflated Sharpe Ratio mathematical contract, variance, and accounting."""

    def test_19_dsr_uses_n_attempted_including_failed(self, tmp_path: Path) -> None:
        """19. Verify calculate_dsr receives trials_count = N_attempted, not N_successful."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_DSR_ATTEMPTED",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 1.5, 2.0, 2.5, 3.0]},
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        call_count = 0

        def mock_runner_with_failures(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            nonlocal call_count
            call_count += 1
            if call_count in (2, 4):
                raise RuntimeError("Failed trial")

            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 1.0 + 0.5 * call_count
            mock_sim.total_return = 0.1
            mock_sim.max_drawdown = -0.05
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i * call_count for i in range(35)])}
            return {
                "experiment_id": f"t_{call_count}",
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_runner_with_failures), \
             patch("athena.orchestration.engine.calculate_dsr", wraps=lambda **kw: 0.96) as mock_dsr:

            result = orchestrator.run_sweep(cfg)

        assert result.n_attempted == 5
        assert result.n_successful == 3
        assert result.n_failed == 2
        assert result.trials_count == 5

        # Check call args of calculate_dsr
        assert mock_dsr.called
        kwargs = mock_dsr.call_args[1]
        assert kwargs["trials_count"] == 5  # N_attempted!

    def test_20_dsr_sharpe_variance_calculated_strictly_from_valid_trials(self, tmp_path: Path) -> None:
        """20. Verify Sharpe variance excludes failed trials and is strictly empirical sample variance."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_SHARPE_VAR",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 2.0, 3.0]},
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        call_idx = 0
        sharpes = [1.0, 2.0, 3.0]

        def mock_runner_sharpes(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            nonlocal call_idx
            val = sharpes[call_idx]
            call_idx += 1
            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = val
            mock_sim.total_return = 0.1
            mock_sim.max_drawdown = -0.05
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i * val for i in range(35)])}
            return {
                "experiment_id": f"t_{call_idx}",
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_runner_sharpes):
            result = orchestrator.run_sweep(cfg)

        # Expected sample variance of [1.0, 2.0, 3.0] with ddof=1 is exactly 1.0
        assert result.sharpe_variance is not None
        assert pytest.approx(result.sharpe_variance, abs=1e-6) == 1.0
        assert result.best_nominal_sharpe == 3.0
        assert result.dsr_reliable is True

    def test_21_dsr_insufficient_variance_samples_fallback(self, tmp_path: Path) -> None:
        """21. Verify N_attempted > 1 and N_valid < 2 uses var_sharpe=1.0 fallback and dsr_reliable=False."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_INSUFFICIENT_VAR",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 2.0]},  # 2 trials, 1 succeeds, 1 fails
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        call_idx = 0

        def mock_one_success_one_fail(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            nonlocal call_idx
            call_idx += 1
            if call_idx == 2:
                raise ValueError("Trial 2 crashed")
            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 2.0
            mock_sim.total_return = 0.1
            mock_sim.max_drawdown = -0.05
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i for i in range(35)])}
            return {
                "experiment_id": "t_1",
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_one_success_one_fail), \
             patch("athena.orchestration.engine.calculate_dsr", wraps=lambda **kw: 0.90) as mock_dsr:

            result = orchestrator.run_sweep(cfg)

        assert result.n_attempted == 2
        assert result.n_valid_sharpe == 1
        assert result.dsr_reliable is False
        assert result.diagnostic == "INSUFFICIENT_VARIANCE_SAMPLES"
        assert result.sharpe_variance is None

        # Confirm fallback var_sharpe=1.0 was passed
        kwargs = mock_dsr.call_args[1]
        assert kwargs["var_sharpe"] == 1.0

    def test_22_dsr_all_failed_case(self, tmp_path: Path) -> None:
        """22. Verify all-failed trials produce best_dsr=None without fabricating metrics."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_ALL_FAILED",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 2.0]},
            search_type="grid",
            consecutive_failure_limit=5,
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=RuntimeError("All fail")):
            result = orchestrator.run_sweep(cfg)

        assert result.status == SweepStatus.FAILED
        assert result.n_valid_sharpe == 0
        assert result.best_dsr is None
        assert result.best_nominal_sharpe is None
        assert result.diagnostic == "NO_VALID_SHARPE_OBSERVATIONS"

    def test_23_dsr_zero_variance_case(self, tmp_path: Path) -> None:
        """23. Verify zero variance passes var_sharpe=0.0 and collapses cleanly to PSR."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_ZERO_VAR",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 1.0, 1.0]},
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        def mock_identical_sharpes(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 1.5
            mock_sim.total_return = 0.1
            mock_sim.max_drawdown = -0.05
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i for i in range(35)])}
            return {
                "experiment_id": "trial_same",
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_identical_sharpes), \
             patch("athena.orchestration.engine.calculate_dsr", wraps=lambda **kw: 0.85) as mock_dsr:

            result = orchestrator.run_sweep(cfg)

        assert result.sharpe_variance == 0.0
        kwargs = mock_dsr.call_args[1]
        assert kwargs["var_sharpe"] == 0.0


class TestProvenancePersistenceAndCLI:
    """Tests 24-30: Manifest persistence, dataset immutability, CLI commands, and end-to-end lifecycle."""

    def test_24_publication_and_persistence(self, tmp_path: Path) -> None:
        """24. Verify sweep_manifest.json, checkpoint.json, trials.jsonl, and sweep_config.yaml exist."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_PERSISTENCE",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 2.0]},
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        def mock_runner(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 1.5
            mock_sim.total_return = 0.1
            mock_sim.max_drawdown = -0.05
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i for i in range(35)])}
            return {
                "experiment_id": "trial_p",
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_runner):
            result = orchestrator.run_sweep(cfg)
            assert result.status == SweepStatus.COMPLETED

        sweep_dir = tmp_path / "sweeps" / "SWP_PERSISTENCE"
        assert (sweep_dir / "sweep_config.yaml").is_file()
        assert (sweep_dir / "sweep_manifest.json").is_file()
        assert (sweep_dir / "checkpoint.json").is_file()
        assert (sweep_dir / "trials.jsonl").is_file()

        with open(sweep_dir / "sweep_manifest.json", encoding="utf-8") as f:
            manifest = json.load(f)
        assert manifest["sweep_id"] == "SWP_PERSISTENCE"
        assert manifest["platform_version"] == "1.0.0"

    def test_25_provenance_recording(self, tmp_path: Path) -> None:
        """25. Verify configuration digest is deterministic and recorded in manifest."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_PROV",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 2.0]},
            search_type="grid",
            random_seed=42,
        )
        digest = compute_sweep_digest(cfg, base_dict)
        assert len(digest) == 64
        # Same config gives exact same digest
        assert compute_sweep_digest(cfg, base_dict) == digest

    def test_26_dataset_reuse_and_immutability(self, tmp_path: Path) -> None:
        """26. Verify pre-loaded table is passed via data_table_override and unchanged."""
        data_table = create_sample_ohlcv_table(50)
        orig_checksum = hashlib.sha256(data_table["close"].to_numpy().tobytes()).hexdigest()

        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_DATASET_REUSE",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 2.0]},
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        overrides_passed: list[Any] = []

        def mock_runner(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            overrides_passed.append(data_table_override)
            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 1.0
            mock_sim.total_return = 0.05
            mock_sim.max_drawdown = -0.01
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i for i in range(35)])}
            return {
                "experiment_id": "t",
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path),
            }

        with patch("athena.orchestration.engine.DataLoader.load_ohlcv", return_value=data_table), \
             patch("athena.orchestration.engine.DataCleaner.clean_ohlcv", return_value=data_table), \
             patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_runner):

            orchestrator.run_sweep(cfg)

        assert len(overrides_passed) == 2
        for override in overrides_passed:
            assert override is data_table
            after_checksum = hashlib.sha256(override["close"].to_numpy().tobytes()).hexdigest()
            assert after_checksum == orig_checksum

    def test_27_catalog_registry_auto_registration(self, tmp_path: Path) -> None:
        """27. Verify completed trials are registered into ExperimentRegistry catalog."""
        base_dict = create_base_experiment_config_dict()
        cfg = SweepConfig(
            sweep_id="SWP_CATALOG",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0]},
            search_type="grid",
        )
        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        def mock_runner(config_path: Any, output_dir: Any, data_table_override: Any) -> dict[str, Any]:
            mock_sim = MagicMock()
            mock_sim.sharpe_ratio = 1.5
            mock_sim.total_return = 0.1
            mock_sim.max_drawdown = -0.05
            mock_sim.equity_table = {"equity": pa.array([1000.0 + i for i in range(35)])}
            return {
                "experiment_id": "SWP_CATALOG_trial_0000",
                "simulation_result": mock_sim,
                "validation_result": MagicMock(),
                "artifact_dir": str(tmp_path / "artifacts" / "SWP_CATALOG_trial_0000"),
            }

        with patch("athena.runner.PipelineRunner.execute_experiment", side_effect=mock_runner):
            orchestrator.run_sweep(cfg)

        registry_file = tmp_path / "artifacts" / "catalog" / "registry.json"
        assert registry_file.is_file()
        with open(registry_file, encoding="utf-8") as f:
            reg_data = json.load(f)
        rec_ids = [r["experiment_id"] for r in reg_data]
        assert "SWP_CATALOG_trial_0000" in rec_ids

    def test_28_human_approval_boundary(self) -> None:
        """28. Verify autonomous mode rejects extended trial overrides, maintaining approval gate boundary."""
        base_dict = create_base_experiment_config_dict()
        with pytest.raises(SweepGuardrailError, match="Autonomous sweeps cannot exceed 500 trials"):
            SweepConfig(
                sweep_id="SWP_AUTONOMOUS_LIMIT",
                base_config=base_dict,
                search_space={"p": list(range(550))},
                search_type="grid",
                allow_extended_trials=True,
                is_autonomous=True,
            )

    def test_29_cli_sweep_command(self, tmp_path: Path) -> None:
        """29. Verify 'athena sweep --config <path>' command executes via Typer CliRunner."""
        base_dict = create_base_experiment_config_dict()
        sweep_cfg_path = tmp_path / "sweep.yaml"
        sweep_data = {
            "sweep_id": "SWP_CLI_TEST",
            "base_config": base_dict,
            "search_type": "grid",
            "search_space": {"entry_threshold": [1.0, 2.0]},
        }
        with open(sweep_cfg_path, "w", encoding="utf-8") as f:
            json.dump(sweep_data, f)

        runner = CliRunner()
        with patch("athena.orchestration.engine.MultiExperimentOrchestrator.run_sweep") as mock_run:
            mock_res = MagicMock()
            mock_res.status.value = "COMPLETED"
            mock_res.n_planned = 2
            mock_res.n_attempted = 2
            mock_res.n_successful = 2
            mock_res.n_failed = 0
            mock_res.best_trial_id = "SWP_CLI_TEST_trial_0000"
            mock_res.best_nominal_sharpe = 1.85
            mock_res.best_dsr = 0.96
            mock_res.dsr_reliable = True
            mock_res.is_statistically_significant = True
            mock_res.manifest_path = str(tmp_path / "manifest.json")
            mock_res.checkpoint_path = str(tmp_path / "checkpoint.json")
            mock_run.return_value = mock_res

            result = runner.invoke(app, ["sweep", "--config", str(sweep_cfg_path), "--output", str(tmp_path / "sweeps")])

        assert result.exit_code == 0
        assert "Sweep Finished with Status: COMPLETED" in result.stdout
        assert "Best Candidate: SWP_CLI_TEST_trial_0000" in result.stdout

    def test_30_full_sweep_lifecycle_end_to_end(self, tmp_path: Path) -> None:
        """30. Complete end-to-end smoke test executing real PipelineRunner pipeline."""
        data_table = create_sample_ohlcv_table(60)
        parquet_file = tmp_path / "test_ohlcv.parquet"
        import pyarrow.parquet as pq
        pq.write_table(data_table, parquet_file)

        base_dict = create_base_experiment_config_dict()
        base_dict["dataset"]["file_path"] = str(parquet_file)
        base_dict["dataset"]["source_uri"] = str(parquet_file)

        cfg = SweepConfig(
            sweep_id="SWP_FULL_E2E",
            base_config=base_dict,
            search_space={"entry_threshold": [1.0, 2.0]},
            search_type="grid",
        )

        orchestrator = MultiExperimentOrchestrator(
            output_base_dir=tmp_path / "sweeps",
            trial_artifacts_dir=tmp_path / "artifacts",
        )

        result = orchestrator.run_sweep(cfg)

        assert isinstance(result, SweepResult)
        assert result.status == SweepStatus.COMPLETED
        assert result.n_planned == 2
        assert result.n_attempted == 2
        assert result.n_successful == 2
        assert result.n_failed == 0
        assert result.best_trial_id is not None
        assert result.best_nominal_sharpe is not None
        assert Path(result.manifest_path).is_file()
        assert Path(result.checkpoint_path).is_file()
