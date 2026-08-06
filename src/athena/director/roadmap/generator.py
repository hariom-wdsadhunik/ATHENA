"""Roadmap Generator for Autonomous Research Director (ENG-20).

Produces weekly quantitative research roadmaps in Markdown and JSON formats.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from athena.director.models import ComputeBudget, ResearchObjective, ResearchRoadmap


class RoadmapGenerator:
    """Generates weekly quantitative research roadmaps."""

    def generate_roadmap(
        self,
        budget: ComputeBudget,
        objectives: list[ResearchObjective],
        competing_summary: list[dict[str, Any]],
        active_campaign_ids: list[str],
        paused_campaign_ids: list[str],
    ) -> ResearchRoadmap:
        """Generate structured ResearchRoadmap instance."""
        now = datetime.now(tz=UTC)
        period_start = now.strftime("%Y-%m-%d")
        period_end = (now + timedelta(days=7)).strftime("%Y-%m-%d")

        roadmap_id = f"ROADMAP_{now.strftime('%Y%m%d_%H%M%S')}"

        return ResearchRoadmap(
            roadmap_id=roadmap_id,
            generated_at_utc=now.isoformat(),
            period_start=period_start,
            period_end=period_end,
            compute_budget=budget,
            prioritized_objectives=objectives,
            competing_hypotheses_summary=competing_summary,
            active_campaign_ids=active_campaign_ids,
            paused_campaign_ids=paused_campaign_ids,
            human_approval_required=True,
            approval_status="PENDING",
        )

    def export_markdown(self, roadmap: ResearchRoadmap) -> str:
        """Export ResearchRoadmap to human-readable Markdown format."""
        lines: list[str] = [
            "# ATHENA Weekly Quantitative Research Roadmap",
            f"**Roadmap ID**: `{roadmap.roadmap_id}`  |  **Period**: {roadmap.period_start} to {roadmap.period_end}\n",
            "## 1. Compute Budget Allocation",
            f"- **Max Trial Capacity**: {roadmap.compute_budget.max_trials} trials",
            f"- **Allocated Trials**: {roadmap.compute_budget.allocated_trials} trials",
            f"- **Max Execution Time**: {roadmap.compute_budget.max_execution_seconds:.0f} seconds",
            f"- **Parallel Threads**: {roadmap.compute_budget.max_parallel_threads}\n",
            "## 2. Prioritized Research Objectives (Ranked by EVR)",
        ]

        if not roadmap.prioritized_objectives:
            lines.append("No pending research objectives.\n")
        else:
            lines.append("| Objective ID | Title | Strategy | Target | EVR Score | Status |")
            lines.append("|--------------|-------|----------|--------|-----------|--------|")
            for obj in roadmap.prioritized_objectives:
                lines.append(
                    f"| `{obj.objective_id}` | {obj.title} | `{obj.target_strategy}` | "
                    f"`{obj.target_symbol}/{obj.target_timeframe}` | `{obj.evr_score:.4f}` | `{obj.status}` |"
                )
            lines.append("")

        lines.append("## 3. Active & Paused Research Campaigns")
        lines.append(f"- **Active Campaigns**: {roadmap.active_campaign_ids or 'None'}")
        lines.append(f"- **Paused Campaigns**: {roadmap.paused_campaign_ids or 'None'}\n")

        lines.append("## 4. Mandatory Human Approval Status")
        lines.append(f"**Approval Status**: `{roadmap.approval_status}` (Requires Human Sign-off)")

        return "\n".join(lines)
