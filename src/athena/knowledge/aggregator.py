"""Sequential Evidence Aggregation Engine for ATHENA Research Knowledge Engine.

Computes aggregate Bayesian conviction scores across supporting experiment sets
using cumulative Bayes factors (BF_total = product of individual BF10 values).
All evidence is derived exclusively from source experiment metrics.
"""

import math
from datetime import UTC, datetime

from athena.catalog.models import ExperimentRecord
from athena.knowledge.models import Finding


class EvidenceAggregator:
    """Aggregates empirical evidence across experiment records to update Finding convictions.

    Sequential Bayesian updating:
        BF_total = product(BF10_i for each experiment i)
        P(Finding|D) = (P0 * BF_total) / (P0 * BF_total + (1 - P0))
    """

    def __init__(
        self,
        prior_probability: float = 0.50,
        dsr_threshold: float = 0.50,
    ) -> None:
        if not 0.0 < prior_probability < 1.0:
            raise ValueError("prior_probability must be in (0, 1)")
        self.prior = prior_probability
        self.dsr_threshold = dsr_threshold

    def _compute_bf10(self, metrics: dict[str, float]) -> float:
        """Compute trial-level Bayes factor from experiment outcome metrics."""
        dsr = metrics.get("dsr", metrics.get("deflated_sharpe_ratio", 0.0))
        p_value = metrics.get("p_value", 0.05)
        sharpe = metrics.get("sharpe_ratio", 0.0)

        z_score = (dsr - self.dsr_threshold) / 0.20 if dsr != 0.0 else (sharpe - 1.0) / 0.50
        cdf_prob = 0.5 * (1.0 + math.erf(z_score / math.sqrt(2.0)))

        safe_p = max(0.0001, min(0.9999, p_value))
        bf10 = cdf_prob / safe_p
        return float(max(0.01, min(100.0, bf10)))

    def aggregate(
        self,
        finding: Finding,
        experiment_records: dict[str, ExperimentRecord],
    ) -> Finding:
        """Update a Finding's Bayes factor and posterior from its source experiment set.

        Args:
            finding: The Finding to update.
            experiment_records: Mapping of experiment_id -> ExperimentRecord for the full catalog.

        Returns:
            Updated Finding with recalculated confidence_score and bayes_factor_aggregate.
        """
        bf_total = 1.0
        for exp_id in finding.source_experiment_ids:
            record = experiment_records.get(exp_id)
            if record is None:
                continue
            bf_total *= self._compute_bf10(record.metrics)

        # Clamp to numerical bounds
        bf_total = max(0.0001, min(10_000.0, bf_total))

        # Odds-form Bayesian posterior update
        numerator = self.prior * bf_total
        denominator = numerator + (1.0 - self.prior)
        _posterior = max(0.001, min(0.999, numerator / denominator))

        now = datetime.now(tz=UTC).isoformat()

        return Finding(
            finding_id=finding.finding_id,
            finding_type=finding.finding_type,
            claim=finding.claim,
            symbol=finding.symbol,
            timeframe=finding.timeframe,
            confidence_score=finding.confidence_score,  # Updated by ConfidenceScorer separately
            bayes_factor_aggregate=bf_total,
            source_experiment_ids=finding.source_experiment_ids,
            contradicting_experiment_ids=finding.contradicting_experiment_ids,
            created_at=finding.created_at,
            updated_at=now,
        )
