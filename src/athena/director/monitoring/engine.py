"""System Monitor Engine for Autonomous Research Director (ENG-20).

Audits cross-engine state across ExperimentCatalog, KnowledgeEngine, CampaignEngine,
and AI Research Scientist to detect research gaps, contradictions, and degradation.
"""

from typing import Any

from athena.catalog.catalog import ExperimentCatalog
from athena.knowledge.engine import KnowledgeEngine
from athena.scientist.reasoning.engine import ResearchReasoningEngine


class SystemMonitorEngine:
    """Audits system state across all lower-level ATHENA engines."""

    def __init__(
        self,
        catalog: ExperimentCatalog,
        knowledge_engine: KnowledgeEngine | None = None,
        scientist_engine: ResearchReasoningEngine | None = None,
    ) -> None:
        self.catalog = catalog
        self.knowledge_engine = knowledge_engine
        self.scientist_engine = scientist_engine

    def audit_system_health(self) -> dict[str, Any]:
        """Perform comprehensive cross-engine system audit."""
        records = self.catalog.registry.list_records()
        total_records = len(records)

        # 1. Knowledge engine audit
        findings_count = 0
        contradictions_count = 0
        low_confidence_findings: list[dict[str, Any]] = []

        if self.knowledge_engine and self.knowledge_engine._built:
            findings = self.knowledge_engine.get_findings()
            findings_count = len(findings)
            contradictions_count = len(self.knowledge_engine.get_contradictions())
            for f in findings:
                if f.confidence_score < 0.40:
                    low_confidence_findings.append(
                        {
                            "finding_id": f.finding_id,
                            "claim": f.claim,
                            "confidence_score": f.confidence_score,
                        }
                    )

        # 2. Strategy coverage analysis
        strategies_tested = list({r.strategy_name for r in records})
        symbols_tested = list({r.symbol for r in records})
        timeframes_tested = list({r.timeframe for r in records})

        # 3. DSR degradation detection
        low_dsr_records = [
            r.experiment_id
            for r in records
            if r.metrics.get("deflated_sharpe_ratio", 0.0) < 0.20
        ]

        return {
            "total_experiment_records": total_records,
            "total_findings": findings_count,
            "total_contradictions": contradictions_count,
            "low_confidence_findings_count": len(low_confidence_findings),
            "low_confidence_findings": low_confidence_findings,
            "unique_strategies_tested": len(strategies_tested),
            "unique_symbols_tested": len(symbols_tested),
            "unique_timeframes_tested": len(timeframes_tested),
            "degraded_records_count": len(low_dsr_records),
        }
