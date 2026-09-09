"""Hypothesis Evaluation Engines for ATHENA R001 — Market Session Structure Research Program.

Implements non-parametric statistical evaluation for:
  - H1: Session Volatility Differentiation (Realized Volatility / Normalized Session Range)
  - H2: Intraday Directional Persistence (Session Directional Efficiency Ratio - SDER)

Also provides R001PreflightAuditor for Dry Run B non-inferential dataset coverage audits.
"""

from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from athena.research.r001.bootstrap import TradingDayBlockBootstrap
from athena.research.r001.data_contract import R001DataContract
from athena.research.r001.models import (
    BCaResult,
    PBERObservation,
    R001CategoricalMCResult,
    SessionObservation,
    SessionType,
    TradingDayBlock,
)
from athena.research.r001.session_builder import SessionBuilder
from athena.research.r001.stats import (
    cochran_q_test,
    friedman_test,
    holm_bonferroni_adjust,
    mcnemar_test,
    paired_wilcoxon_test,
)


class StatisticalResultStatus(StrEnum):
    """Execution status for hypothesis evaluation."""

    VALID = "Valid"
    INSUFFICIENT_DATA = "InsufficientData"
    DEGENERATE = "Degenerate"
    INVALID_INPUT = "InvalidInput"


class PairwiseResult(BaseModel):
    """Immutable result container for post-hoc pairwise session comparisons."""

    model_config = ConfigDict(frozen=True)

    pair_name: str = Field(description="Name of comparison pair (e.g. Asian_vs_London)")
    statistic: float = Field(description="Wilcoxon W statistic")
    raw_p_value: float = Field(description="Unadjusted two-sided p-value")
    adjusted_p_value: float = Field(description="Holm-Bonferroni FWER adjusted p-value")
    num_pairs: int = Field(ge=0, description="Number of valid matched pairs")
    zero_diff_count: int = Field(ge=0, description="Count of zero-difference pairs")
    is_significant: bool = Field(description="True if adjusted_p_value < alpha")


class H1Result(BaseModel):
    """Immutable evaluation result for Hypothesis H1 (Session Volatility)."""

    model_config = ConfigDict(frozen=True)

    hypothesis_id: str = Field(default="H1")
    dataset_id: str = Field(min_length=1)
    symbol: str = Field(min_length=1)
    timeframe: str = Field(min_length=1)
    metric_name: str = Field(default="NormalizedSessionRange")
    status: StatisticalResultStatus
    total_trading_days: int = Field(ge=0)
    matched_days_count: int = Field(ge=0)
    excluded_days_count: int = Field(ge=0)
    missing_session_counts: dict[str, int]
    omnibus_statistic: float
    omnibus_p_value: float
    kendalls_w: float
    alpha: float = Field(default=0.01)
    omnibus_significant: bool
    pairwise_results: list[PairwiseResult]
    session_means: dict[str, float]
    session_medians: dict[str, float]


class H2Result(BaseModel):
    """Immutable evaluation result for Hypothesis H2 (Directional Persistence / SDER)."""

    model_config = ConfigDict(frozen=True)

    hypothesis_id: str = Field(default="H2")
    dataset_id: str = Field(min_length=1)
    symbol: str = Field(min_length=1)
    timeframe: str = Field(min_length=1)
    metric_name: str = Field(default="SDER")
    status: StatisticalResultStatus
    total_trading_days: int = Field(ge=0)
    matched_days_count: int = Field(ge=0)
    excluded_days_count: int = Field(ge=0)
    missing_session_counts: dict[str, int]
    omnibus_statistic: float
    omnibus_p_value: float
    kendalls_w: float
    alpha: float = Field(default=0.01)
    omnibus_significant: bool
    pairwise_results: list[PairwiseResult]
    session_means: dict[str, float]
    session_medians: dict[str, float]


class H3Result(BaseModel):
    """Immutable evaluation result for Hypothesis H3 (Price Reversal Frequency)."""

    model_config = ConfigDict(frozen=True)

    hypothesis_id: str = Field(default="H3")
    dataset_id: str = Field(min_length=1)
    symbol: str = Field(min_length=1)
    timeframe: str = Field(min_length=1)
    metric_name: str = Field(default="PriceReversalFrequency")
    status: StatisticalResultStatus
    total_trading_days: int = Field(ge=0)
    matched_days_count: int = Field(ge=0)
    excluded_days_count: int = Field(ge=0)
    missing_session_counts: dict[str, int]
    omnibus_statistic: float
    omnibus_p_value: float
    degrees_of_freedom: int = Field(default=2)
    alpha: float = Field(default=0.01)
    omnibus_significant: bool
    pairwise_results: list[PairwiseResult]
    session_reversal_rates: dict[str, float]


class H4Result(BaseModel):
    """Immutable evaluation result for Hypothesis H4 (Breakout Frequency)."""

    model_config = ConfigDict(frozen=True)

    hypothesis_id: str = Field(default="H4")
    dataset_id: str = Field(min_length=1)
    symbol: str = Field(min_length=1)
    timeframe: str = Field(min_length=1)
    metric_name: str = Field(default="AsianBreakoutFrequency")
    status: StatisticalResultStatus
    total_trading_days: int = Field(ge=0)
    matched_days_count: int = Field(ge=0)
    excluded_days_count: int = Field(ge=0)
    missing_session_counts: dict[str, int]
    omnibus_statistic: float
    omnibus_p_value: float
    degrees_of_freedom: int = Field(default=2)
    alpha: float = Field(default=0.01)
    omnibus_significant: bool
    pairwise_results: list[PairwiseResult]
    session_breakout_rates: dict[str, float]


def compute_session_reversal(obs: SessionObservation) -> bool:
    """Compute binary Price Reversal Indicator for a session observation.

    Formula: Returns True (1) if session range > 0 and body / range < 0.50 (price retraced > 50% of range).
    Returns False (0) otherwise.
    """
    rng = obs.high_price - obs.low_price
    if rng <= 0.0 or obs.open_price <= 0.0:
        return False
    body = abs(obs.close_price - obs.open_price)
    return bool(body / rng < 0.50)


def compute_session_breakout(obs: SessionObservation, asian_high: float, asian_low: float) -> bool:
    """Compute binary Asian Range Breakout Indicator for a session observation.

    Safety Invariant:
        Asian session itself (session_type == ASIAN) is the reference range generator and CANNOT breakout of its own range.
        Always returns False for ASIAN.

    For London and New York sessions:
        Returns True (1) if close_price > asian_high or close_price < asian_low.
        Returns False (0) otherwise.
    """
    if obs.session_type == SessionType.ASIAN:
        return False

    if asian_high <= asian_low or asian_high <= 0.0:
        return False

    return bool(obs.close_price > asian_high or obs.close_price < asian_low)



