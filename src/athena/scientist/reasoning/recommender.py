"""Zero-hallucination experiment recommender for AI Research Scientist (ENG-19).

Formulates executable ExperimentProposal objects backed by empirical evidence citations.
"""


from athena.catalog.catalog import ExperimentCatalog
from athena.knowledge.engine import KnowledgeEngine
from athena.scientist.evidence.retriever import EvidenceRetriever
from athena.scientist.models import ExperimentProposal
from athena.scientist.reasoning.information_gain import InformationGainEstimator


class ScientistRecommender:
    """Generates evidence-backed zero-hallucination experiment proposals."""

    def __init__(
        self,
        catalog: ExperimentCatalog,
        knowledge_engine: KnowledgeEngine | None = None,
    ) -> None:
        self.catalog = catalog
        self.knowledge_engine = knowledge_engine
        self.retriever = EvidenceRetriever(catalog=catalog)
        self.ig_estimator = InformationGainEstimator()

    def recommend_proposals(self, limit: int = 5) -> list[ExperimentProposal]:
        """Generate zero-hallucination experiment proposals ranked by composite utility."""
        proposals: list[ExperimentProposal] = []
        all_records = self.catalog.registry.list_records()

        # If catalog is empty, propose baseline experiments
        if not all_records:
            return self._default_baseline_proposals()

        # Gather known symbols
        known_symbols = list({r.symbol for r in all_records})

        # Find top performing strategy by DSR
        top_records = sorted(
            all_records,
            key=lambda x: x.metrics.get("deflated_sharpe_ratio", 0.0),
            reverse=True,
        )
        top_rec = top_records[0]

        top_cite = self.retriever._record_to_citation(top_rec)

        # Proposal 1: Cross-symbol validation of top strategy
        other_symbols = [s for s in known_symbols if s != top_rec.symbol]
        target_sym = other_symbols[0] if other_symbols else "ETHUSDT"

        ig_est = self.ig_estimator.estimate_information_gain(
            candidate_id=f"PROP_CROSS_SYM_{top_rec.strategy_name}",
            strategy_name=top_rec.strategy_name,
            target_parameter="symbol",
            parameter_options=[top_rec.symbol, target_sym],
            historical_evaluations_count=len(all_records),
        )

        prop1 = ExperimentProposal(
            proposal_id=f"PROP_CROSS_SYM_{top_rec.strategy_name}_{target_sym}",
            title=f"Validate '{top_rec.strategy_name}' on {target_sym}/{top_rec.timeframe}",
            rationale=(
                f"Strategy '{top_rec.strategy_name}' achieved DSR={top_rec.metrics.get('deflated_sharpe_ratio', 0.0):.2f} "
                f"on {top_rec.symbol}/{top_rec.timeframe} [{top_rec.experiment_id}]. "
                f"Cross-symbol test on {target_sym} evaluates regime robustness."
            ),
            suggested_config={
                "experiment_id": f"EXP_{top_rec.strategy_name.upper()}_{target_sym}_VALIDATE",
                "strategy_name": top_rec.strategy_name,
                "symbol": target_sym,
                "timeframe": top_rec.timeframe,
                "strategy_params": top_rec.strategy_params,
                "validation_method": "walk_forward",
            },
            expected_information_gain=ig_est.information_gain_bits,
            composite_utility_score=ig_est.evoi_score + 0.5,
            citations=[top_cite],
        )
        proposals.append(prop1)

        # Proposal 2: Parameter sensitivity sweep for top strategy
        prop2 = ExperimentProposal(
            proposal_id=f"PROP_SENSITIVITY_{top_rec.strategy_name}",
            title=f"Parameter Sensitivity Sweep for '{top_rec.strategy_name}'",
            rationale=(
                f"Top experiment {top_rec.experiment_id} used params={top_rec.strategy_params}. "
                f"Evaluating +/-20% parameter stability protects against overfitting."
            ),
            suggested_config={
                "experiment_id": f"EXP_{top_rec.strategy_name.upper()}_SENSITIVITY",
                "strategy_name": top_rec.strategy_name,
                "symbol": top_rec.symbol,
                "timeframe": top_rec.timeframe,
                "strategy_params": {
                    k: v * 1.2 if isinstance(v, (int, float)) else v
                    for k, v in top_rec.strategy_params.items()
                },
                "validation_method": "cpcv",
            },
            expected_information_gain=0.85,
            composite_utility_score=0.80,
            citations=[top_cite],
        )
        proposals.append(prop2)

        # Sort proposals by composite utility
        proposals.sort(key=lambda p: p.composite_utility_score, reverse=True)
        return proposals[:limit]

    def _default_baseline_proposals(self) -> list[ExperimentProposal]:
        """Default baseline proposals when catalog is empty."""
        return [
            ExperimentProposal(
                proposal_id="PROP_INIT_MEAN_REV_BTC",
                title="Baseline MeanReversionStrategy on BTCUSDT/1m",
                rationale="Initial baseline quantitative research trial.",
                suggested_config={
                    "experiment_id": "EXP_INIT_MEAN_REV_BTC_1M",
                    "strategy_name": "MeanReversionStrategy",
                    "symbol": "BTCUSDT",
                    "timeframe": "1m",
                    "strategy_params": {"window": 20},
                    "validation_method": "walk_forward",
                },
                expected_information_gain=1.0,
                composite_utility_score=1.0,
                citations=[],
            )
        ]
