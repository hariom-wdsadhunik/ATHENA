"""Confidence Explainer for AI Research Scientist (ENG-19).

Decomposes confidence scores C in [0, 1] into detailed 4-signal mathematical breakdowns.
"""

from athena.knowledge.confidence import ConfidenceScorer
from athena.knowledge.models import Finding


class ConfidenceExplainer:
    """Explains confidence score mathematical breakdown for research findings."""

    def __init__(self, scorer: ConfidenceScorer | None = None) -> None:
        self.scorer = scorer or ConfidenceScorer()

    def explain_finding_confidence(
        self, finding: Finding, source_dsrs: list[float], source_sharpes: list[float]
    ) -> dict[str, float]:
        """Return 4-signal contribution dictionary for finding confidence."""
        n_exps = len(finding.source_experiment_ids)
        n_contra = len(finding.contradicting_experiment_ids)

        mean_dsr = sum(source_dsrs) / len(source_dsrs) if source_dsrs else 0.0
        sample_size_factor = min(1.0, n_exps / 10.0)

        total_related = n_exps + n_contra
        contra_ratio = (n_contra / total_related) if total_related > 0 else 0.0
        coherence = 1.0 - contra_ratio

        if len(source_sharpes) >= 2:
            import statistics

            sharpe_var = min(1.0, statistics.variance(source_sharpes) / 4.0)
        else:
            sharpe_var = 0.0

        c_dsr = self.scorer.W1 * mean_dsr
        c_n = self.scorer.W2 * sample_size_factor
        c_coherence = self.scorer.W3 * coherence
        c_penalty = -self.scorer.W4 * sharpe_var

        return {
            "mean_dsr_contribution": round(c_dsr, 4),
            "sample_size_contribution": round(c_n, 4),
            "coherence_contribution": round(c_coherence, 4),
            "sharpe_variance_penalty": round(c_penalty, 4),
            "total_confidence_score": round(finding.confidence_score, 4),
        }

    def format_explanation_markdown(self, breakdown: dict[str, float]) -> str:
        """Format 4-signal confidence breakdown into human-readable Markdown table."""
        return (
            "### Confidence Score Mathematical Breakdown\n\n"
            "| Signal Component | Weight | Calculated Value | Score Contribution |\n"
            "|------------------|--------|------------------|--------------------|\n"
            f"| Mean DSR Signal | {self.scorer.W1:.2f} | - | `{breakdown.get('mean_dsr_contribution', 0.0):+.4f}` |\n"
            f"| Sample Size Signal | {self.scorer.W2:.2f} | - | `{breakdown.get('sample_size_contribution', 0.0):+.4f}` |\n"
            f"| Coherence Signal | {self.scorer.W3:.2f} | - | `{breakdown.get('coherence_contribution', 0.0):+.4f}` |\n"
            f"| Sharpe Variance Penalty | {self.scorer.W4:.2f} | - | `{breakdown.get('sharpe_variance_penalty', 0.0):+.4f}` |\n\n"
            f"**Final Confidence Score**: `{breakdown.get('total_confidence_score', 0.0):.4f}` / 1.0000"
        )