def compute_session_volatility(obs: SessionObservation) -> float:
    """Compute Normalized Session Range / relative range metric for a session observation.

    Formula: (High - Low) / Open
    If Open == 0, returns 0.0.
    """
    if obs.open_price <= 0.0 or obs.high_price < obs.low_price:
        return 0.0
    return float((obs.high_price - obs.low_price) / obs.open_price)


def compute_session_sder(obs: SessionObservation) -> float:
    """Compute Session Directional Efficiency Ratio (SDER) for a session observation.

    Formula: |Close - Open| / (High - Low)
    If (High - Low) == 0, returns 0.0.
    """
    rng = obs.high_price - obs.low_price
    if rng <= 0.0:
        return 0.0
    eff = abs(obs.close_price - obs.open_price) / rng
    return float(min(1.0, max(0.0, eff)))


class H1Engine:
    """Statistical evaluation engine for Hypothesis H1 (Session Volatility)."""

    @classmethod
    def evaluate_blocks(
        cls,
        blocks: list[TradingDayBlock],
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
        alpha: float = 0.01,
    ) -> H1Result:
        """Evaluate Hypothesis H1 across a sequence of TradingDayBlock structures."""
        total_days = len(blocks)
        missing_counts = {"Asian": 0, "London": 0, "New York": 0}

        matched_blocks: list[TradingDayBlock] = []

        for block in blocks:
            if block.asian is None or not block.asian.is_present:
                missing_counts["Asian"] += 1
            if block.london is None or not block.london.is_present:
                missing_counts["London"] += 1
            if block.new_york is None or not block.new_york.is_present:
                missing_counts["New York"] += 1

            if block.has_all_sessions:
                matched_blocks.append(block)

        matched_count = len(matched_blocks)
        excluded_count = total_days - matched_count

        if matched_count < 2:
            return H1Result(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                metric_name="NormalizedSessionRange",
                status=StatisticalResultStatus.INSUFFICIENT_DATA,
                total_trading_days=total_days,
                matched_days_count=matched_count,
                excluded_days_count=excluded_count,
                missing_session_counts=missing_counts,
                omnibus_statistic=0.0,
                omnibus_p_value=1.0,
                kendalls_w=0.0,
                alpha=alpha,
                omnibus_significant=False,
                pairwise_results=[],
                session_means={"Asian": 0.0, "London": 0.0, "New York": 0.0},
                session_medians={"Asian": 0.0, "London": 0.0, "New York": 0.0},
            )

        # Build N x 3 matrix for matched blocks: [Asian, London, NY]
        matrix = np.zeros((matched_count, 3), dtype=np.float64)

        for i, block in enumerate(matched_blocks):
            assert block.asian is not None and block.london is not None and block.new_york is not None
            matrix[i, 0] = compute_session_volatility(block.asian)
            matrix[i, 1] = compute_session_volatility(block.london)
            matrix[i, 2] = compute_session_volatility(block.new_york)

        # Run Friedman omnibus test
        try:
            friedman_res = friedman_test(matrix)
        except Exception:
            return H1Result(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                metric_name="NormalizedSessionRange",
                status=StatisticalResultStatus.DEGENERATE,
                total_trading_days=total_days,
                matched_days_count=matched_count,
                excluded_days_count=excluded_count,
                missing_session_counts=missing_counts,
                omnibus_statistic=0.0,
                omnibus_p_value=1.0,
                kendalls_w=0.0,
                alpha=alpha,
                omnibus_significant=False,
                pairwise_results=[],
                session_means={"Asian": 0.0, "London": 0.0, "New York": 0.0},
                session_medians={"Asian": 0.0, "London": 0.0, "New York": 0.0},
            )

        # Execute 3 post-hoc paired Wilcoxon tests
        pairs_def = [
            ("Asian_vs_London", 0, 1),
            ("Asian_vs_NY", 0, 2),
            ("London_vs_NY", 1, 2),
        ]
        raw_p_values: list[float] = []
        wilcoxon_outputs = []

        for pair_name, c1, c2 in pairs_def:
            w_res = paired_wilcoxon_test(matrix[:, c1], matrix[:, c2])
            raw_p_values.append(w_res.p_value)
            wilcoxon_outputs.append((pair_name, w_res))

        adjusted_p_values = holm_bonferroni_adjust(raw_p_values)

        pairwise_results: list[PairwiseResult] = []
        for (pair_name, w_res), raw_p, adj_p in zip(wilcoxon_outputs, raw_p_values, adjusted_p_values, strict=True):
            pw_res = PairwiseResult(
                pair_name=pair_name,
                statistic=w_res.statistic,
                raw_p_value=raw_p,
                adjusted_p_value=adj_p,
                num_pairs=w_res.num_pairs,
                zero_diff_count=w_res.zero_diff_count,
                is_significant=bool(adj_p < alpha),
            )
            pairwise_results.append(pw_res)

        session_means = {
            "Asian": float(np.mean(matrix[:, 0])),
            "London": float(np.mean(matrix[:, 1])),
            "New York": float(np.mean(matrix[:, 2])),
        }
        session_medians = {
            "Asian": float(np.median(matrix[:, 0])),
            "London": float(np.median(matrix[:, 1])),
            "New York": float(np.median(matrix[:, 2])),
        }

        omnibus_sig = bool(friedman_res.p_value < alpha)

        return H1Result(
            dataset_id=dataset_id,
            symbol=symbol,
            timeframe=timeframe,
            metric_name="NormalizedSessionRange",
            status=StatisticalResultStatus.VALID,
            total_trading_days=total_days,
            matched_days_count=matched_count,
            excluded_days_count=excluded_count,
            missing_session_counts=missing_counts,
            omnibus_statistic=friedman_res.statistic,
            omnibus_p_value=friedman_res.p_value,
            kendalls_w=friedman_res.kendalls_w,
            alpha=alpha,
            omnibus_significant=omnibus_sig,
            pairwise_results=pairwise_results,
            session_means=session_means,
            session_medians=session_medians,
        )


