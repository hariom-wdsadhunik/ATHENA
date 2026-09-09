"""Hypothesis Evaluation Engines for ATHENA R001 — Market Session Structure Research Program.

Implements non-parametric statistical evaluation for:
  - H1: Session Volatility Differentiation (Realized Volatility / Normalized Session Range)
  - H2: Intraday Directional Persistence (Session Directional Efficiency Ratio - SDER)

Also provides R001PreflightAuditor for Dry Run B non-inferential dataset coverage audits.
"""

from datetime import date
from enum import StrEnum

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from athena.research.r001.data_contract import R001DataContract
from athena.research.r001.models import (
    SessionObservation,
    SessionType,
    TradingDayBlock,
)
from athena.research.r001.session_builder import SessionBuilder
from athena.research.r001.stats import (
    friedman_test,
    holm_bonferroni_adjust,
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
        use_realized_vol: bool = False,
        session_rv_map: dict[tuple[date, SessionType], float] | None = None,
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
                metric_name="RealizedVolatility" if use_realized_vol else "NormalizedSessionRange",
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
            if use_realized_vol and session_rv_map:
                v_asian = session_rv_map.get((block.trading_date, SessionType.ASIAN), compute_session_volatility(block.asian))
                v_london = session_rv_map.get((block.trading_date, SessionType.LONDON), compute_session_volatility(block.london))
                v_ny = session_rv_map.get((block.trading_date, SessionType.NEW_YORK), compute_session_volatility(block.new_york))
            else:
                v_asian = compute_session_volatility(block.asian)
                v_london = compute_session_volatility(block.london)
                v_ny = compute_session_volatility(block.new_york)

            matrix[i, 0] = v_asian
            matrix[i, 1] = v_london
            matrix[i, 2] = v_ny

        # Run Friedman omnibus test
        try:
            friedman_res = friedman_test(matrix)
        except Exception:
            return H1Result(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                metric_name="RealizedVolatility" if use_realized_vol else "NormalizedSessionRange",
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
            metric_name="RealizedVolatility" if use_realized_vol else "NormalizedSessionRange",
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
