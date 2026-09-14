"""Domain Models for ATHENA R002 — Intraday Session Volatility Hierarchy Research Program.

Provides immutable, strongly typed Pydantic models and enums representing
session triplets, pairwise contrast tests, BCa bootstrap estimates,
hierarchy classifications, and 4-gate robustness evaluations.
"""

from datetime import date
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ContrastType(StrEnum):
    """Pairwise session contrast types."""

    LONDON_ASIAN = "london_asian"
    NY_ASIAN = "ny_asian"
    LONDON_NY = "london_ny"


class AlternativeType(StrEnum):
    """Wilcoxon test alternative hypothesis directionality."""

    GREATER = "greater"
    TWO_SIDED = "two-sided"


class HierarchyPattern(StrEnum):
    """Descriptive hierarchy classification patterns."""

    LONDON_DOMINANT = "london_dominant"
    NY_DOMINANT = "ny_dominant"
    DUAL_PEAK_PARITY = "dual_peak_parity"
    SINGLE_SESSION_DOMINANT = "single_session_dominant"
    NO_HIERARCHY = "no_hierarchy"


class TestStatus(StrEnum):
    """Statistical test execution and sufficiency status."""

    __test__ = False

    SUCCESS = "SUCCESS"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    DEGENERATE = "DEGENERATE"
    ERROR = "ERROR"


class GateStatus(StrEnum):
    """Robustness gate status."""

    PASS = "PASS"
    FAIL = "FAIL"
    NOT_EVALUABLE = "NOT_EVALUABLE"


class BootstrapStatus(StrEnum):
    """Bootstrap estimation status."""

    VALID = "VALID"
    DEGENERATE = "DEGENERATE"
    NOT_AVAILABLE = "NOT_AVAILABLE"


class SessionTriplet(BaseModel):
    """Immutable daily session normalized range triplet D_i = <Asian, London, NY>."""

    model_config = ConfigDict(frozen=True)

    trading_date: date = Field(description="UTC calendar trading date")
    asian_nsr: float = Field(ge=0.0, description="Normalized Session Range for Asian session")
    london_nsr: float = Field(ge=0.0, description="Normalized Session Range for London session")
    ny_nsr: float = Field(ge=0.0, description="Normalized Session Range for New York session")


class WilcoxonContrastResult(BaseModel):
    """Result of a paired Wilcoxon signed-rank test on a within-day contrast."""

    model_config = ConfigDict(frozen=True)

    contrast: ContrastType = Field(description="Pairwise contrast type")
    alternative: AlternativeType = Field(description="One-sided or two-sided alternative")
    statistic: float = Field(description="Wilcoxon rank-sum test statistic (W+)")
    p_value_raw: float = Field(description="Raw unadjusted p-value")
    p_value_adj: float = Field(description="Holm-Bonferroni FWER adjusted p-value")
    rank_biserial_r: float = Field(description="Rank-biserial correlation r_rb in [-1.0, +1.0]")
    median_diff: float = Field(description="Median paired difference delta = SessionA - SessionB")
    median_ratio: float | None = Field(default=None, description="Median ratio SessionA / SessionB")
    num_pairs: int = Field(ge=0, description="Total number of valid matched pairs (N)")
    effective_pairs: int = Field(ge=0, description="Number of non-zero pairs (N_r)")
    zero_diff_count: int = Field(ge=0, description="Number of zero-difference pairs dropped")
    status: TestStatus = Field(description="Test status")
    message: str = Field(default="", description="Diagnostic details or error message")


class BCaConfidenceInterval(BaseModel):
    """BCa (Bias-Corrected and Accelerated) Bootstrap Confidence Interval."""

    model_config = ConfigDict(frozen=True)

    lower: float | None = Field(default=None, description="Lower confidence limit")
    upper: float | None = Field(default=None, description="Upper confidence limit")
    point_estimate: float = Field(description="Point estimate of the target metric")
    confidence_level: float = Field(default=0.95, description="Nominal confidence level")
    iterations: int = Field(default=2000, description="Number of bootstrap iterations")
    status: BootstrapStatus = Field(default=BootstrapStatus.VALID, description="Bootstrap convergence status")
    message: str = Field(default="", description="Diagnostic details if degenerate")
    bias_correction_z0: float | None = Field(default=None, description="BCa bias correction parameter z0")
    acceleration_a: float | None = Field(default=None, description="BCa acceleration parameter a")


class PercentileConfidenceInterval(BaseModel):
    """Percentile bootstrap confidence interval used strictly as an auxiliary diagnostic."""

    model_config = ConfigDict(frozen=True)

    lower: float = Field(description="Lower percentile limit")
    upper: float = Field(description="Upper percentile limit")
    point_estimate: float = Field(description="Point estimate")
    confidence_level: float = Field(default=0.95, description="Confidence level")
    is_auxiliary_diagnostic: bool = Field(default=True, description="Strict diagnostic indicator")