class H2Engine:
    """Statistical evaluation engine for Hypothesis H2 (Directional Persistence / SDER)."""

    @classmethod
    def evaluate_blocks(
        cls,
        blocks: list[TradingDayBlock],
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
        alpha: float = 0.01,
    ) -> H2Result:
        """Evaluate Hypothesis H2 across a sequence of TradingDayBlock structures."""
        total_days = len(blocks)
        missing_counts = {"Asian": 0, "London": 0, "New York": 0}

        matched_blocks: list[TradingDayBlock] = []

        for block in blocks:
            if block.asian is None or not block.asian.is_present:
                missing_counts["Asian"] += 1
            if block.london is None or not block.london.is_present:
                missing_counts["London"] += 1
            if block.new_york is None or not block.new_york.is_present:
                missing_counts["New York"] += 1

            if block.has_all_sessions:
                matched_blocks.append(block)

        matched_count = len(matched_blocks)
        excluded_count = total_days - matched_count

        if matched_count < 2:
            return H2Result(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                metric_name="SDER",
                status=StatisticalResultStatus.INSUFFICIENT_DATA,
                total_trading_days=total_days,
                matched_days_count=matched_count,
                excluded_days_count=excluded_count,
                missing_session_counts=missing_counts,
                omnibus_statistic=0.0,
                omnibus_p_value=1.0,
                kendalls_w=0.0,
                alpha=alpha,
                omnibus_significant=False,
                pairwise_results=[],
                session_means={"Asian": 0.0, "London": 0.0, "New York": 0.0},
                session_medians={"Asian": 0.0, "London": 0.0, "New York": 0.0},
            )

        # Build N x 3 matrix for matched blocks: [Asian, London, NY]
        matrix = np.zeros((matched_count, 3), dtype=np.float64)

        for i, block in enumerate(matched_blocks):
            assert block.asian is not None and block.london is not None and block.new_york is not None
            matrix[i, 0] = compute_session_sder(block.asian)
            matrix[i, 1] = compute_session_sder(block.london)
            matrix[i, 2] = compute_session_sder(block.new_york)

        # Run Friedman omnibus test
        try:
            friedman_res = friedman_test(matrix)
        except Exception:
            return H2Result(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                metric_name="SDER",
                status=StatisticalResultStatus.DEGENERATE,
                total_trading_days=total_days,
                matched_days_count=matched_count,
                excluded_days_count=excluded_count,
                missing_session_counts=missing_counts,
                omnibus_statistic=0.0,
                omnibus_p_value=1.0,
                kendalls_w=0.0,
                alpha=alpha,
                omnibus_significant=False,
                pairwise_results=[],
                session_means={"Asian": 0.0, "London": 0.0, "New York": 0.0},
                session_medians={"Asian": 0.0, "London": 0.0, "New York": 0.0},
            )

        # Execute 3 post-hoc paired Wilcoxon tests
        pairs_def = [
            ("Asian_vs_London", 0, 1),
            ("Asian_vs_NY", 0, 2),
            ("London_vs_NY", 1, 2),
        ]
        raw_p_values: list[float] = []
        wilcoxon_outputs = []

        for pair_name, c1, c2 in pairs_def:
            w_res = paired_wilcoxon_test(matrix[:, c1], matrix[:, c2])
            raw_p_values.append(w_res.p_value)
            wilcoxon_outputs.append((pair_name, w_res))

        adjusted_p_values = holm_bonferroni_adjust(raw_p_values)

        pairwise_results: list[PairwiseResult] = []
        for (pair_name, w_res), raw_p, adj_p in zip(wilcoxon_outputs, raw_p_values, adjusted_p_values, strict=True):
            pw_res = PairwiseResult(
                pair_name=pair_name,
                statistic=w_res.statistic,
                raw_p_value=raw_p,
                adjusted_p_value=adj_p,
                num_pairs=w_res.num_pairs,
                zero_diff_count=w_res.zero_diff_count,
                is_significant=bool(adj_p < alpha),
            )
            pairwise_results.append(pw_res)

        session_means = {
            "Asian": float(np.mean(matrix[:, 0])),
            "London": float(np.mean(matrix[:, 1])),
            "New York": float(np.mean(matrix[:, 2])),
        }
        session_medians = {
            "Asian": float(np.median(matrix[:, 0])),
            "London": float(np.median(matrix[:, 1])),
            "New York": float(np.median(matrix[:, 2])),
        }

        omnibus_sig = bool(friedman_res.p_value < alpha)

        return H2Result(
            dataset_id=dataset_id,
            symbol=symbol,
            timeframe=timeframe,
            metric_name="SDER",
            status=StatisticalResultStatus.VALID,
            total_trading_days=total_days,
            matched_days_count=matched_count,
            excluded_days_count=excluded_count,
            missing_session_counts=missing_counts,
            omnibus_statistic=friedman_res.statistic,
            omnibus_p_value=friedman_res.p_value,
            kendalls_w=friedman_res.kendalls_w,
            alpha=alpha,
            omnibus_significant=omnibus_sig,
            pairwise_results=pairwise_results,
            session_means=session_means,
            session_medians=session_medians,
        )


