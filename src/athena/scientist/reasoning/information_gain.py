"""Information Gain Estimator for AI Research Scientist (ENG-19).

Quantifies Shannon entropy reduction Delta H = H(Theta) - H(Theta | E)
over strategy parameter search spaces to prioritize high-utility experiments.
"""

import math
from typing import Any

from athena.scientist.models import InformationGainEstimate


class InformationGainEstimator:
    """Estimates Shannon entropy reduction and Expected Value of Information (EVOI) for candidate experiments."""

    def estimate_information_gain(
        self,
        candidate_id: str,
        strategy_name: str,
        target_parameter: str,
        parameter_options: list[Any],
        historical_evaluations_count: int = 0,
    ) -> InformationGainEstimate:
        """Calculate Information Gain bits Delta H for an unverified parameter search space."""
        k = len(parameter_options)
        if k <= 1:
            return InformationGainEstimate(
                candidate_experiment_id=candidate_id,
                strategy_name=strategy_name,
                target_parameter=target_parameter,
                prior_entropy=0.0,
                posterior_entropy_expected=0.0,
                information_gain_bits=0.0,
                evoi_score=0.0,
            )

        # Uniform prior entropy H(Theta) = log2(K)
        prior_entropy = math.log2(k)

        # Reduction factor based on existing evaluations in catalog
        # More previous evaluations = less remaining uncertainty
        uncertainty_reduction_factor = 1.0 / (1.0 + 0.5 * historical_evaluations_count)
        expected_posterior_entropy = prior_entropy * (1.0 - 0.6 * uncertainty_reduction_factor)
        ig_bits = max(0.0, prior_entropy - expected_posterior_entropy)

        # EVOI score combines IG bits with novelty bonus
        evoi_score = ig_bits * uncertainty_reduction_factor

        return InformationGainEstimate(
            candidate_experiment_id=candidate_id,
            strategy_name=strategy_name,
            target_parameter=target_parameter,
            prior_entropy=round(prior_entropy, 4),
            posterior_entropy_expected=round(expected_posterior_entropy, 4),
            information_gain_bits=round(ig_bits, 4),
            evoi_score=round(evoi_score, 4),
        )