class DatasetAnalysisResult(BaseModel):
    """Complete statistical analysis result for an individual dataset."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str = Field(description="Canonical dataset identifier")
    symbol: str = Field(description="Asset symbol (e.g. XAUUSD, EURUSD)")
    timeframe: str = Field(description="Timeframe resolution (e.g. 1m, 5m, 1h)")
    is_confirmatory: bool = Field(description="True if in primary confirmatory family, False if secondary (4H)")
    num_raw_days: int = Field(ge=0, description="Total trading days in raw data")
    num_eligible_days: int = Field(ge=0, description="Number of valid trading days meeting 80% completeness")
    dropped_days_count: int = Field(ge=0, description="Number of days dropped by 80% completeness rule")
    contrasts: dict[str, WilcoxonContrastResult] = Field(description="Map of contrast name to Wilcoxon result")
    bca_cis: dict[str, BCaConfidenceInterval] = Field(description="Map of contrast name to BCa CI of r_rb")
    percentile_cis: dict[str, PercentileConfidenceInterval] = Field(
        description="Map of contrast name to diagnostic percentile CI"
    )
    hierarchy_pattern: HierarchyPattern = Field(description="Classified hierarchy pattern")
    hierarchy_interpretation: str = Field(description="Descriptive interpretation of collective results")


class Gate1Result(BaseModel):
    """Robustness Gate 1: Cross-Asset Symbol Generalization Concordance."""

    model_config = ConfigDict(frozen=True)

    status: GateStatus = Field(description="Gate 1 status (PASS, FAIL, NOT_EVALUABLE)")
    symbol_concordance: dict[str, bool | None] = Field(description="Concordance status per symbol")
    concordant_symbol_count: int = Field(ge=0, description="Number of concordant symbols")
    evaluable_symbol_count: int = Field(ge=0, description="Number of evaluable symbols")
    details: str = Field(description="Detailed gate report")


class Gate2Result(BaseModel):
    """Robustness Gate 2: Multi-Resolution Timeframe Stability."""

    model_config = ConfigDict(frozen=True)

    status: GateStatus = Field(description="Gate 2 status (PASS, FAIL, NOT_EVALUABLE)")
    timeframe_stability_by_symbol: dict[str, float | None] = Field(
        description="Concordance percentage per symbol across its native timeframes"
    )
    details: str = Field(description="Detailed gate report")


class Gate3Result(BaseModel):
    """Robustness Gate 3: 50/50 Chronological Temporal Split Stability."""

    model_config = ConfigDict(frozen=True)

    status: GateStatus = Field(description="Gate 3 status (PASS, FAIL, NOT_EVALUABLE)")
    era1_summary: dict[str, Any] = Field(default_factory=dict, description="Era 1 test summary")
    era2_summary: dict[str, Any] = Field(default_factory=dict, description="Era 2 test summary")
    details: str = Field(description="Detailed gate report")


class Gate4Result(BaseModel):
    """Robustness Gate 4: Macro Volatility Regime Invariance (Lag-1 ATR Terciles)."""

    model_config = ConfigDict(frozen=True)

    status: GateStatus = Field(description="Gate 4 status (PASS, FAIL, NOT_EVALUABLE)")
    tercile_summaries: dict[str, Any] = Field(default_factory=dict, description="Tercile test summaries")
    details: str = Field(description="Detailed gate report")


class R002StudyResult(BaseModel):
    """Comprehensive, immutable result container for ATHENA R002 empirical study."""

    model_config = ConfigDict(frozen=True)

    study_id: str = Field(default="R002", description="Research program identifier")
    ratified_commit: str = Field(description="Git commit hash of ratified methodology")
    timestamp_utc: str = Field(description="Execution timestamp in ISO-8601 UTC")
    confirmatory_datasets_count: int = Field(default=11, description="Number of primary confirmatory datasets")
    secondary_datasets_count: int = Field(default=3, description="Number of secondary 4H datasets")
    total_confirmatory_tests: int = Field(default=33, description="Total confirmatory tests (11 * 3)")
    fwer_alpha: float = Field(default=0.01, description="Holm-Bonferroni FWER significance level")
    dataset_results: dict[str, DatasetAnalysisResult] = Field(description="Map of dataset ID to analysis result")
    gate1: Gate1Result = Field(description="Gate 1 result")
    gate2: Gate2Result = Field(description="Gate 2 result")
    gate3: Gate3Result = Field(description="Gate 3 result")
    gate4: Gate4Result = Field(description="Gate 4 result")
    scientific_firewall_confirmed: bool = Field(
        default=True, description="Certification that zero trading claims are present"
    )