class H3Engine:
    """Statistical evaluation engine for Hypothesis H3 (Price Reversal Frequency)."""

    @classmethod
    def evaluate_matrix(
        cls,
        matrix: np.ndarray,
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
        alpha: float = 0.01,
        total_days: int | None = None,
        missing_counts: dict[str, int] | None = None,
    ) -> H3Result:
        """Evaluate Hypothesis H3 across an N x 3 binary matrix [Asian, London, NY]."""
        n, k = matrix.shape if matrix.ndim == 2 else (0, 0)
        tot_days = total_days if total_days is not None else n
        miss_counts = missing_counts if missing_counts is not None else {"Asian": 0, "London": 0, "New York": 0}
        excluded_count = tot_days - n

        if n < 2 or k != 3:
            return H3Result(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                status=StatisticalResultStatus.INSUFFICIENT_DATA,
                total_trading_days=tot_days,
                matched_days_count=n,
                excluded_days_count=excluded_count,
                missing_session_counts=miss_counts,
                omnibus_statistic=0.0,
                omnibus_p_value=1.0,
                degrees_of_freedom=2,
                alpha=alpha,
                omnibus_significant=False,
                pairwise_results=[],
                session_reversal_rates={"Asian": 0.0, "London": 0.0, "New York": 0.0},
            )

        try:
            q_res = cochran_q_test(matrix)
        except Exception:
            return H3Result(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                status=StatisticalResultStatus.DEGENERATE,
                total_trading_days=tot_days,
                matched_days_count=n,
                excluded_days_count=excluded_count,
                missing_session_counts=miss_counts,
                omnibus_statistic=0.0,
                omnibus_p_value=1.0,
                degrees_of_freedom=2,
                alpha=alpha,
                omnibus_significant=False,
                pairwise_results=[],
                session_reversal_rates={"Asian": 0.0, "London": 0.0, "New York": 0.0},
            )

        pairs_def = [
            ("Asian_vs_London", 0, 1),
            ("Asian_vs_NY", 0, 2),
            ("London_vs_NY", 1, 2),
        ]
        raw_p_values: list[float] = []
        mcnemar_outputs = []

        for pair_name, c1, c2 in pairs_def:
            m_res = mcnemar_test(matrix[:, c1], matrix[:, c2])
            raw_p_values.append(m_res.p_value)
            mcnemar_outputs.append((pair_name, m_res))

        adjusted_p_values = holm_bonferroni_adjust(raw_p_values)

        pairwise_results: list[PairwiseResult] = []
        for (pair_name, m_res), raw_p, adj_p in zip(mcnemar_outputs, raw_p_values, adjusted_p_values, strict=True):
            pw_res = PairwiseResult(
                pair_name=pair_name,
                statistic=m_res.statistic,
                raw_p_value=raw_p,
                adjusted_p_value=adj_p,
                num_pairs=m_res.num_pairs,
                zero_diff_count=max(0, m_res.num_pairs - m_res.discordant_count),
                is_significant=bool(adj_p < alpha),
            )
            pairwise_results.append(pw_res)

        rev_rates = {
            "Asian": float(np.mean(matrix[:, 0])),
            "London": float(np.mean(matrix[:, 1])),
            "New York": float(np.mean(matrix[:, 2])),
        }

        omnibus_sig = bool(q_res.p_value < alpha)

        return H3Result(
            dataset_id=dataset_id,
            symbol=symbol,
            timeframe=timeframe,
            status=StatisticalResultStatus.VALID,
            total_trading_days=tot_days,
            matched_days_count=n,
            excluded_days_count=excluded_count,
            missing_session_counts=miss_counts,
            omnibus_statistic=q_res.statistic,
            omnibus_p_value=q_res.p_value,
            degrees_of_freedom=q_res.df,
            alpha=alpha,
            omnibus_significant=omnibus_sig,
            pairwise_results=pairwise_results,
            session_reversal_rates=rev_rates,
        )

    @classmethod
    def evaluate_blocks(
        cls,
        blocks: list[TradingDayBlock],
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
        alpha: float = 0.01,
    ) -> H3Result:
        """Evaluate Hypothesis H3 across a sequence of TradingDayBlock structures."""
        total_days = len(blocks)
        missing_counts = {"Asian": 0, "London": 0, "New York": 0}
        matched_blocks: list[TradingDayBlock] = []

        for block in blocks:
            if block.asian is None or not block.asian.is_present:
                missing_counts["Asian"] += 1
            if block.london is None or not block.london.is_present:
                missing_counts["London"] += 1
            if block.new_york is None or not block.new_york.is_present:
                missing_counts["New York"] += 1

            if block.has_all_sessions:
                matched_blocks.append(block)

        matched_count = len(matched_blocks)
        if matched_count < 2:
            return cls.evaluate_matrix(
                matrix=np.zeros((0, 3)),
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                alpha=alpha,
                total_days=total_days,
                missing_counts=missing_counts,
            )

        matrix = np.zeros((matched_count, 3), dtype=np.float64)
        for i, block in enumerate(matched_blocks):
            assert block.asian is not None and block.london is not None and block.new_york is not None
            matrix[i, 0] = 1.0 if compute_session_reversal(block.asian) else 0.0
            matrix[i, 1] = 1.0 if compute_session_reversal(block.london) else 0.0
            matrix[i, 2] = 1.0 if compute_session_reversal(block.new_york) else 0.0

        return cls.evaluate_matrix(
            matrix=matrix,
            dataset_id=dataset_id,
            symbol=symbol,
            timeframe=timeframe,
            alpha=alpha,
            total_days=total_days,
            missing_counts=missing_counts,
        )


