"""Atomic checkpoint and trial ledger manager for ATHENA Multi-Experiment Orchestrator (ENG-11)."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from athena.orchestration.exceptions import SweepResumeError
from athena.orchestration.models import SweepStatus, TrialResult


class SweepCheckpointManager:
    """Manages atomic state persistence and append-only ledger streams for sweeps."""

    def __init__(self, sweep_dir: Path) -> None:
        self.sweep_dir = sweep_dir
        self.sweep_dir.mkdir(parents=True, exist_ok=True)
        self.checkpoint_path = self.sweep_dir / "checkpoint.json"
        self.trials_ledger_path = self.sweep_dir / "trials.jsonl"

    def save_checkpoint(
        self,
        sweep_id: str,
        status: SweepStatus,
        configuration_digest: str,
        search_type: str,
        search_seed: int,
        n_planned: int,
        last_completed_index: int,
        completed_trials: list[str],
        failed_trials: list[str],
        skipped_trials: list[str],
        abort_reason: str | None = None,
    ) -> Path:
        """Atomically persist checkpoint state using a temporary file and atomic replace."""
        data: dict[str, Any] = {
            "sweep_id": sweep_id,
            "status": status.value,
            "configuration_digest": configuration_digest,
            "search_type": search_type,
            "search_seed": search_seed,
            "n_planned": n_planned,
            "n_attempted": len(completed_trials) + len(failed_trials),
            "n_successful": len(completed_trials),
            "n_failed": len(failed_trials),
            "last_completed_index": last_completed_index,
            "completed_trials": completed_trials,
            "failed_trials": failed_trials,
            "skipped_trials": skipped_trials,
            "abort_reason": abort_reason,
            "updated_at_utc": datetime.now(UTC).isoformat(),
        }

        tmp_path = self.sweep_dir / "checkpoint.json.tmp"
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.flush()

        tmp_path.replace(self.checkpoint_path)
        return self.checkpoint_path

    def append_trial_ledger(self, trial: TrialResult) -> None:
        """Append executed trial result to append-only JSONL ledger."""
        record = trial.model_dump(mode="json")
        record["timestamp_utc"] = datetime.now(UTC).isoformat()
        with self.trials_ledger_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
            f.flush()

    def has_checkpoint(self) -> bool:
        """Check if an existing checkpoint file exists."""
        return self.checkpoint_path.is_file()

    def load_checkpoint_for_resume(self, expected_digest: str) -> dict[str, Any]:
        """Load and validate existing checkpoint for resume; fails closed if digest mismatches."""
        if not self.has_checkpoint():
            raise SweepResumeError(
                f"Cannot resume sweep: checkpoint file '{self.checkpoint_path}' does not exist.",
                context={"checkpoint_path": str(self.checkpoint_path)},
            )

        try:
            with self.checkpoint_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as err:
            raise SweepResumeError(
                f"Corrupt checkpoint file '{self.checkpoint_path}': {err}",
                context={"checkpoint_path": str(self.checkpoint_path)},
            ) from err

        stored_digest = data.get("configuration_digest", "")
        if stored_digest != expected_digest:
            raise SweepResumeError(
                f"Configuration digest mismatch on resume: stored='{stored_digest}', current='{expected_digest}'. "
                "Resuming against a modified search space or base configuration is strictly prohibited.",
                context={"stored_digest": stored_digest, "current_digest": expected_digest},
            )

        return cast(dict[str, Any], data)

    def read_recorded_trials(self) -> list[TrialResult]:
        """Read all recorded trial entries from append-only ledger."""
        if not self.trials_ledger_path.is_file():
            return []

        trials: list[TrialResult] = []
        with self.trials_ledger_path.open("r", encoding="utf-8") as f:
            for line in f:
                line_str = line.strip()
                if not line_str:
                    continue
                try:
                    raw = json.loads(line_str)
                    raw.pop("timestamp_utc", None)
                    trials.append(TrialResult.model_validate(raw))
                except Exception:
                    continue
        return trials
