"""Finding Extraction Pipeline for ATHENA Research Knowledge Engine.

Processes completed ExperimentRecord entries from ExperimentCatalog and emits
typed Finding objects across four extraction domains:
  - FEATURE_IMPORTANCE
  - PARAMETER_STABILITY
  - MARKET_REGIME_EFFECT
  - STRATEGY_ALPHA
"""

from datetime import UTC, datetime

from athena.catalog.models import ExperimentRecord
from athena.knowledge.models import Finding, FindingType


class FindingExtractor:
    """Deterministic pipeline that extracts Research Findings from experiment records.

    All synthesis is derived purely from empirical validation metrics.
    No speculative inference or look-ahead bias.
    """

    # Threshold constants
    STRATEGY_ALPHA_DSR_THRESHOLD: float = 0.95
    STRATEGY_ALPHA_SHARPE_THRESHOLD: float = 1.5
    FEATURE_IMPORTANCE_THRESHOLD: float = 0.15
    PARAMETER_STABILITY_DECAY_MAX: float = 0.10  # 10% max Sharpe decay

    def __init__(self) -> None:
        self._finding_counter: int = 0

    def _next_finding_id(self, prefix: str) -> str:
        self._finding_counter += 1
        return f"FND_{prefix}_{self._finding_counter:04d}"

    def _now_utc(self) -> str:
        return datetime.now(tz=UTC).isoformat()

    def extract_strategy_alpha(
        self, records: list[ExperimentRecord]
    ) -> list[Finding]:
        """Extract STRATEGY_ALPHA findings from experiments with DSR >= 0.95."""
        findings: list[Finding] = []
        now = self._now_utc()

        # Group by (symbol, timeframe, strategy_name)
        groups: dict[tuple[str, str, str], list[ExperimentRecord]] = {}
        for rec in records:
            key = (rec.symbol, rec.timeframe, rec.strategy_name)
            groups.setdefault(key, []).append(rec)

        for (symbol, timeframe, strategy_name), group in groups.items():
            supporting = [
                r for r in group
                if r.metrics.get("dsr", r.metrics.get("deflated_sharpe_ratio", 0.0))
                >= self.STRATEGY_ALPHA_DSR_THRESHOLD
                and r.metrics.get("sharpe_ratio", 0.0) >= self.STRATEGY_ALPHA_SHARPE_THRESHOLD
            ]
            if not supporting:
                continue

            findings.append(
                Finding(
                    finding_id=self._next_finding_id("ALPHA"),
                    finding_type=FindingType.STRATEGY_ALPHA,
                    claim=(
                        f"Strategy '{strategy_name}' demonstrates statistically significant "
                        f"alpha (DSR >= {self.STRATEGY_ALPHA_DSR_THRESHOLD}, "
                        f"Sharpe >= {self.STRATEGY_ALPHA_SHARPE_THRESHOLD}) "
                        f"on {symbol}/{timeframe} across {len(supporting)} experiments."
                    ),
                    symbol=symbol,
                    timeframe=timeframe,
                    confidence_score=0.50,  # Updated downstream by ConfidenceScorer
                    bayes_factor_aggregate=1.0,  # Updated downstream by EvidenceAggregator
                    source_experiment_ids=[r.experiment_id for r in supporting],
                    contradicting_experiment_ids=[],
                    created_at=now,
                    updated_at=now,
                )
            )
        return findings

    def extract_feature_importance(
        self, records: list[ExperimentRecord]
    ) -> list[Finding]:
        """Extract FEATURE_IMPORTANCE findings for transformers with mean importance > 0.15."""
        findings: list[Finding] = []
        now = self._now_utc()

        # Collect per-transformer importance scores across experiments
        feature_scores: dict[str, list[tuple[float, str]]] = {}  # feat -> [(score, exp_id)]
        for rec in records:
            for key, val in rec.metrics.items():
                if key.startswith("importance_"):
                    feat_name = key[len("importance_"):]
                    feature_scores.setdefault(feat_name, []).append((val, rec.experiment_id))

        for feat_name, score_exp_pairs in feature_scores.items():
            scores = [s for s, _ in score_exp_pairs]
            mean_importance = sum(scores) / len(scores)
            if mean_importance < self.FEATURE_IMPORTANCE_THRESHOLD:
                continue
            exp_ids = [e for _, e in score_exp_pairs]
            findings.append(
                Finding(
                    finding_id=self._next_finding_id("FEAT"),
                    finding_type=FindingType.FEATURE_IMPORTANCE,
                    claim=(
                        f"Feature transformer '{feat_name}' demonstrates robust predictive "
                        f"importance (mean={mean_importance:.3f} > {self.FEATURE_IMPORTANCE_THRESHOLD}) "
                        f"across {len(exp_ids)} experiments."
                    ),
                    source_experiment_ids=exp_ids,
                    contradicting_experiment_ids=[],
                    created_at=now,
                    updated_at=now,
                )
            )
        return findings

    def extract_parameter_stability(
        self, records: list[ExperimentRecord]
    ) -> list[Finding]:
        """Extract PARAMETER_STABILITY findings where Sharpe decay is within tolerance."""
        findings: list[Finding] = []
        now = self._now_utc()

        # Group by (symbol, timeframe, strategy_name) and look for sensitivity metrics
        groups: dict[tuple[str, str, str], list[ExperimentRecord]] = {}
        for rec in records:
            key = (rec.symbol, rec.timeframe, rec.strategy_name)
            groups.setdefault(key, []).append(rec)

        for (symbol, timeframe, strategy_name), group in groups.items():
            if len(group) < 3:
                continue  # Need sufficient diversity for stability assessment
            sharpes = [r.metrics.get("sharpe_ratio", 0.0) for r in group]
            max_sharpe = max(sharpes) if sharpes else 0.0
            min_sharpe = min(sharpes) if sharpes else 0.0
            if max_sharpe <= 0.0:
                continue
            decay = (max_sharpe - min_sharpe) / max_sharpe
            if decay > self.PARAMETER_STABILITY_DECAY_MAX:
                continue
            findings.append(
                Finding(
                    finding_id=self._next_finding_id("PARAM"),
                    finding_type=FindingType.PARAMETER_STABILITY,
                    claim=(
                        f"Strategy '{strategy_name}' on {symbol}/{timeframe} demonstrates "
                        f"robust parameter stability (Sharpe decay={decay:.1%} "
                        f"< {self.PARAMETER_STABILITY_DECAY_MAX:.0%} tolerance) "
                        f"across {len(group)} experiments."
                    ),
                    symbol=symbol,
                    timeframe=timeframe,
                    source_experiment_ids=[r.experiment_id for r in group],
                    contradicting_experiment_ids=[],
                    created_at=now,
                    updated_at=now,
                )
            )
        return findings

    def extract_market_regime_effects(
        self, records: list[ExperimentRecord]
    ) -> list[Finding]:
        """Extract MARKET_REGIME_EFFECT findings based on regime-tagged experiment metrics."""
        findings: list[Finding] = []
        now = self._now_utc()

        regime_groups: dict[str, list[ExperimentRecord]] = {}
        for rec in records:
            for tag in rec.tags:
                if tag.startswith("regime:"):
                    regime = tag[len("regime:"):]
                    regime_groups.setdefault(regime, []).append(rec)

        for regime, group in regime_groups.items():
            alpha_recs = [
                r for r in group
                if r.metrics.get("sharpe_ratio", 0.0) >= self.STRATEGY_ALPHA_SHARPE_THRESHOLD
            ]
            if not alpha_recs:
                continue
            findings.append(
                Finding(
                    finding_id=self._next_finding_id("REGIME"),
                    finding_type=FindingType.MARKET_REGIME_EFFECT,
                    claim=(
                        f"Market regime '{regime}' is associated with elevated strategy "
                        f"performance (Sharpe >= {self.STRATEGY_ALPHA_SHARPE_THRESHOLD}) "
                        f"across {len(alpha_recs)} of {len(group)} experiments."
                    ),
                    source_experiment_ids=[r.experiment_id for r in alpha_recs],
                    contradicting_experiment_ids=[],
                    created_at=now,
                    updated_at=now,
                )
            )
        return findings

    def extract_all(self, records: list[ExperimentRecord]) -> list[Finding]:
        """Run all extraction pipelines and return merged finding list."""
        findings: list[Finding] = []
        findings.extend(self.extract_strategy_alpha(records))
        findings.extend(self.extract_feature_importance(records))
        findings.extend(self.extract_parameter_stability(records))
        findings.extend(self.extract_market_regime_effects(records))
        return findings