class H4Engine:
    """Statistical evaluation engine for Hypothesis H4 (Asian Range Breakout Frequency).

    Scientific & Structural Design:
        - Asian session (col 0) constructs the reference range (00:00-08:00 UTC).
        - Asian session cannot break its own reference range; col 0 is forced to 0.0.
        - Evaluative sessions: London (col 1) and New York (col 2).
        - Primary Statistical Test: McNemar's paired binary test on matched (London, NY) outcomes.
          (Degrees of freedom df = 1 for k=2 evaluative sessions).
    """

    @classmethod
    def evaluate_matrix(
        cls,
        matrix: np.ndarray,
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
        alpha: float = 0.01,
        total_days: int | None = None,
        missing_counts: dict[str, int] | None = None,
    ) -> H4Result:
        """Evaluate Hypothesis H4 across an N x 3 binary matrix [Asian, London, NY].

        Firewall Invariant:
            Asian column (col 0) is reference generator, forced to 0.
        """
        n, k = matrix.shape if matrix.ndim == 2 else (0, 0)
        tot_days = total_days if total_days is not None else n
        miss_counts = missing_counts if missing_counts is not None else {"Asian": 0, "London": 0, "New York": 0}
        excluded_count = tot_days - n

        if n < 2 or k != 3:
            return H4Result(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                status=StatisticalResultStatus.INSUFFICIENT_DATA,
                total_trading_days=tot_days,
                matched_days_count=n,
                excluded_days_count=excluded_count,
                missing_session_counts=miss_counts,
                omnibus_statistic=0.0,
                omnibus_p_value=1.0,
                degrees_of_freedom=1,
                alpha=alpha,
                omnibus_significant=False,
                pairwise_results=[],
                session_breakout_rates={"Asian": 0.0, "London": 0.0, "New York": 0.0},
            )

        # Enforce firewall invariant: Asian session cannot breakout of its own reference range
        mat_clean = matrix.copy()
        mat_clean[:, 0] = 0.0

        # Primary test: McNemar's test comparing London (col 1) vs New York (col 2) with df = 1
        mcnemar_primary = mcnemar_test(mat_clean[:, 1], mat_clean[:, 2])

        pairs_def = [
            ("Asian_vs_London", 0, 1),
            ("Asian_vs_NY", 0, 2),
            ("London_vs_NY", 1, 2),
        ]
        raw_p_values: list[float] = []
        mcnemar_outputs = []

        for pair_name, c1, c2 in pairs_def:
            m_res = mcnemar_test(mat_clean[:, c1], mat_clean[:, c2])
            raw_p_values.append(m_res.p_value)
            mcnemar_outputs.append((pair_name, m_res))

        adjusted_p_values = holm_bonferroni_adjust(raw_p_values)

        pairwise_results: list[PairwiseResult] = []
        for (pair_name, m_res), raw_p, adj_p in zip(mcnemar_outputs, raw_p_values, adjusted_p_values, strict=True):
            pw_res = PairwiseResult(
                pair_name=pair_name,
                statistic=m_res.statistic,
                raw_p_value=raw_p,
                adjusted_p_value=adj_p,
                num_pairs=m_res.num_pairs,
                zero_diff_count=max(0, m_res.num_pairs - m_res.discordant_count),
                is_significant=bool(adj_p < alpha),
            )
            pairwise_results.append(pw_res)

        brk_rates = {
            "Asian": float(np.mean(mat_clean[:, 0])),
            "London": float(np.mean(mat_clean[:, 1])),
            "New York": float(np.mean(mat_clean[:, 2])),
        }

        omnibus_sig = bool(mcnemar_primary.p_value < alpha)

        return H4Result(
            dataset_id=dataset_id,
            symbol=symbol,
            timeframe=timeframe,
            status=StatisticalResultStatus.VALID,
            total_trading_days=tot_days,
            matched_days_count=n,
            excluded_days_count=excluded_count,
            missing_session_counts=miss_counts,
            omnibus_statistic=mcnemar_primary.statistic,
            omnibus_p_value=mcnemar_primary.p_value,
            degrees_of_freedom=1,  # k=2 evaluative sessions (London vs NY)
            alpha=alpha,
            omnibus_significant=omnibus_sig,
            pairwise_results=pairwise_results,
            session_breakout_rates=brk_rates,
        )

    @classmethod
    def evaluate_blocks(
        cls,
        blocks: list[TradingDayBlock],
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
        alpha: float = 0.01,
    ) -> H4Result:
        """Evaluate Hypothesis H4 across a sequence of TradingDayBlock structures."""
        total_days = len(blocks)
        missing_counts = {"Asian": 0, "London": 0, "New York": 0}
        matched_blocks: list[TradingDayBlock] = []

        for block in blocks:
            if block.asian is None or not block.asian.is_present:
                missing_counts["Asian"] += 1
            if block.london is None or not block.london.is_present:
                missing_counts["London"] += 1
            if block.new_york is None or not block.new_york.is_present:
                missing_counts["New York"] += 1

            if block.has_all_sessions:
                matched_blocks.append(block)

        matched_count = len(matched_blocks)
        if matched_count < 2:
            return cls.evaluate_matrix(
                matrix=np.zeros((0, 3)),
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                alpha=alpha,
                total_days=total_days,
                missing_counts=missing_counts,
            )

        matrix = np.zeros((matched_count, 3), dtype=np.float64)
        for i, block in enumerate(matched_blocks):
            assert block.asian is not None and block.london is not None and block.new_york is not None
            a_high = block.asian.high_price
            a_low = block.asian.low_price

            matrix[i, 0] = 0.0  # Asian is reference
            matrix[i, 1] = 1.0 if compute_session_breakout(block.london, a_high, a_low) else 0.0
            matrix[i, 2] = 1.0 if compute_session_breakout(block.new_york, a_high, a_low) else 0.0

        return cls.evaluate_matrix(
            matrix=matrix,
            dataset_id=dataset_id,
            symbol=symbol,
            timeframe=timeframe,
            alpha=alpha,
            total_days=total_days,
            missing_counts=missing_counts,
        )


class H5Result(BaseModel):
    """Immutable statistical evaluation result for Hypothesis H5 (Post-Breakout Efficiency Ratio — PBER)."""

    model_config = ConfigDict(frozen=True)

    hypothesis_id: str = Field(default="H5")
    dataset_id: str = Field(min_length=1)
    symbol: str = Field(min_length=1)
    timeframe: str = Field(min_length=1)
    metric_name: str = Field(default="PBER")
    status: StatisticalResultStatus
    total_trading_days: int = Field(ge=0)
    matched_days_count: int = Field(ge=0)
    excluded_days_count: int = Field(ge=0)
    missing_session_counts: dict[str, int]
    omnibus_statistic: float = Field(description="Wilcoxon Signed-Rank W statistic for London vs NY delta PBER")
    omnibus_p_value: float = Field(ge=0.0, le=1.0, description="Paired Wilcoxon two-sided p-value")
    alpha: float = Field(default=0.01, description="Family A significance threshold")
    omnibus_significant: bool = Field(description="True if omnibus_p_value < alpha")
    rank_biserial_correlation: float = Field(description="Rank-biserial correlation effect size r_rb [-1.0, 1.0]")
    bca_result: BCaResult | None = Field(default=None, description="95% BCa confidence interval for mean delta PBER")
    secondary_mann_whitney_statistic: float | None = Field(default=None, description="Secondary unpaired Mann-Whitney U statistic")
    secondary_mann_whitney_p_value: float | None = Field(default=None, description="Secondary unpaired Mann-Whitney U p-value")
    secondary_adjusted_p_value: float | None = Field(default=None, description="Family C BH/FDR adjusted p-value")
    session_mean_pber: dict[str, float] = Field(description="Mean PBER for London and New York")
    session_median_pber: dict[str, float] = Field(description="Median PBER for London and New York")

    def to_dict(self) -> dict[str, Any]:
        """Serialize result to dictionary."""
        return self.model_dump()


