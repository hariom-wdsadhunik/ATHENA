"""Bayesian Evidence Accumulation Engine for ATHENA Research Campaigns."""

import math

from athena.campaign.models import Hypothesis, HypothesisStatus


class BayesianEvidenceAccumulator:
    """Accumulates empirical evidence across experiment trials to update hypothesis conviction."""

    def __init__(self, min_bayes_factor_prune: float = 0.10) -> None:
        self.min_bayes_factor_prune = min_bayes_factor_prune

    def compute_trial_bayes_factor(
        self, dsr: float, p_value: float, sharpe_ratio: float, threshold_dsr: float = 0.50
    ) -> float:
        """Compute Bayes factor (BF10) for an individual trial result.

        BF10 > 1 indicates evidence supporting H1.
        BF10 < 1 indicates evidence supporting H0 (null).
        """
        # Normal CDF approximation for DSR evidence score
        z_score = (dsr - threshold_dsr) / 0.20 if dsr != 0.0 else (sharpe_ratio - 1.0) / 0.50
        cdf_prob = 0.5 * (1.0 + math.erf(z_score / math.sqrt(2.0)))

        # Guard against zero division
        safe_p = max(0.0001, min(0.9999, p_value))
        bf10 = cdf_prob / safe_p

        # Clamp Bayes factor within numerical bounds [0.01, 100.0]
        return max(0.01, min(100.0, float(bf10)))

    def update_hypothesis(
        self, hypothesis: Hypothesis, trial_metrics: dict[str, float]
    ) -> Hypothesis:
        """Update hypothesis conviction and status based on trial metrics."""
        dsr = trial_metrics.get("dsr", trial_metrics.get("deflated_sharpe_ratio", 0.0))
        p_val = trial_metrics.get("p_value", 0.05)
        sharpe = trial_metrics.get("sharpe_ratio", 0.0)

        bf10 = self.compute_trial_bayes_factor(dsr=dsr, p_value=p_val, sharpe_ratio=sharpe)

        new_accumulated_bf = hypothesis.bayes_factor_accumulated * bf10
        prior = hypothesis.current_posterior

        # Odds form Bayesian update: P(H1|D) = (P(H1) * BF10) / (P(H1) * BF10 + (1 - P(H1)))
        numerator = prior * bf10
        denominator = numerator + (1.0 - prior)
        new_posterior = max(0.001, min(0.999, numerator / denominator))

        # Determine evaluation status
        if new_posterior >= 0.90 or new_accumulated_bf >= 10.0:
            status = HypothesisStatus.SUPPORTED
        elif new_posterior <= 0.10 or new_accumulated_bf <= self.min_bayes_factor_prune:
            status = HypothesisStatus.REJECTED
        else:
            status = HypothesisStatus.INCONCLUSIVE

        return Hypothesis(
            hypothesis_id=hypothesis.hypothesis_id,
            parent_question_id=hypothesis.parent_question_id,
            description=hypothesis.description,
            prior_probability=hypothesis.prior_probability,
            current_posterior=float(new_posterior),
            bayes_factor_accumulated=float(new_accumulated_bf),
            status=status,
            experiment_config_templates=hypothesis.experiment_config_templates,
            dependent_hypothesis_ids=hypothesis.dependent_hypothesis_ids,
        )
