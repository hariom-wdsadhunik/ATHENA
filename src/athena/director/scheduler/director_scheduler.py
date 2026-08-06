"""Director Scheduler for Autonomous Research Director (ENG-20).

Manages multi-campaign scheduling, enforcing auto-pause and auto-resume policies.
"""

from typing import Any

from athena.catalog.catalog import ExperimentCatalog


class DirectorScheduler:
    """Schedules campaigns and enforces auto-pause / auto-resume policies."""

    def __init__(self, catalog: ExperimentCatalog) -> None:
        self.catalog = catalog
        self.active_campaigns: dict[str, dict[str, Any]] = {}
        self.paused_campaigns: dict[str, dict[str, Any]] = {}

    def register_campaign(self, campaign_id: str, campaign_spec: dict[str, Any]) -> None:
        """Register a campaign under active supervision."""
        self.active_campaigns[campaign_id] = {
            "campaign_id": campaign_id,
            "spec": campaign_spec,
            "status": "RUNNING",
            "trial_count": 0,
        }

    def evaluate_campaign_health(self, campaign_id: str) -> str:
        """Evaluate running campaign performance. Auto-pause if low-value."""
        camp = self.active_campaigns.get(campaign_id)
        if not camp:
            return "UNKNOWN"

        # Fetch trials associated with this campaign
        records = [
            r
            for r in self.catalog.registry.list_records()
            if r.experiment_id.startswith(campaign_id)
        ]

        if len(records) >= 3:
            recent_dsrs = [r.metrics.get("deflated_sharpe_ratio", 0.0) for r in records[-3:]]
            avg_dsr = sum(recent_dsrs) / len(recent_dsrs)
            # Auto-pause rule: trailing DSR < 0.20 over 3 consecutive trials
            if avg_dsr < 0.20:
                self.pause_campaign(campaign_id, reason="Trailing DSR < 0.20 (low-value research)")
                return "PAUSED"

        return "RUNNING"

    def pause_campaign(self, campaign_id: str, reason: str = "Low utility") -> bool:
        """Pause a running campaign."""
        if campaign_id in self.active_campaigns:
            camp = self.active_campaigns.pop(campaign_id)
            camp["status"] = "PAUSED"
            camp["pause_reason"] = reason
            self.paused_campaigns[campaign_id] = camp
            return True
        return False

    def resume_campaign(self, campaign_id: str) -> bool:
        """Resume a paused campaign."""
        if campaign_id in self.paused_campaigns:
            camp = self.paused_campaigns.pop(campaign_id)
            camp["status"] = "RUNNING"
            self.active_campaigns[campaign_id] = camp
            return True
        return False