def compute_session_pber(
    session: SessionObservation,
    asian_high: float,
    asian_low: float,
    session_bars: list[dict[str, Any]] | None = None,
    next_session_first_breakout_ts: datetime | None = None,
) -> PBERObservation:
    """Compute post-breakout efficiency ratio (PBER) for a single session.

    Asian session (00:00-08:00 UTC) ALWAYS returns breakout_occurred = False (Asian bars cannot break Asian range).
    """
    range_width = max(0.0, asian_high - asian_low)

    if session.session_type == SessionType.ASIAN or range_width <= 0.0 or not session.is_present:
        return PBERObservation(
            trading_date=session.trading_date,
            session_type=session.session_type,
            breakout_occurred=False,
            asian_high=asian_high,
            asian_low=asian_low,
            asian_range_width=range_width,
        )

    if not session_bars:
        upside = session.close_price > asian_high
        downside = session.close_price < asian_low
        if not (upside or downside):
            return PBERObservation(
                trading_date=session.trading_date,
                session_type=session.session_type,
                breakout_occurred=False,
                asian_high=asian_high,
                asian_low=asian_low,
                asian_range_width=range_width,
            )

        side = "UPSIDE" if upside else "DOWNSIDE"
        mfe = (session.high_price - asian_high) if upside else (asian_low - session.low_price)
        mae = (session.open_price - session.low_price) if upside else (session.high_price - session.open_price)
        mfe_val = max(0.0, float(mfe))
        mae_val = max(0.0, float(mae))
        pber_val = round(float(mfe_val / range_width), 6) if range_width > 0 else 0.0

        return PBERObservation(
            trading_date=session.trading_date,
            session_type=session.session_type,
            breakout_occurred=True,
            breakout_timestamp=session.start_time,
            breakout_side=side,
            asian_high=asian_high,
            asian_low=asian_low,
            asian_range_width=range_width,
            breakout_price=session.open_price,
            pber=pber_val,
            mfe=mfe_val,
            mae=mae_val,
        )

    breakout_bar_idx = -1
    breakout_side = None
    breakout_ts = None
    breakout_price = None

    for i, bar in enumerate(session_bars):
        c_price = float(bar["close"])
        h_price = float(bar["high"])
        l_price = float(bar["low"])

        double_breach = (h_price > asian_high) and (l_price < asian_low)
        closing_upside = c_price > asian_high
        closing_downside = c_price < asian_low

        if double_breach and not (closing_upside or closing_downside):
            dist_high = abs(h_price - asian_high)
            dist_low = abs(asian_low - l_price)
            if dist_high > dist_low:
                closing_upside = True
            elif dist_low > dist_high:
                closing_downside = True
            else:
                continue

        if closing_upside and not closing_downside:
            breakout_bar_idx = i
            breakout_side = "UPSIDE"
            breakout_ts = bar["timestamp"]
            breakout_price = c_price
            break
        elif closing_downside and not closing_upside:
            breakout_bar_idx = i
            breakout_side = "DOWNSIDE"
            breakout_ts = bar["timestamp"]
            breakout_price = c_price
            break

    if breakout_bar_idx < 0 or breakout_side is None or breakout_ts is None or breakout_price is None:
        return PBERObservation(
            trading_date=session.trading_date,
            session_type=session.session_type,
            breakout_occurred=False,
            asian_high=asian_high,
            asian_low=asian_low,
            asian_range_width=range_width,
        )

    end_window_ts = breakout_ts + timedelta(seconds=7200)
    is_censored = False
    censoring_reason = None

    if (
        session.session_type == SessionType.LONDON
        and breakout_ts.hour >= 15
        and next_session_first_breakout_ts is not None
        and next_session_first_breakout_ts
        >= datetime(breakout_ts.year, breakout_ts.month, breakout_ts.day, 16, 0, tzinfo=breakout_ts.tzinfo)
    ):
        censor_boundary = datetime(
            breakout_ts.year, breakout_ts.month, breakout_ts.day, 16, 0, tzinfo=breakout_ts.tzinfo
        )
        if end_window_ts > censor_boundary:
            end_window_ts = censor_boundary
            is_censored = True
            censoring_reason = "Late London breakout 2h horizon censored at NY session start (16:00 UTC)."

    horizon_bars = [
        b for b in session_bars[breakout_bar_idx:]
        if b["timestamp"] <= end_window_ts
    ]

    if not horizon_bars:
        return PBERObservation(
            trading_date=session.trading_date,
            session_type=session.session_type,
            breakout_occurred=True,
            breakout_timestamp=breakout_ts,
            breakout_side=breakout_side,
            asian_high=asian_high,
            asian_low=asian_low,
            asian_range_width=range_width,
            breakout_price=breakout_price,
            is_unavailable=True,
            censoring_reason="Horizon bars unavailable.",
        )

    max_high = max(float(b["high"]) for b in horizon_bars)
    min_low = min(float(b["low"]) for b in horizon_bars)

    if breakout_side == "UPSIDE":
        cleared = max(0.0, max_high - asian_high)
        mfe = max(0.0, max_high - breakout_price)
        mae = max(0.0, breakout_price - min_low)
    else:
        cleared = max(0.0, asian_low - min_low)
        mfe = max(0.0, breakout_price - min_low)
        mae = max(0.0, max_high - breakout_price)

    pber_val = round(float(cleared / range_width), 6) if range_width > 0 else 0.0

    return PBERObservation(
        trading_date=session.trading_date,
        session_type=session.session_type,
        breakout_occurred=True,
        breakout_timestamp=breakout_ts,
        breakout_side=breakout_side,
        asian_high=asian_high,
        asian_low=asian_low,
        asian_range_width=range_width,
        breakout_price=breakout_price,
        pber=pber_val,
        mfe=round(float(mfe), 6),
        mae=round(float(mae), 6),
        is_censored=is_censored,
        is_unavailable=False,
        censoring_reason=censoring_reason,
    )


