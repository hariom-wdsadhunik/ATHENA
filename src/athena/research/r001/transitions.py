"""Family B Secondary Transitions Statistical Engine for ATHENA R001.

Implements ratified Family B methodology:
  - B-DEC-01: 2x2 Directional Contingency Analysis
  - B-DEC-02: Pairwise exclusion of zero-return sessions (Close == Open)
  - Exclusion of weekend (Friday NY -> Monday Asia) and non-consecutive trading sessions
  - B-GAP-01: No arbitrary minimum sample size; returns INSUFFICIENT_DATA when invalid
  - B-GAP-02: Secondary descriptive association metric = Phi coefficient; primary effect = Odds Ratio
  - Pearson Chi-Square with Yates correction (df=1) with Fisher's Exact fallback when any expected count < 5
  - Fixed M=42 FDR accounting under Benjamini-Hochberg (q*=0.05)
  - Strictly NO PBER dependency
"""

from collections.abc import Sequence
from datetime import timedelta

from athena.research.r001.models import (
    FamilyBTransitionSummary,
    StatisticalResultStatus,
    TradingDayBlock,
)
from athena.research.r001.stats import directional_contingency_test


class FamilyBTransitionEngine:
    """Engine for evaluating secondary session-to-session directional transitions (Family B)."""

    TRANSITION_PAIRS = ("Asia->London", "London->NY", "NY->Asia")

    @classmethod
    def extract_session_deltas(
        cls,
        blocks: Sequence[TradingDayBlock],
        transition_name: str,
    ) -> tuple[list[float], list[float]]:
        """Extract paired session return deltas (Close - Open) for a transition.

        Enforces:
          - Valid session presence and minimum required bar counts.
          - Asia->London: intra-day pairing on day D_i.
          - London->NY: intra-day pairing on day D_i.
          - NY->Asia: cross-day pairing (NY on D_i -> Asia on D_{i+1}) strictly when D_{i+1} - D_i == 1 day.
          - Friday NY -> Monday Asia is strictly EXCLUDED.
          - Midweek holiday non-consecutive days are strictly EXCLUDED.
        """
        sorted_blocks = sorted(blocks, key=lambda b: b.trading_date)
        x_deltas: list[float] = []
        y_deltas: list[float] = []

        if transition_name == "Asia->London":
            for b in sorted_blocks:
                if (
                    b.asian is not None
                    and b.asian.is_present
                    and b.london is not None
                    and b.london.is_present
                ):
                    x_deltas.append(float(b.asian.close_price - b.asian.open_price))
                    y_deltas.append(float(b.london.close_price - b.london.open_price))

        elif transition_name == "London->NY":
            for b in sorted_blocks:
                if (
                    b.london is not None
                    and b.london.is_present
                    and b.new_york is not None
                    and b.new_york.is_present
                ):
                    x_deltas.append(float(b.london.close_price - b.london.open_price))
                    y_deltas.append(float(b.new_york.close_price - b.new_york.open_price))

        elif transition_name == "NY->Asia":
            for i in range(len(sorted_blocks) - 1):
                b_curr = sorted_blocks[i]
                b_next = sorted_blocks[i + 1]

                # Strictly require consecutive calendar days (D_{i+1} - D_i == 1 day)
                # This automatically excludes Friday->Monday (diff=3 days) and holiday gaps (diff >= 2 days)
                if b_next.trading_date - b_curr.trading_date != timedelta(days=1):
                    continue

                if (
                    b_curr.new_york is not None
                    and b_curr.new_york.is_present
                    and b_next.asian is not None
                    and b_next.asian.is_present
                ):
                    x_deltas.append(float(b_curr.new_york.close_price - b_curr.new_york.open_price))
                    y_deltas.append(float(b_next.asian.close_price - b_next.asian.open_price))

        else:
            raise ValueError(f"Unknown transition pair name: {transition_name}. Expected one of {cls.TRANSITION_PAIRS}")

        return x_deltas, y_deltas

    @classmethod
    def evaluate_transition(
        cls,
        dataset_id: str,
        transition_name: str,
        blocks: Sequence[TradingDayBlock],
    ) -> FamilyBTransitionSummary:
        """Evaluate a single Family B transition pair across dataset trading blocks."""
        x_deltas, y_deltas = cls.extract_session_deltas(blocks, transition_name)

        if not x_deltas or not y_deltas or len(x_deltas) == 0:
            return FamilyBTransitionSummary(
                dataset_id=dataset_id,
                transition_name=transition_name,
                sample_size_n=0,
                statistic_value=0.0,
                p_value_raw=1.0,
                status=StatisticalResultStatus.INSUFFICIENT_DATA,
                metadata={"reason": "No qualifying session pairs available"},
            )

        try:
            res = directional_contingency_test(x_deltas, y_deltas)
            return FamilyBTransitionSummary(
                dataset_id=dataset_id,
                transition_name=transition_name,
                sample_size_n=res.sample_size_n,
                statistic_value=res.statistic,
                p_value_raw=res.p_value,
                status=StatisticalResultStatus.VALID,
                odds_ratio=res.odds_ratio,
                odds_ratio_ci_lower=res.odds_ratio_ci_lower,
                odds_ratio_ci_upper=res.odds_ratio_ci_upper,
                phi_coefficient=res.phi_coefficient,
                contingency_table=[list(res.table[0]), list(res.table[1])],
                n_zero_excluded=res.n_zero_excluded,
                test_used=res.test_used,
                metadata={
                    "contingency_table": res.table,
                    "test_used": res.test_used,
                },
            )
        except ValueError as err:
            return FamilyBTransitionSummary(
                dataset_id=dataset_id,
                transition_name=transition_name,
                sample_size_n=len(x_deltas),
                statistic_value=0.0,
                p_value_raw=1.0,
                status=StatisticalResultStatus.INSUFFICIENT_DATA,
                metadata={"reason": str(err)},
            )

    @classmethod
    def evaluate_all_transitions(
        cls,
        dataset_id: str,
        blocks: Sequence[TradingDayBlock],
    ) -> list[FamilyBTransitionSummary]:
        """Evaluate all 3 canonical Family B transitions for a dataset."""
        return [cls.evaluate_transition(dataset_id, t_name, blocks) for t_name in cls.TRANSITION_PAIRS]
