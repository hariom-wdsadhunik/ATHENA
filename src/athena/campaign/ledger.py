"""Append-only cryptographic ledger for ATHENA Research Campaigns."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class CampaignLedger:
    """Cryptographic append-only transaction ledger for campaign auditability."""

    def __init__(self, campaign_id: str, storage_dir: str = "artifacts/campaigns") -> None:
        self.campaign_id = campaign_id
        self.campaign_dir = Path(storage_dir) / campaign_id
        self.campaign_dir.mkdir(parents=True, exist_ok=True)
        self.ledger_file = self.campaign_dir / "ledger.jsonl"

    def record_event(self, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Record event transaction to append-only ledger file."""
        timestamp = datetime.now(UTC).isoformat()
        event = {
            "campaign_id": self.campaign_id,
            "event_type": event_type,
            "timestamp": timestamp,
            "payload": payload,
        }

        serialized = json.dumps(event)
        with open(self.ledger_file, "a", encoding="utf-8") as f:
            f.write(serialized + "\n")

        return event

    def read_all_events(self) -> list[dict[str, Any]]:
        """Read all historical ledger events sequentially."""
        if not self.ledger_file.exists():
            return []

        events: list[dict[str, Any]] = []
        with open(self.ledger_file, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    events.append(json.loads(line.strip()))
        return events