class H5Engine:
    """Statistical evaluation engine for Hypothesis H5 (Post-Breakout Efficiency Ratio - PBER).

    Evaluates whether post-breakout efficiency differs significantly between London and New York sessions
    on trading days where BOTH sessions experience Asian range breakouts (Day-Paired Wilcoxon Signed-Rank Test).
    Also reports secondary unpaired Mann-Whitney U test across all qualifying London and NY breakouts.
    """

    @classmethod
    def evaluate_observations(
        cls,
        london_obs: list[PBERObservation],
        ny_obs: list[PBERObservation],
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
        alpha: float = 0.01,
        random_seed: int = 42,
    ) -> H5Result:
        """Evaluate Hypothesis H5 across London and New York PBER observation lists."""
        total_days = max(len(london_obs), len(ny_obs))
        missing_counts = {"Asian": 0, "London": 0, "New York": 0}

        london_by_date = {
            o.trading_date: o for o in london_obs
            if o.breakout_occurred and o.pber is not None and not o.is_unavailable
        }
        ny_by_date = {
            o.trading_date: o for o in ny_obs
            if o.breakout_occurred and o.pber is not None and not o.is_unavailable
        }

        matched_dates = sorted(set(london_by_date.keys()) & set(ny_by_date.keys()))
        matched_count = len(matched_dates)

        all_london_pber = np.array([o.pber for o in london_by_date.values() if o.pber is not None], dtype=np.float64)
        all_ny_pber = np.array([o.pber for o in ny_by_date.values() if o.pber is not None], dtype=np.float64)

        if matched_count < 2:
            sess_means = {
                "London": float(np.mean(all_london_pber)) if len(all_london_pber) > 0 else 0.0,
                "New York": float(np.mean(all_ny_pber)) if len(all_ny_pber) > 0 else 0.0,
            }
            sess_medians = {
                "London": float(np.median(all_london_pber)) if len(all_london_pber) > 0 else 0.0,
                "New York": float(np.median(all_ny_pber)) if len(all_ny_pber) > 0 else 0.0,
            }
            return H5Result(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                status=StatisticalResultStatus.INSUFFICIENT_DATA,
                total_trading_days=total_days,
                matched_days_count=matched_count,
                excluded_days_count=total_days - matched_count,
                missing_session_counts=missing_counts,
                omnibus_statistic=0.0,
                omnibus_p_value=1.0,
                alpha=alpha,
                omnibus_significant=False,
                rank_biserial_correlation=0.0,
                bca_result=BCaResult(status="DEGENERATE", message="Matched days count < 2"),
                session_mean_pber=sess_means,
                session_median_pber=sess_medians,
            )

        lon_matched = np.array([london_by_date[d].pber for d in matched_dates], dtype=np.float64)
        ny_matched = np.array([ny_by_date[d].pber for d in matched_dates], dtype=np.float64)

        w_res = paired_wilcoxon_test(lon_matched, ny_matched)

        diffs = lon_matched - ny_matched
        non_zero = diffs[diffs != 0]
        if len(non_zero) > 0:
            abs_diffs = np.abs(non_zero)
            order = np.argsort(abs_diffs)
            ranks = np.zeros_like(abs_diffs)
            ranks[order] = np.arange(1, len(abs_diffs) + 1, dtype=np.float64)
            w_pos = float(np.sum(ranks[non_zero > 0]))
            w_neg = float(np.sum(ranks[non_zero < 0]))
            total_rank = w_pos + w_neg
            r_rb = float((w_pos - w_neg) / total_rank) if total_rank > 0 else 0.0
        else:
            r_rb = 0.0

        def delta_stat(x: np.ndarray) -> float:
            return float(np.mean(x[:, 0] - x[:, 1]))

        paired_matrix = np.column_stack([lon_matched, ny_matched])
        bca_res = TradingDayBlockBootstrap.compute_bca_ci(
            data=paired_matrix,
            statistic_fn=delta_stat,
            iterations=2000,
            random_seed=random_seed,
            confidence=0.95,
        )

        sec_stat = None
        sec_p = None
        sec_adj_p = None

        if len(all_london_pber) >= 2 and len(all_ny_pber) >= 2:
            try:
                from scipy.stats import mannwhitneyu
                mw_res = mannwhitneyu(all_london_pber, all_ny_pber, alternative="two-sided")
                sec_stat = float(mw_res.statistic)
                sec_p = float(mw_res.pvalue)
                sec_adj_p = float(min(1.0, sec_p))
            except Exception:
                pass

        sess_means = {
            "London": float(np.mean(lon_matched)),
            "New York": float(np.mean(ny_matched)),
        }
        sess_medians = {
            "London": float(np.median(lon_matched)),
            "New York": float(np.median(ny_matched)),
        }

        omnibus_sig = bool(w_res.p_value < alpha)

        return H5Result(
            dataset_id=dataset_id,
            symbol=symbol,
            timeframe=timeframe,
            status=StatisticalResultStatus.VALID,
            total_trading_days=total_days,
            matched_days_count=matched_count,
            excluded_days_count=total_days - matched_count,
            missing_session_counts=missing_counts,
            omnibus_statistic=w_res.statistic,
            omnibus_p_value=w_res.p_value,
            alpha=alpha,
            omnibus_significant=omnibus_sig,
            rank_biserial_correlation=round(r_rb, 6),
            bca_result=bca_res,
            secondary_mann_whitney_statistic=sec_stat,
            secondary_mann_whitney_p_value=sec_p,
            secondary_adjusted_p_value=sec_adj_p,
            session_mean_pber=sess_means,
            session_median_pber=sess_medians,
        )


