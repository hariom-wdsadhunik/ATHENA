"""Contradiction analyzer for AI Research Scientist (ENG-19).

Provides root-cause decomposition of conflicting empirical evidence pairs
(regime mismatch, sample size imbalance, parameter overfitting, data period divergence).
"""

from typing import Literal

from athena.catalog.catalog import ExperimentCatalog
from athena.knowledge.contradiction import ContradictionRecord
from athena.scientist.evidence.retriever import EvidenceRetriever
from athena.scientist.models import ContradictionAnalysis


class ContradictionAnalyzer:
    """Decomposes conflicting experiment records into structured root-cause analyses."""

    def __init__(self, catalog: ExperimentCatalog) -> None:
        self.catalog = catalog
        self.retriever = EvidenceRetriever(catalog=catalog)

    def analyze_contradiction(
        self, contradiction: ContradictionRecord
    ) -> ContradictionAnalysis | None:
        """Perform root-cause decomposition on a ContradictionRecord."""
        rec_a = self.catalog.registry.get(contradiction.experiment_a_id)
        rec_b = self.catalog.registry.get(contradiction.experiment_b_id)

        if rec_a is None or rec_b is None:
            return None

        cite_a = self.retriever._record_to_citation(rec_a)
        cite_b = self.retriever._record_to_citation(rec_b)

        dsr_a = rec_a.metrics.get("deflated_sharpe_ratio", 0.0)
        dsr_b = rec_b.metrics.get("deflated_sharpe_ratio", 0.0)
        sharpe_a = rec_a.metrics.get("sharpe_ratio", 0.0)
        sharpe_b = rec_b.metrics.get("sharpe_ratio", 0.0)

        dsr_delta = abs(dsr_a - dsr_b)
        sharpe_delta = abs(sharpe_a - sharpe_b)

        # Primary cause classification logic
        cause: Literal["regime_mismatch", "sample_size_imbalance", "parameter_overfitting", "data_period_difference"] = "regime_mismatch"
        explanation = ""

        # Check market regime tags
        tags_a = set(rec_a.tags)
        tags_b = set(rec_b.tags)
        regimes_a = {t for t in tags_a if t.startswith("regime:")}
        regimes_b = {t for t in tags_b if t.startswith("regime:")}

        if regimes_a and regimes_b and regimes_a != regimes_b:
            cause = "regime_mismatch"
            explanation = (
                f"Strategy '{contradiction.strategy_name}' divergence caused by market regime mismatch. "
                f"Experiment {rec_a.experiment_id} ran under {sorted(regimes_a)}, whereas "
                f"Experiment {rec_b.experiment_id} ran under {sorted(regimes_b)}."
            )
        elif rec_a.strategy_params != rec_b.strategy_params:
            cause = "parameter_overfitting"
            explanation = (
                f"Strategy '{contradiction.strategy_name}' performance collapsed under hyperparameter shift. "
                f"Config {rec_a.experiment_id} params={rec_a.strategy_params} vs "
                f"Config {rec_b.experiment_id} params={rec_b.strategy_params}."
            )
        elif rec_a.timeframe != rec_b.timeframe or rec_a.symbol != rec_b.symbol:
            cause = "data_period_difference"
            explanation = (
                f"Divergence caused by dataset/granularity difference ({rec_a.symbol}/{rec_a.timeframe} vs "
                f"{rec_b.symbol}/{rec_b.timeframe})."
            )
        else:
            cause = "sample_size_imbalance"
            explanation = (
                f"Statistical significance breakdown under sample variance for '{contradiction.strategy_name}'. "
                f"DSR delta={dsr_delta:.3f}, Sharpe delta={sharpe_delta:.3f}."
            )

        return ContradictionAnalysis(
            contradiction_id=f"CONTRA_ANALYSIS_{rec_a.experiment_id}_{rec_b.experiment_id}",
            strategy_name=contradiction.strategy_name,
            experiment_a=cite_a,
            experiment_b=cite_b,
            dsr_delta=dsr_delta,
            sharpe_delta=sharpe_delta,
            primary_divergence_cause=cause,
            detailed_explanation=explanation,
            citations=[cite_a, cite_b],
        )

    def analyze_all(
        self, contradictions: list[ContradictionRecord]
    ) -> list[ContradictionAnalysis]:
        """Analyze a list of contradiction records."""
        results: list[ContradictionAnalysis] = []
        for c in contradictions:
            analysis = self.analyze_contradiction(c)
            if analysis is not None:
                results.append(analysis)
        return results
