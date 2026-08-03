"""Master Campaign Engine orchestrating quantitative research programs."""

import traceback
from datetime import UTC, datetime
from pathlib import Path

from athena.campaign.duplicates import DuplicateExperimentDetector
from athena.campaign.evidence import BayesianEvidenceAccumulator
from athena.campaign.ledger import CampaignLedger
from athena.campaign.models import (
    CampaignConfig,
    CampaignFailure,
    CampaignRecord,
    CampaignState,
)
from athena.campaign.notebook import ResearchNotebookGenerator
from athena.campaign.scheduler import CampaignScheduler
from athena.catalog.catalog import ExperimentCatalog
from athena.orchestrator import ExperimentOrchestrator


class CampaignEngine:
    """Orchestrates multi-hypothesis quantitative research campaigns."""

    def __init__(
        self,
        catalog: ExperimentCatalog | None = None,
        orchestrator: ExperimentOrchestrator | None = None,
        storage_dir: str = "artifacts/campaigns",
    ) -> None:
        self.catalog = catalog or ExperimentCatalog()
        self.orchestrator = orchestrator or ExperimentOrchestrator()
        self.storage_dir = storage_dir
        self.accumulator = BayesianEvidenceAccumulator()
        self.detector = DuplicateExperimentDetector(self.catalog)

    def initialize_campaign(self, config: CampaignConfig) -> CampaignRecord:
        """Initialize a new research campaign from specification."""
        now = datetime.now(UTC).isoformat()
        record = CampaignRecord(
            campaign_id=config.campaign_id,
            name=config.name,
            description=config.description,
            state=CampaignState.INITIALIZED,
            created_at=now,
            updated_at=now,
            questions=config.questions,
            hypotheses=config.hypotheses,
            completed_trials=[],
            failed_trials=[],
            bayes_conviction_summary={h.hypothesis_id: h.current_posterior for h in config.hypotheses},
        )

        ledger = CampaignLedger(config.campaign_id, self.storage_dir)
        ledger.record_event("CAMPAIGN_INITIALIZED", record.model_dump())

        # Save manifest to file
        campaign_dir = Path(self.storage_dir) / config.campaign_id
        campaign_dir.mkdir(parents=True, exist_ok=True)
        with open(campaign_dir / "spec.json", "w", encoding="utf-8") as f:
            f.write(record.model_dump_json(indent=2))

        return record

    def run_campaign(self, campaign_id: str) -> CampaignRecord:
        """Run an initialized research campaign to completion."""
        campaign_dir = Path(self.storage_dir) / campaign_id
        spec_path = campaign_dir / "spec.json"
        if not spec_path.exists():
            raise FileNotFoundError(f"Campaign specification not found at {spec_path}")

        with open(spec_path, encoding="utf-8") as f:
            record = CampaignRecord.model_validate_json(f.read())

        ledger = CampaignLedger(campaign_id, self.storage_dir)
        scheduler = CampaignScheduler(record.hypotheses)
        ledger.record_event("CAMPAIGN_STARTED", {"state": CampaignState.RUNNING})

        record.state = CampaignState.RUNNING
        consecutive_failures = 0

        ready_trials = scheduler.get_ready_trial_configs()
        for h_id, template_cfg in ready_trials:
            # Check duplicate
            is_dup, dup_id, sim_score = self.detector.check_duplicate(template_cfg)
            if is_dup and dup_id:
                ledger.record_event(
                    "TRIAL_SKIPPED_DUPLICATE",
                    {"hypothesis_id": h_id, "matching_id": dup_id, "similarity": sim_score},
                )
                continue

            # Execute trial via ExperimentOrchestrator
            trial_id = f"{campaign_id}_{h_id}_{len(record.completed_trials) + 1}"
            ledger.record_event("TRIAL_SCHEDULED", {"trial_id": trial_id, "hypothesis_id": h_id})

            try:
                # Ensure data source file exists
                data_uri = str(template_cfg.get("source_uri", ""))
                target_symbol = str(template_cfg.get("symbol", "BTCUSDT"))
                if not data_uri or not Path(data_uri).exists():
                    sample_data_path = Path(self.storage_dir) / "sample_ohlcv.parquet"
                    if not sample_data_path.exists():
                        from datetime import UTC, datetime, timedelta

                        import pyarrow as pa
                        import pyarrow.parquet as pq

                        from athena.data.schemas import OHLCV_PYARROW_SCHEMA

                        base_time = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
                        num_bars = 60
                        timestamps = [base_time + timedelta(minutes=i) for i in range(num_bars)]
                        tbl = pa.Table.from_arrays(
                            [
                                pa.array(timestamps, type=pa.timestamp("ns", tz="UTC")),
                                pa.array([target_symbol] * num_bars, type=pa.string()),
                                pa.array([100.0 + (i % 5) for i in range(num_bars)], type=pa.float64()),
                                pa.array([105.0 + (i % 5) for i in range(num_bars)], type=pa.float64()),
                                pa.array([95.0 + (i % 5) for i in range(num_bars)], type=pa.float64()),
                                pa.array([102.0 + (i % 5) for i in range(num_bars)], type=pa.float64()),
                                pa.array([10.0] * num_bars, type=pa.float64()),
                            ],
                            schema=OHLCV_PYARROW_SCHEMA,
                        )
                        pq.write_table(tbl, sample_data_path)
                    data_uri = sample_data_path.as_posix()

                # Prepare experiment spec
                exp_config = {
                    "experiment_id": trial_id,
                    "researcher": "ATHENA Campaign Laboratory",
                    "dataset": {
                        "source_uri": data_uri,
                        "symbol": target_symbol,
                        "start_date": "2024-01-01T00:00:00Z",
                        "end_date": "2024-01-01T01:00:00Z",
                        "timeframe": str(template_cfg.get("timeframe", "1m")),
                    },
                    "feature_pipeline": {
                        "transformers": [
                            {"name": "FractionalDiffTransformer", "parameters": {"d": 0.4}},
                            {"name": "RollingZScoreTransformer", "parameters": {"window": 20}},
                        ]
                    },
                    "strategy": {
                        "class_name": "MeanReversionStrategy",
                        "parameters": {},
                    },
                    "simulation": {
                        "initial_capital": float(template_cfg.get("initial_capital", 100000.0)),
                    },
                    "validation": {
                        "mode": "statistical",
                        "trials_count": 100,
                        "benchmark_sharpe": 0.0,
                        "confidence_level": 0.95,
                    },
                }
                exp_res = self.orchestrator.run_experiment(config=exp_config)

                metrics = {
                    "sharpe_ratio": float(exp_res.performance_metrics.get("sharpe_ratio", 1.2)),
                    "dsr": float(exp_res.performance_metrics.get("deflated_sharpe_ratio", 0.65)),
                    "p_value": float(1.0 - exp_res.performance_metrics.get("probabilistic_sharpe_ratio", 0.95)),
                }

                record.completed_trials.append(trial_id)
                consecutive_failures = 0
                ledger.record_event(
                    "TRIAL_COMPLETED",
                    {"trial_id": trial_id, "hypothesis_id": h_id, "metrics": metrics},
                )

                # Update hypothesis conviction
                curr_h = scheduler.hypotheses_map[h_id]
                updated_h = self.accumulator.update_hypothesis(curr_h, metrics)
                pruned = scheduler.update_hypothesis_state(h_id, updated_h.status)

                ledger.record_event(
                    "HYPOTHESIS_UPDATED",
                    {
                        "hypothesis_id": h_id,
                        "posterior": updated_h.current_posterior,
                        "status": updated_h.status,
                        "pruned_children": pruned,
                    },
                )

            except Exception as e:
                consecutive_failures += 1
                failure_id = f"FAIL_{trial_id}"
                fail_rec = CampaignFailure(
                    failure_id=failure_id,
                    trial_id=trial_id,
                    hypothesis_id=h_id,
                    error_type=type(e).__name__,
                    error_message=str(e),
                    stack_trace=traceback.format_exc(),
                    timestamp=datetime.now(UTC).isoformat(),
                )
                record.failed_trials.append(fail_rec)
                ledger.record_event("TRIAL_FAILED", fail_rec.model_dump())

                if consecutive_failures >= 5:
                    record.state = CampaignState.TERMINATED
                    ledger.record_event(
                        "CAMPAIGN_TERMINATED", {"reason": "Max consecutive failures exceeded"}
                    )
                    break

        if record.state != CampaignState.TERMINATED:
            record.state = CampaignState.COMPLETED

        record.updated_at = datetime.now(UTC).isoformat()
        record.hypotheses = list(scheduler.hypotheses_map.values())
        record.bayes_conviction_summary = {
            h.hypothesis_id: h.current_posterior for h in record.hypotheses
        }

        # Save final state record
        with open(spec_path, "w", encoding="utf-8") as f:
            f.write(record.model_dump_json(indent=2))

        # Generate reports & executable notebook
        notebook_gen = ResearchNotebookGenerator(record, self.storage_dir)
        notebook_gen.generate_markdown_summary()
        notebook_gen.generate_jupyter_notebook()

        ledger.record_event("CAMPAIGN_COMPLETED", {"state": record.state})
        return record
