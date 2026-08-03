"""Contradiction Detection Engine for ATHENA Research Knowledge Engine.

Flags conflicting empirical evidence: two or more experiments that share
identical strategy/symbol/timeframe configuration but produce opposing
statistical significance outcomes (DSR >= 0.95 vs DSR < 0.50).

All detection is deterministic. No speculative inference.
"""

from athena.catalog.models import ExperimentRecord
from athena.knowledge.models import Finding


class ContradictionRecord:
    """Immutable record of a detected contradiction between two experiments."""

    def __init__(
        self,
        experiment_a_id: str,
        experiment_b_id: str,
        strategy_name: str,
        symbol: str,
        timeframe: str,
        sharpe_a: float,
        sharpe_b: float,
        dsr_a: float,
        dsr_b: float,
    ) -> None:
        self.experiment_a_id = experiment_a_id
        self.experiment_b_id = experiment_b_id
        self.strategy_name = strategy_name
        self.symbol = symbol
        self.timeframe = timeframe
        self.sharpe_a = sharpe_a
        self.sharpe_b = sharpe_b
        self.dsr_a = dsr_a
        self.dsr_b = dsr_b

    def to_dict(self) -> dict[str, object]:
        return {
            "experiment_a_id": self.experiment_a_id,
            "experiment_b_id": self.experiment_b_id,
            "strategy_name": self.strategy_name,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "sharpe_a": self.sharpe_a,
            "sharpe_b": self.sharpe_b,
            "dsr_a": self.dsr_a,
            "dsr_b": self.dsr_b,
        }


class ContradictionDetector:
    """Scans catalog experiment records to detect statistically contradictory outcomes.

    Contradiction Condition:
        Two experiments A and B sharing (strategy_name, symbol, timeframe) where:
            DSR(A) >= 0.95 and Sharpe(A) >= 1.5  (statistically significant alpha)
            DSR(B) <  0.50 and Sharpe(B) <  0.0  (statistically significant failure)
    """

    SUPPORT_DSR_THRESHOLD: float = 0.95
    SUPPORT_SHARPE_THRESHOLD: float = 1.5
    REJECT_DSR_THRESHOLD: float = 0.50
    REJECT_SHARPE_THRESHOLD: float = 0.0

    def detect(
        self, records: list[ExperimentRecord]
    ) -> list[ContradictionRecord]:
        """Detect all contradictory experiment pairs in the provided record list."""
        contradictions: list[ContradictionRecord] = []

        # Group experiments by (strategy_name, symbol, timeframe)
        groups: dict[tuple[str, str, str], list[ExperimentRecord]] = {}
        for rec in records:
            key = (rec.strategy_name, rec.symbol, rec.timeframe)
            groups.setdefault(key, []).append(rec)

        for (strategy_name, symbol, timeframe), group in groups.items():
            supporters = [
                r for r in group
                if r.metrics.get("dsr", r.metrics.get("deflated_sharpe_ratio", 0.0))
                >= self.SUPPORT_DSR_THRESHOLD
                and r.metrics.get("sharpe_ratio", 0.0) >= self.SUPPORT_SHARPE_THRESHOLD
            ]
            rejectors = [
                r for r in group
                if r.metrics.get("dsr", r.metrics.get("deflated_sharpe_ratio", 0.0))
                < self.REJECT_DSR_THRESHOLD
                and r.metrics.get("sharpe_ratio", 0.0) < self.REJECT_SHARPE_THRESHOLD
            ]

            for s in supporters:
                for r in rejectors:
                    contradictions.append(
                        ContradictionRecord(
                            experiment_a_id=s.experiment_id,
                            experiment_b_id=r.experiment_id,
                            strategy_name=strategy_name,
                            symbol=symbol,
                            timeframe=timeframe,
                            sharpe_a=s.metrics.get("sharpe_ratio", 0.0),
                            sharpe_b=r.metrics.get("sharpe_ratio", 0.0),
                            dsr_a=s.metrics.get(
                                "dsr", s.metrics.get("deflated_sharpe_ratio", 0.0)
                            ),
                            dsr_b=r.metrics.get(
                                "dsr", r.metrics.get("deflated_sharpe_ratio", 0.0)
                            ),
                        )
                    )
        return contradictions

    def enrich_findings(
        self,
        findings: list[Finding],
        contradictions: list[ContradictionRecord],
    ) -> list[Finding]:
        """Annotate findings with contradicting experiment IDs from the contradiction register."""
        # Build lookup: experiment_id -> list of contradicting experiment IDs
        contradiction_map: dict[str, list[str]] = {}
        for c in contradictions:
            contradiction_map.setdefault(c.experiment_a_id, []).append(c.experiment_b_id)
            contradiction_map.setdefault(c.experiment_b_id, []).append(c.experiment_a_id)

        enriched: list[Finding] = []
        for finding in findings:
            contra_ids: set[str] = set()
            for exp_id in finding.source_experiment_ids:
                contra_ids.update(contradiction_map.get(exp_id, []))
            # Remove any source IDs that ended up in contradictions
            contra_ids -= set(finding.source_experiment_ids)

            enriched.append(
                Finding(
                    finding_id=finding.finding_id,
                    finding_type=finding.finding_type,
                    claim=finding.claim,
                    symbol=finding.symbol,
                    timeframe=finding.timeframe,
                    confidence_score=finding.confidence_score,
                    bayes_factor_aggregate=finding.bayes_factor_aggregate,
                    source_experiment_ids=finding.source_experiment_ids,
                    contradicting_experiment_ids=sorted(contra_ids),
                    created_at=finding.created_at,
                    updated_at=finding.updated_at,
                )
            )
        return enriched