class R001CategoricalMCValidator:
    """Phase 3 Methodological Monte Carlo Validation Engine for Categorical Machinery ($MC_1$ - $MC_5$)."""

    @classmethod
    def permute_session_labels(
        cls, matrix: np.ndarray, rng: np.random.Generator, hypothesis_name: str = "H3"
    ) -> np.ndarray:
        """Execute block-preserving session label permutation ($MC_3$).

        For H3: Shuffles all 3 columns independently WITHIN each trading day row i.
        For H4: Holds Asian column (col 0) strictly at 0.0, and shuffles only between
                the evaluative sessions (London col 1 and NY col 2) within each row i.
        """
        n, k = matrix.shape
        permuted = matrix.copy()
        if hypothesis_name.upper() == "H4":
            permuted[:, 0] = 0.0
            for i in range(n):
                eval_slice = permuted[i, 1:]
                rng.shuffle(eval_slice)
                permuted[i, 1:] = eval_slice
        else:
            for i in range(n):
                rng.shuffle(permuted[i])
        return permuted

    @classmethod
    def run_null_validation(
        cls,
        hypothesis_name: str = "H3",
        sample_size_n: int = 100,
        simulation_count: int = 500,
        null_prob: float = 0.40,
        alpha: float = 0.05,
        random_seed: int = 42,
        tolerance: float = 0.03,
    ) -> R001CategoricalMCResult:
        """Execute MC-1 Null Distribution Validation under H0."""
        import time
        start_t = time.perf_counter()

        rng = np.random.default_rng(random_seed)
        valid_count = 0
        invalid_count = 0
        rejection_count = 0
        statistics: list[float] = []
        p_values: list[float] = []

        is_h4 = hypothesis_name.upper() == "H4"
        probs = [0.0, null_prob, null_prob] if is_h4 else [null_prob, null_prob, null_prob]

        for _ in range(simulation_count):
            if is_h4:
                matrix = np.zeros((sample_size_n, 3), dtype=np.float64)
                matrix[:, 1] = (rng.random(sample_size_n) < null_prob).astype(np.float64)
                matrix[:, 2] = (rng.random(sample_size_n) < null_prob).astype(np.float64)
                try:
                    h4_res = H4Engine.evaluate_matrix(matrix, alpha=alpha)
                    valid_count += 1
                    statistics.append(h4_res.omnibus_statistic)
                    p_values.append(h4_res.omnibus_p_value)
                    if h4_res.omnibus_p_value < alpha:
                        rejection_count += 1
                except Exception:
                    invalid_count += 1
            else:
                matrix = (rng.random((sample_size_n, 3)) < null_prob).astype(np.float64)
                try:
                    q_res = cochran_q_test(matrix)
                    valid_count += 1
                    statistics.append(q_res.statistic)
                    p_values.append(q_res.p_value)
                    if q_res.p_value < alpha:
                        rejection_count += 1
                except Exception:
                    invalid_count += 1

        elapsed = time.perf_counter() - start_t
        emp_rate = float(rejection_count / valid_count) if valid_count > 0 else 0.0
        mean_stat = float(np.mean(statistics)) if statistics else 0.0
        median_p = float(np.median(p_values)) if p_values else 1.0

        diff = abs(emp_rate - alpha)
        status = "PASS" if diff <= tolerance and valid_count == simulation_count else "FAIL"
        fail_reason = None
        if status != "PASS":
            fail_reason = f"Empirical rejection rate ({emp_rate:.4f}) outside expected alpha ({alpha}) +/- tolerance ({tolerance})"

        return R001CategoricalMCResult(
            validation_id=f"MC_NULL_{hypothesis_name}_{random_seed}",
            hypothesis_name=hypothesis_name,
            random_seed=random_seed,
            simulation_count=simulation_count,
            sample_size_n=sample_size_n,
            null_probabilities=probs,
            valid_simulations=valid_count,
            invalid_simulations=invalid_count,
            rejection_count=rejection_count,
            empirical_rejection_rate=emp_rate,
            expected_alpha=alpha,
            tolerance=tolerance,
            mean_statistic=mean_stat,
            median_p_value=median_p,
            runtime_seconds=round(elapsed, 4),
            status=status,
            failure_reason=fail_reason,
        )

    @classmethod
    def run_known_effect_validation(
        cls,
        hypothesis_name: str = "H3",
        sample_size_n: int = 100,
        simulation_count: int = 500,
        probs: list[float] | None = None,
        alpha: float = 0.05,
        random_seed: int = 42,
        min_power: float = 0.70,
    ) -> R001CategoricalMCResult:
        """Execute MC-2 Known-Effect / Power Validation under H1."""
        import time
        start_t = time.perf_counter()

        is_h4 = hypothesis_name.upper() == "H4"
        if probs is None:
            probs = [0.0, 0.20, 0.60] if is_h4 else [0.20, 0.50, 0.60]

        rng = np.random.default_rng(random_seed)
        valid_count = 0
        invalid_count = 0
        rejection_count = 0
        statistics: list[float] = []
        p_values: list[float] = []

        for _ in range(simulation_count):
            if is_h4:
                matrix = np.zeros((sample_size_n, 3), dtype=np.float64)
                matrix[:, 1] = (rng.random(sample_size_n) < probs[1]).astype(np.float64)
                matrix[:, 2] = (rng.random(sample_size_n) < probs[2]).astype(np.float64)
                try:
                    h4_res = H4Engine.evaluate_matrix(matrix, alpha=alpha)
                    valid_count += 1
                    statistics.append(h4_res.omnibus_statistic)
                    p_values.append(h4_res.omnibus_p_value)
                    if h4_res.omnibus_p_value < alpha:
                        rejection_count += 1
                except Exception:
                    invalid_count += 1
            else:
                matrix = (rng.random((sample_size_n, 3)) < probs).astype(np.float64)
                try:
                    q_res = cochran_q_test(matrix)
                    valid_count += 1
                    statistics.append(q_res.statistic)
                    p_values.append(q_res.p_value)
                    if q_res.p_value < alpha:
                        rejection_count += 1
                except Exception:
                    invalid_count += 1

        elapsed = time.perf_counter() - start_t
        emp_rate = float(rejection_count / valid_count) if valid_count > 0 else 0.0
        mean_stat = float(np.mean(statistics)) if statistics else 0.0
        median_p = float(np.median(p_values)) if p_values else 1.0

        status = "PASS" if emp_rate >= min_power and valid_count == simulation_count else "FAIL"
        fail_reason = None
        if status != "PASS":
            fail_reason = f"Empirical statistical power ({emp_rate:.4f}) below minimum required ({min_power})"

        return R001CategoricalMCResult(
            validation_id=f"MC_POWER_{hypothesis_name}_{random_seed}",
            hypothesis_name=hypothesis_name,
            random_seed=random_seed,
            simulation_count=simulation_count,
            sample_size_n=sample_size_n,
            null_probabilities=probs,
            valid_simulations=valid_count,
            invalid_simulations=invalid_count,
            rejection_count=rejection_count,
            empirical_rejection_rate=emp_rate,
            expected_alpha=alpha,
            tolerance=min_power,
            mean_statistic=mean_stat,
            median_p_value=median_p,
            runtime_seconds=round(elapsed, 4),
            status=status,
            failure_reason=fail_reason,
        )


class DatasetCoverageAudit(BaseModel):
    """Immutable result container for single dataset coverage preflight audit."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str
    symbol: str
    timeframe: str
    total_trading_days: int
    matched_trading_days: int
    partial_trading_days: int
    missing_trading_days: int
    missing_session_counts: dict[str, int]
    full_coverage_trading_days: int


class R001PreflightAuditor:
    """Non-inferential preflight auditor inspecting dataset coverage across R001 dataset matrix."""

    def __init__(self, data_contract: R001DataContract | None = None) -> None:
        self.contract = data_contract or R001DataContract()

    def audit_dataset(self, dataset_id: str) -> DatasetCoverageAudit:
        """Execute non-inferential preflight coverage audit for a single dataset."""
        ref, table = self.contract.load_and_verify(dataset_id)
        blocks = SessionBuilder.build_blocks_from_table(
            table=table, dataset_id=ref.dataset_id, symbol=ref.symbol, timeframe=ref.timeframe
        )

        total_days = len(blocks)
        matched_days = sum(1 for b in blocks if b.has_all_sessions)
        partial_days = sum(1 for b in blocks if b.is_partial)
        missing_days = sum(1 for b in blocks if b.is_missing)
        full_cov_days = sum(1 for b in blocks if b.has_full_coverage)

        missing_counts = {"Asian": 0, "London": 0, "New York": 0}
        for b in blocks:
            if b.asian is None or not b.asian.is_present:
                missing_counts["Asian"] += 1
            if b.london is None or not b.london.is_present:
                missing_counts["London"] += 1
            if b.new_york is None or not b.new_york.is_present:
                missing_counts["New York"] += 1

        return DatasetCoverageAudit(
            dataset_id=ref.dataset_id,
            symbol=ref.symbol,
            timeframe=ref.timeframe,
            total_trading_days=total_days,
            matched_trading_days=matched_days,
            partial_trading_days=partial_days,
            missing_trading_days=missing_days,
            missing_session_counts=missing_counts,
            full_coverage_trading_days=full_cov_days,
        )

    def audit_all_eligible(self) -> list[DatasetCoverageAudit]:
        """Audit all eligible intraday datasets registered in dataset registry."""
        all_ds = self.contract.service.registry.list_datasets()
        eligible_ds = [
            ds for ds in all_ds if ds.timeframe.lower() not in ("1d", "d1")
        ]
        # Sort deterministically by dataset_id
        eligible_ds.sort(key=lambda x: x.dataset_id)
        results: list[DatasetCoverageAudit] = []
        for ds in eligible_ds:
            results.append(self.audit_dataset(ds.dataset_id))
        return results
