"""Competing Hypothesis Manager for Autonomous Research Director (ENG-20).

Tracks competing quantitative hypothesis trees across strategies and market regimes.
"""

from typing import Any

from athena.catalog.catalog import ExperimentCatalog


class CompetingHypothesisManager:
    """Manages competing hypothesis registers and prunes dominated trees."""

    def __init__(self, catalog: ExperimentCatalog) -> None:
        self.catalog = catalog
        self._hypotheses: dict[str, dict[str, Any]] = {}

    def register_hypothesis(
        self,
        hypothesis_id: str,
        strategy_name: str,
        regime: str,
        prior_probability: float = 0.50,
    ) -> dict[str, Any]:
        """Register a quantitative hypothesis under competition."""
        hypo = {
            "hypothesis_id": hypothesis_id,
            "strategy_name": strategy_name,
            "regime": regime,
            "prior_probability": prior_probability,
            "current_posterior": prior_probability,
            "status": "ACTIVE",
        }
        self._hypotheses[hypothesis_id] = hypo
        return hypo

    def update_hypothesis_conviction(
        self, hypothesis_id: str, posterior: float
    ) -> dict[str, Any] | None:
        """Update posterior conviction for a hypothesis."""
        hypo = self._hypotheses.get(hypothesis_id)
        if not hypo:
            return None
        hypo["current_posterior"] = round(posterior, 4)
        if posterior <= 0.10:
            hypo["status"] = "DOMINATED_PRUNED"
        elif posterior >= 0.90:
            hypo["status"] = "DOMINANT_VERIFIED"
        return hypo

    def get_competing_summary(self) -> list[dict[str, Any]]:
        """Return list of competing hypothesis records."""
        return list(self._hypotheses.values())
