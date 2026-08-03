"""Deterministic Confidence Scoring Engine for ATHENA Research Knowledge Engine.

Computes a weighted composite confidence score C in [0.0, 1.0] for each
Research Finding based on four empirical signals:

    C = w1 * mean_DSR
      + w2 * min(1.0, N_experiments / 10)
      + w3 * (1 - contradiction_ratio)
      - w4 * sharpe_variance

Weights:
    w1 = 0.40  (statistical quality: mean Deflated Sharpe Ratio)
    w2 = 0.30  (sample sufficiency: normalized experiment count)
    w3 = 0.20  (evidence coherence: absence of contradictions)
    w4 = 0.10  (stability penalty: cross-experiment Sharpe variance)

All calculation is deterministic given the same experiment records.
"""

import statistics

from athena.catalog.models import ExperimentRecord
from athena.knowledge.models import Finding


class ConfidenceScorer:
    """Calculates deterministic confidence scores for Research Findings."""

    W1 = 0.40  # Mean DSR weight
    W2 = 0.30  # Sample size weight
    W3 = 0.20  # Contradiction coherence weight
    W4 = 0.10  # Sharpe variance penalty weight
    NORMALIZATION_N = 10  # Experiment count target for full sample credit

    def score(
        self,
        finding: Finding,
        experiment_records: dict[str, ExperimentRecord],
    ) -> Finding:
        """Compute and apply a confidence score to a Research Finding.

        Args:
            finding: The Finding to score.
            experiment_records: Catalog mapping of experiment_id -> ExperimentRecord.

        Returns:
            Updated Finding with confidence_score populated.
        """
        source_records = [
            experiment_records[exp_id]
            for exp_id in finding.source_experiment_ids
            if exp_id in experiment_records
        ]
        contra_records = [
            experiment_records[exp_id]
            for exp_id in finding.contradicting_experiment_ids
            if exp_id in experiment_records
        ]

        n_support = len(source_records)
        n_contra = len(contra_records)
        n_total = n_support + n_contra

        if n_support == 0:
            return Finding(
                **{**finding.model_dump(), "confidence_score": 0.0}
            )

        # Signal 1: Mean Deflated Sharpe Ratio (clamped to [0, 1])
        dsrs = [
            r.metrics.get("dsr", r.metrics.get("deflated_sharpe_ratio", 0.0))
            for r in source_records
        ]
        mean_dsr = min(1.0, max(0.0, sum(dsrs) / len(dsrs)))

        # Signal 2: Normalized sample count
        sample_credit = min(1.0, n_support / self.NORMALIZATION_N)

        # Signal 3: Coherence ratio (absence of contradictions)
        coherence = 1.0 - (n_contra / n_total) if n_total > 0 else 1.0

        # Signal 4: Cross-experiment Sharpe variance penalty
        sharpes = [r.metrics.get("sharpe_ratio", 0.0) for r in source_records]
        sharpe_var = min(1.0, statistics.variance(sharpes) / 4.0) if len(sharpes) >= 2 else 0.0

        raw_score = (
            self.W1 * mean_dsr
            + self.W2 * sample_credit
            + self.W3 * coherence
            - self.W4 * sharpe_var
        )

        final_score = max(0.0, min(1.0, raw_score))

        return Finding(
            finding_id=finding.finding_id,
            finding_type=finding.finding_type,
            claim=finding.claim,
            symbol=finding.symbol,
            timeframe=finding.timeframe,
            confidence_score=final_score,
            bayes_factor_aggregate=finding.bayes_factor_aggregate,
            source_experiment_ids=finding.source_experiment_ids,
            contradicting_experiment_ids=finding.contradicting_experiment_ids,
            created_at=finding.created_at,
            updated_at=finding.updated_at,
        )

    def score_all(
        self,
        findings: list[Finding],
        experiment_records: dict[str, ExperimentRecord],
    ) -> list[Finding]:
        """Score a list of findings deterministically."""
        return [self.score(f, experiment_records) for f in findings]
