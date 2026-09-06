"""Rehydration Supervisor for Autonomous Research Director (Sprint 2 Task 3 Phase 2G & 2H).

Provides atomic persistence and crash-recovery rehydration for Director state,
active roadmaps, and pending human approval tokens.
"""

import json
import os
from pathlib import Path
from typing import Any


class RehydrationSupervisor:
    """State persistence and recovery supervisor for Director state and approval tokens."""

    def __init__(self, storage_dir: Path | str = ".") -> None:
        self.storage_dir = Path(storage_dir).resolve()
        self.state_file = self.storage_dir / "storage" / "director" / "director_state.json"

    def save_state(
        self,
        fsm_state: str,
        pending_approvals: list[dict[str, Any]],
        roadmap_dict: dict[str, Any] | None = None,
    ) -> None:
        """Persist Director FSM state and approval tokens to disk atomically."""
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_file = self.state_file.with_suffix(".json.tmp")

        payload = {
            "fsm_state": fsm_state,
            "pending_approvals": pending_approvals,
            "roadmap": roadmap_dict,
        }

        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

        os.replace(tmp_file, self.state_file)

    def load_state(self) -> dict[str, Any] | None:
        """Load persisted Director state from disk if present."""
        if not self.state_file.is_file():
            return None
        try:
            with open(self.state_file, encoding="utf-8") as f:
                data: dict[str, Any] = json.load(f)
                return data
        except Exception:
            return None
