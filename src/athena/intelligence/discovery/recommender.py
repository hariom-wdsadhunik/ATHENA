"""Experiment Recommendation Engine for ATHENA v2 Research Intelligence."""

import uuid

from athena.catalog import DuplicateDetectionEngine, ExperimentCatalog
from athena.intelligence.discovery.hypothesis_generator import HypothesisGenerator
from athena.intelligence.models import GeneratedHypothesis, RecommendationPlan


class ExperimentRecommender:
    """Prioritizes research hypotheses by expected information gain and deduplicates against catalog."""

    def __init__(self, hypothesis_generator: HypothesisGenerator | None = None) -> None:
        self.generator = hypothesis_generator or HypothesisGenerator()
        self.duplicate_engine = DuplicateDetectionEngine()

    def recommend_experiments(
        self,
        catalog: ExperimentCatalog,
        target_symbol: str = "BTC-USDT",
        budget: int = 3,
    ) -> RecommendationPlan:
        """Generate deduplicated and prioritized experiment recommendation plan."""
        candidates = self.generator.generate_hypotheses(catalog=catalog, target_symbol=target_symbol, top_k=budget * 2)

        # Sort candidates descending by expected information gain
        sorted_candidates = sorted(candidates, key=lambda h: h.expected_information_gain, reverse=True)

        deduped: list[GeneratedHypothesis] = []
        existing_records = catalog.registry.list_records()

        for cand in sorted_candidates:
            # Check duplicate against existing catalog strategy params
            is_dup = False
            for rec in existing_records:
                sim, _ = self.duplicate_engine.compute_config_similarity(cand.proposed_parameters, rec.strategy_params)
                if sim >= 0.95:
                    is_dup = True
                    break

            if not is_dup:
                deduped.append(cand)
                if len(deduped) >= budget:
                    break

        # Fallback if all were flagged
        final_list = deduped if deduped else sorted_candidates[:budget]
        priority_order = [h.hypothesis_id for h in final_list]

        return RecommendationPlan(
            recommendation_id=f"REC_{uuid.uuid4().hex[:8].upper()}",
            hypotheses=final_list,
            priority_order=priority_order,
        )
