"""Research Leaderboard & Statistical Confidence Ranking for ATHENA v2."""

from athena.catalog import ExperimentCatalog
from athena.intelligence.models import LeaderboardEntry


class ResearchLeaderboard:
    """Statistical confidence leaderboard and research ranking engine."""

    def build_leaderboard(
        self,
        catalog: ExperimentCatalog,
        symbol: str | None = None,
        stat_sig_only: bool = False,
    ) -> list[LeaderboardEntry]:
        """Build statistical confidence leaderboard from catalog records."""
        records = catalog.filter(symbol=symbol) if symbol else catalog.registry.list_records()
        entries: list[LeaderboardEntry] = []

        for rec in records:
            m = rec.metrics
            sharpe = float(m.get("sharpe_ratio", 0.0))
            psr = float(m.get("probabilistic_sharpe_ratio", 0.50))
            dsr = float(m.get("deflated_sharpe_ratio", psr))
            p_val = float(m.get("p_value", 1.0 - dsr))
            sig = bool(m.get("is_statistically_significant", False))

            if stat_sig_only and not sig:
                continue

            # Composite statistical confidence score
            conf_score = float(0.40 * dsr + 0.40 * psr + 0.20 * max(0.0, min(1.0, sharpe / 3.0)))

            entries.append(
                LeaderboardEntry(
                    rank=0,  # Assigned after sorting
                    experiment_id=rec.experiment_id,
                    strategy_name=rec.strategy_name,
                    symbol=rec.symbol,
                    sharpe_ratio=sharpe,
                    probabilistic_sharpe_ratio=psr,
                    deflated_sharpe_ratio=dsr,
                    p_value=p_val,
                    is_statistically_significant=sig,
                    confidence_score=conf_score,
                )
            )

        # Sort descending by confidence_score
        sorted_entries = sorted(entries, key=lambda e: e.confidence_score, reverse=True)

        final_leaderboard: list[LeaderboardEntry] = []
        for rank_idx, entry in enumerate(sorted_entries, start=1):
            final_leaderboard.append(
                LeaderboardEntry(
                    rank=rank_idx,
                    experiment_id=entry.experiment_id,
                    strategy_name=entry.strategy_name,
                    symbol=entry.symbol,
                    sharpe_ratio=entry.sharpe_ratio,
                    probabilistic_sharpe_ratio=entry.probabilistic_sharpe_ratio,
                    deflated_sharpe_ratio=entry.deflated_sharpe_ratio,
                    p_value=entry.p_value,
                    is_statistically_significant=entry.is_statistically_significant,
                    confidence_score=entry.confidence_score,
                )
            )

        return final_leaderboard
