"""Domain Models for ATHENA R001 — Market Session Structure Research Program.

Provides strongly typed immutable Pydantic models and exceptions for dataset references,
session observations, session windows, and trading-day block representations.

Maintains a strict architectural firewall between Data Availability/Coverage (Phase 1)
and Hypothesis-Specific Statistical Sufficiency (Phase 2+).
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

TIMEFRAME_STEP_SECONDS: dict[str, int] = {
    "1m": 60,
    "m1": 60,
    "5m": 300,
    "m5": 300,
    "15m": 900,
    "m15": 900,
    "30m": 1800,
    "m30": 1800,
    "1h": 3600,
    "h1": 3600,
    "60m": 3600,
    "4h": 14400,
    "h4": 14400,
    "240m": 14400,
    "1d": 86400,
    "d1": 86400,
}


def get_expected_session_bars(timeframe: str, session_duration_seconds: int = 28800) -> int:
    """Return theoretical nominal bar count for an 8-hour UTC analytical session window."""
    tf_clean = timeframe.lower().strip()
    step = TIMEFRAME_STEP_SECONDS.get(tf_clean, 60)
    return max(1, session_duration_seconds // step)


class R001Error(Exception):
    """Base exception for all R001 research program errors."""

    def __init__(self, message: str, context: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.context = context or {}


class R001DataValidationError(R001Error):
    """Raised when an R001 dataset contract check fails."""


class R001SessionBuilderError(R001Error):
    """Raised when UTC session partitioning or block building encounters invalid state."""


class SessionType(StrEnum):
    """Supported market session types for R001 research."""

    ASIAN = "Asian"
    LONDON = "London"
    NEW_YORK = "New York"


class SessionState(StrEnum):
    """Data availability state for a session observation."""

    PRESENT = "Present"
    MISSING = "Missing"


class DatasetReference(BaseModel):
    """Immutable reference contract establishing verified dataset identity and fingerprint."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str = Field(min_length=1, description="Sequential dataset identifier (e.g. DS_000001)")
    symbol: str = Field(min_length=1, description="Market symbol (e.g. EURUSD, XAUUSD)")
    timeframe: str = Field(min_length=1, description="Timeframe resolution (e.g. 1m)")
    sha256: str = Field(min_length=64, max_length=64, description="Cryptographic SHA-256 fingerprint")
    rows: int = Field(ge=0, description="Total number of market rows")
    start_timestamp: str = Field(min_length=1, description="ISO-8601 UTC start timestamp")
    end_timestamp: str = Field(min_length=1, description="ISO-8601 UTC end timestamp")

    def to_dict(self) -> dict[str, Any]:
        """Serialize dataset reference to dictionary."""
        return self.model_dump()


class SessionWindow(BaseModel):
    """Immutable representation of a session time window and summary metrics."""

    model_config = ConfigDict(frozen=True)

    session_type: SessionType = Field(description="Session classification")
    start_time: datetime = Field(description="UTC session start timestamp")
    end_time: datetime = Field(description="UTC session end timestamp")
    bars_count: int = Field(ge=0, description="Number of bars inside window")
    open_price: float = Field(description="Session opening price")
    high_price: float = Field(description="Session highest price")
    low_price: float = Field(description="Session lowest price")
    close_price: float = Field(description="Session closing price")


class SessionObservation(BaseModel):
    """Canonical data model for a single session observation within a trading day.

    Represents data availability and physical bar coverage.
    Does NOT impose hypothesis-specific sample size threshold rules.
    """

    model_config = ConfigDict(frozen=True)

    trading_date: date = Field(description="UTC calendar trading date")
    session_type: SessionType = Field(description="Session classification")
    dataset_id: str = Field(min_length=1, description="Origin dataset identifier")
    symbol: str = Field(min_length=1, description="Market symbol")
    timeframe: str = Field(min_length=1, description="Timeframe resolution")
    bars_count: int = Field(ge=0, description="Number of bars inside session")
    start_time: datetime = Field(description="UTC start timestamp")
    end_time: datetime = Field(description="UTC end timestamp")
    open_price: float = Field(description="Session opening price")
    high_price: float = Field(description="Session highest price")
    low_price: float = Field(description="Session lowest price")
    close_price: float = Field(description="Session closing price")

    @property
    def expected_bars(self) -> int:
        """Nominal expected bar count for this session window based on timeframe."""
        return get_expected_session_bars(self.timeframe)

    @property
    def coverage_ratio(self) -> float:
        """Ratio of observed bars to nominal expected bars [0.0, 1.0+]."""
        return min(1.0, round(float(self.bars_count / max(1, self.expected_bars)), 4))

    @property
    def state(self) -> SessionState:
        """Return PRESENT if bars_count > 0, else MISSING."""
        return SessionState.PRESENT if self.bars_count > 0 else SessionState.MISSING

    @property
    def is_present(self) -> bool:
        """Return True if session has observed market bars."""
        return self.bars_count > 0

    @property
    def has_full_coverage(self) -> bool:
        """Return True if session observed bars meet or exceed nominal expected count."""
        return self.bars_count >= self.expected_bars

    @property
    def has_partial_coverage(self) -> bool:
        """Return True if session is present but has fewer bars than nominal expected count."""
        return 0 < self.bars_count < self.expected_bars


class TradingDayBlock(BaseModel):
    """Immutable representation of a full UTC calendar trading day D_i.

    Tracks data availability across Asian, London, and New York sessions.
    Answers: 'Which sessions and observations exist for this UTC trading day?'
    Does NOT enforce hypothesis-specific statistical sufficiency.
    """

    model_config = ConfigDict(frozen=True)

    trading_date: date = Field(description="UTC calendar date for trading day D_i")
    asian: SessionObservation | None = Field(default=None, description="Asian session observation")
    london: SessionObservation | None = Field(default=None, description="London session observation")
    new_york: SessionObservation | None = Field(default=None, description="New York session observation")

    @property
    def has_all_sessions(self) -> bool:
        """Return True if all 3 sessions exist and have observed data."""
        return (
            self.asian is not None
            and self.asian.is_present
            and self.london is not None
            and self.london.is_present
            and self.new_york is not None
            and self.new_york.is_present
        )

    @property
    def has_full_coverage(self) -> bool:
        """Return True if all 3 sessions have full nominal bar coverage for their timeframe."""
        return (
            self.has_all_sessions
            and self.asian is not None
            and self.asian.has_full_coverage
            and self.london is not None
            and self.london.has_full_coverage
            and self.new_york is not None
            and self.new_york.has_full_coverage
        )

    @property
    def is_complete(self) -> bool:
        """Data availability completeness: Return True if all 3 sessions are present."""
        return self.has_all_sessions

    @property
    def is_partial(self) -> bool:
        """Return True if at least one session is present, but not all 3 sessions are present."""
        has_any = (
            (self.asian is not None and self.asian.is_present)
            or (self.london is not None and self.london.is_present)
            or (self.new_york is not None and self.new_york.is_present)
        )
        return has_any and not self.has_all_sessions

    @property
    def is_missing(self) -> bool:
        """Return True if no sessions exist or no bars observed for this date."""
        return not (
            (self.asian is not None and self.asian.is_present)
            or (self.london is not None and self.london.is_present)
            or (self.new_york is not None and self.new_york.is_present)
        )


class R001CategoricalMCResult(BaseModel):
    """Immutable result container for Phase 3 Categorical Monte Carlo Methodological Validation ($MC_5$)."""

    model_config = ConfigDict(frozen=True)

    validation_id: str = Field(min_length=1, description="Unique validation identifier")
    hypothesis_name: str = Field(min_length=1, description="Target hypothesis name (H3 or H4)")
    random_seed: int = Field(description="RNG random seed for deterministic reproduction")
    simulation_count: int = Field(gt=0, description="Total number of Monte Carlo simulation iterations")
    sample_size_n: int = Field(gt=0, description="Number of trading days per simulation block")
    null_probabilities: list[float] = Field(description="Base probabilities per group [Asian, London, NY]")
    valid_simulations: int = Field(ge=0, description="Number of successfully executed simulation trials")
    invalid_simulations: int = Field(ge=0, description="Number of failed/degenerate simulation trials")
    rejection_count: int = Field(ge=0, description="Number of simulations where omnibus p < alpha")
    empirical_rejection_rate: float = Field(ge=0.0, le=1.0, description="Empirical rejection rate (power or alpha)")
    expected_alpha: float = Field(gt=0.0, lt=1.0, description="Configured alpha significance threshold")
    tolerance: float = Field(ge=0.0, description="Allowable margin of error around expected alpha")
    mean_statistic: float = Field(ge=0.0, description="Mean omnibus test statistic across simulations")
    median_p_value: float = Field(ge=0.0, le=1.0, description="Median omnibus p-value across simulations")
    runtime_seconds: float = Field(ge=0.0, description="Validation execution runtime in seconds")
    status: str = Field(description="Validation status ('PASS', 'FAIL', 'DEGENERATE')")
    failure_reason: str | None = Field(default=None, description="Detailed failure explanation if status != 'PASS'")

    def to_dict(self) -> dict[str, Any]:
        """Serialize validation result to dictionary."""
        return self.model_dump()


class PBERObservation(BaseModel):
    """Canonical observation model for a single session's post-breakout efficiency observation (H5).

    Preserves explicit distinction between valid numerical result, missing observation,
    censored observation, and boundary unavailable observation.
    """

    model_config = ConfigDict(frozen=True)

    trading_date: date = Field(description="UTC calendar date for trading day D_i")
    session_type: SessionType = Field(description="Session classification")
    breakout_occurred: bool = Field(description="True if a qualifying closing breakout occurred")
    breakout_timestamp: datetime | None = Field(default=None, description="UTC timestamp of first qualifying breakout bar")
    breakout_side: str | None = Field(default=None, description="Breakout direction: 'UPSIDE', 'DOWNSIDE', or None")
    asian_high: float = Field(description="Frozen Asian reference range high")
    asian_low: float = Field(description="Frozen Asian reference range low")
    asian_range_width: float = Field(ge=0.0, description="Asian reference range width (High - Low)")
    breakout_price: float | None = Field(default=None, description="Closing price of qualifying breakout bar")
    pber: float | None = Field(default=None, description="Post-Breakout Expansion Ratio over 2h horizon [0.0, 1.0+]")
    mfe: float | None = Field(default=None, description="Maximum Favorable Excursion over 2h horizon")
    mae: float | None = Field(default=None, description="Maximum Adverse Excursion over 2h horizon")
    is_censored: bool = Field(default=False, description="True if 2h horizon was censored (e.g. late London at 16:00 UTC)")
    is_unavailable: bool = Field(default=False, description="True if 2h horizon crossed dataset boundary or weekend gap")
    censoring_reason: str | None = Field(default=None, description="Description of censoring or unavailability reason")


class BCaResult(BaseModel):
    """Immutable result model for Bias-Corrected and Accelerated (BCa) bootstrap interval estimation."""

    model_config = ConfigDict(frozen=True)

    ci_lower: float | None = Field(default=None, description="Lower 95% BCa confidence interval bound")
    ci_upper: float | None = Field(default=None, description="Upper 95% BCa confidence interval bound")
    bias_z0: float | None = Field(default=None, description="Bias correction factor z_0")
    acceleration_a: float | None = Field(default=None, description="Jackknife acceleration factor a")
    iterations: int = Field(default=2000, description="Total bootstrap iterations executed")
    random_seed: int = Field(default=42, description="RNG random seed")
    status: str = Field(default="VALID", description="Status: 'VALID', 'DEGENERATE', 'UNAVAILABLE'")
    message: str | None = Field(default=None, description="Explanatory message for degenerate or unavailable states")


def get_git_revision_hash() -> str:
    """Return git commit hash of current repository working copy."""
    import subprocess

    try:
        rev = subprocess.check_output(["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL)
        return rev.decode("ascii").strip()
    except Exception:
        return "unknown"


class StatisticalResultStatus(StrEnum):
    """Execution status for hypothesis evaluation."""

    VALID = "Valid"
    INSUFFICIENT_DATA = "InsufficientData"
    DEGENERATE = "Degenerate"
    INVALID_INPUT = "InvalidInput"
    NOT_IMPLEMENTED_PENDING_METHOD_DECISION = "NotImplementedPendingMethodDecision"


class ProvenanceMetadata(BaseModel):
    """Immutable metadata container capturing system, dataset, and repository execution state."""

    model_config = ConfigDict(frozen=True)

    git_revision: str = Field(description="HEAD git commit hash")
    is_git_clean: bool = Field(description="True if git working copy has 0 uncommitted changes")
    registry_hash: str | None = Field(default=None, description="SHA-256 hash of dataset registry file")
    dataset_ids: list[str] = Field(default_factory=list, description="Verified dataset identifiers")
    dataset_hashes: dict[str, str] = Field(default_factory=dict, description="Verified raw dataset file SHA-256 hashes")
    dataset_paths: dict[str, str] = Field(default_factory=dict, description="Resolved dataset file paths")
    symbols: list[str] = Field(default_factory=list, description="Unique symbols in dataset scope")
    timeframes: list[str] = Field(default_factory=list, description="Unique timeframes in dataset scope")
    python_version: str = Field(description="Executable Python runtime version")
    platform_info: str = Field(description="Operating system and machine architecture")
    cpu_count: int = Field(ge=1, description="Logical CPU core count")
    dependencies: dict[str, str] = Field(default_factory=dict, description="Versions of core scientific libraries")
    r001_spec_version: str = Field(default="3.1.0", description="R001 specification version")
    r001_spec_hash: str = Field(default="", description="SHA-256 hash of frozen specification file")
    research_revision: str = Field(default="R001", description="Research program revision tag")
    execution_mode: str = Field(default="MODE_A", description="Execution mode: MODE_A or MODE_B")
    timestamp_utc: str = Field(description="ISO-8601 UTC timestamp of verification")
    verified_datasets_count: int = Field(ge=0, description="Number of verified raw data files")

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata to dictionary."""
        return self.model_dump()


class PrimaryHypothesisSummary(BaseModel):
    """Immutable summary model for a primary hypothesis test on a dataset."""

    model_config = ConfigDict(frozen=True)

    hypothesis_name: str = Field(min_length=1, description="Target hypothesis identifier (e.g. H1, H2, H3, H4, H5)")
    dataset_id: str = Field(min_length=1, description="Origin dataset identifier")
    sample_size_n: int = Field(ge=0, description="Number of complete/qualifying trading days")
    statistic_value: float = Field(description="Calculated sample test statistic")
    p_value_raw: float = Field(ge=0.0, le=1.0, description="Raw unadjusted asymptotic p-value")
    p_value_adjusted_local: float | None = Field(default=None, ge=0.0, le=1.0, description="Local per-dataset Holm-Bonferroni adjusted p-value")
    p_value_adjusted_global: float | None = Field(default=None, ge=0.0, le=1.0, description="Global 70-unit Family A Holm-Bonferroni adjusted p-value")
    is_significant_local: bool | None = Field(default=None, description="True if local adjusted p < alpha (0.01)")
    is_significant_global: bool | None = Field(default=None, description="True if global adjusted p < alpha (0.01)")
    bca_ci: BCaResult | None = Field(default=None, description="Bias-corrected and accelerated bootstrap confidence interval")
    status: StatisticalResultStatus = Field(default=StatisticalResultStatus.VALID, description="Hypothesis calculation status")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Hypothesis-specific supplemental metadata")


class FamilyBTransitionSummary(BaseModel):
    """Immutable summary model for a secondary session transition hypothesis test (Family B)."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str = Field(min_length=1, description="Origin dataset identifier")
    transition_name: str = Field(min_length=1, description="Transition identifier (e.g. Asia->London, London->NY, NY->Asia)")
    sample_size_n: int = Field(default=0, ge=0, description="Number of complete trading days")
    statistic_value: float = Field(default=0.0, description="Calculated sample test statistic")
    p_value_raw: float = Field(default=1.0, ge=0.0, le=1.0, description="Raw unadjusted p-value")
    p_value_adjusted_bh: float | None = Field(default=None, ge=0.0, le=1.0, description="Benjamini-Hochberg FDR adjusted p-value")
    is_significant_bh: bool | None = Field(default=None, description="True if adjusted p <= q_star (0.05)")
    status: StatisticalResultStatus = Field(default=StatisticalResultStatus.VALID, description="Execution status")
    odds_ratio: float | None = Field(default=None, description="Sample odds ratio (with Haldane correction if cell is 0)")
    odds_ratio_ci_lower: float | None = Field(default=None, description="95% CI lower bound for odds ratio")
    odds_ratio_ci_upper: float | None = Field(default=None, description="95% CI upper bound for odds ratio")
    phi_coefficient: float | None = Field(default=None, description="Phi association coefficient in [-1.0, 1.0]")
    contingency_table: list[list[int]] | None = Field(default=None, description="2x2 contingency table [[Down->Down, Down->Up], [Up->Down, Up->Up]]")
    n_zero_excluded: int = Field(default=0, ge=0, description="Count of excluded zero net-return sessions")
    test_used: str | None = Field(default=None, description="Test used: PEARSON_YATES or FISHER_EXACT")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Supplemental metadata")


class R001FamilyBResult(BaseModel):
    """Immutable result model for global 42-unit Family B secondary transition BH-FDR adjustment."""

    model_config = ConfigDict(frozen=True)

    q_star: float = Field(default=0.05, gt=0.0, lt=1.0, description="Configured Family B FDR threshold")
    total_tests: int = Field(default=42, ge=1, description="Total number of transition tests (14 datasets x 3 transitions)")
    significant_count: int = Field(ge=0, description="Number of transition tests significant at q_star")
    transitions: list[FamilyBTransitionSummary] = Field(description="All 42 transition test summaries with BH-adjusted p-values")


class FamilyCResult(BaseModel):
    """Immutable result model for Family C exploratory checks and sensitivity analysis."""

    model_config = ConfigDict(frozen=True)

    status: StatisticalResultStatus = Field(default=StatisticalResultStatus.VALID, description="Methodology status")
    pber_horizons: dict[str, Any] = Field(default_factory=dict, description="Multi-horizon PBER results (1h vs 4h)")
    boundary_perturbations: dict[str, Any] = Field(default_factory=dict, description="Boundary perturbation sensitivity results (+/-15m, +/-30m, +/-60m)")
    volatility_regimes: dict[str, Any] = Field(default_factory=dict, description="Descriptive volatility regime split results")
    sub_periods: dict[str, Any] = Field(default_factory=dict, description="Descriptive sub-period half-split results")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Methodology status notes")


class RobustnessGateResult(BaseModel):
    """Result of a single discrete robustness gate evaluation for a hypothesis."""

    model_config = ConfigDict(frozen=True)

    gate_name: str = Field(description="Name of the robustness gate (Gate 1, Gate 2, Gate 3, Gate 4)")
    status: str = Field(description="Gate status: 'PASS', 'FAIL', or 'NOT_EVALUABLE'")
    passed: bool = Field(default=False, description="True if gate status is PASS")
    details: dict[str, Any] = Field(default_factory=dict, description="Detailed quantitative evidence for gate")
    evidence_summary: str = Field(default="", description="Human-readable summary of evidence")


class HypothesisRobustnessResult(BaseModel):
    """Evaluation of 4 discrete robustness gates for one primary hypothesis."""

    model_config = ConfigDict(frozen=True)

    hypothesis_name: str = Field(description="Target hypothesis identifier (H1..H5)")
    gate_1_symbol: RobustnessGateResult = Field(description="Gate 1: Cross-Symbol Generalization")
    gate_2_timeframe: RobustnessGateResult = Field(description="Gate 2: Timeframe Scale Stability")
    gate_3_temporal: RobustnessGateResult = Field(description="Gate 3: Temporal Stability (Sub-Period Half-Split)")
    gate_4_volatility: RobustnessGateResult = Field(description="Gate 4: Volatility Regime Stability (ATR-14 Terciles)")
    passed_gate_count: int = Field(ge=0, le=4, description="Number of gates that passed (0..4)")
    decision_verdict: str = Field(description="Section 10 verdict category: STRONG EVIDENCE, MODERATE EVIDENCE, WEAK / EXPLORATORY, NO EVIDENCE, CONTRADICTED, NON-ROBUST")
    verdict_rationale: str = Field(default="", description="Scientific justification for verdict")


class RobustnessMatrix(BaseModel):
    """Immutable result model for 4-dimensional discrete robustness evaluation."""

    model_config = ConfigDict(frozen=True)

    status: StatisticalResultStatus = Field(default=StatisticalResultStatus.VALID, description="Methodology status")
    hypothesis_evaluations: dict[str, HypothesisRobustnessResult] = Field(default_factory=dict, description="Robustness evaluation per hypothesis H1..H5")
    symbol_robustness: dict[str, Any] = Field(default_factory=dict, description="Aggregated cross-symbol evidence")
    timeframe_robustness: dict[str, Any] = Field(default_factory=dict, description="Aggregated timeframe scale evidence")
    subperiod_robustness: dict[str, Any] = Field(default_factory=dict, description="Aggregated temporal half-split evidence")
    volatility_robustness: dict[str, Any] = Field(default_factory=dict, description="Aggregated volatility regime evidence")
    verdict: str = Field(default="EVALUATED", description="Global empirical robustness verdict")


class R001LocalFamilyAResult(BaseModel):
    """Immutable result model for local per-dataset 5-hypothesis Family A FWER adjustment."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str = Field(min_length=1, description="Origin dataset identifier")
    alpha: float = Field(default=0.01, gt=0.0, lt=1.0, description="Configured Family A significance threshold")
    hypotheses: list[PrimaryHypothesisSummary] = Field(description="Summary of 5 primary hypotheses for this dataset")
    significant_count: int = Field(ge=0, description="Number of hypotheses locally significant at alpha")


class R001DatasetResult(BaseModel):
    """Immutable result model for single dataset primary hypothesis execution across H1..H5."""

    model_config = ConfigDict(frozen=True)

    dataset_ref: DatasetReference = Field(description="Dataset reference metadata")
    sample_size_trading_days: int = Field(ge=0, description="Total trading day blocks analyzed")
    h1: PrimaryHypothesisSummary = Field(description="H1 volatility ranking result")
    h2: PrimaryHypothesisSummary = Field(description="H2 SDER result")
    h3: PrimaryHypothesisSummary = Field(description="H3 reversal frequency result")
    h4: PrimaryHypothesisSummary = Field(description="H4 breakout frequency result")
    h5: PrimaryHypothesisSummary = Field(description="H5 PBER result")
    local_family_a: R001LocalFamilyAResult = Field(description="Local per-dataset 5-hypothesis Family A FWER result")


class R001GlobalFamilyAResult(BaseModel):
    """Immutable result model for global confirmatory 70-unit Family A Holm-Bonferroni FWER step-down adjustment."""

    model_config = ConfigDict(frozen=True)

    alpha: float = Field(default=0.01, gt=0.0, lt=1.0, description="Configured global Family A significance threshold")
    total_tests: int = Field(default=70, ge=1, description="Total number of primary tests in global family (14 datasets x 5 hypotheses)")
    significant_count: int = Field(ge=0, description="Number of primary tests globally significant at alpha")
    hypotheses: list[PrimaryHypothesisSummary] = Field(description="All 70 primary hypothesis summaries with global adjusted p-values")


class R001StudyResult(BaseModel):
    """Immutable top-level container for complete R001 research program study execution across 14 datasets."""

    model_config = ConfigDict(frozen=True)

    study_id: str = Field(default="R001_MARKET_SESSION_STRUCTURE", description="Research program identifier")
    git_revision: str = Field(default_factory=get_git_revision_hash, description="Git commit hash at time of execution")
    execution_timestamp_utc: str = Field(description="ISO-8601 UTC timestamp of execution")
    total_datasets: int = Field(default=14, ge=1, description="Total datasets analyzed")
    dataset_results: list[R001DatasetResult] = Field(description="Per-dataset execution results across all 14 datasets")
    global_family_a: R001GlobalFamilyAResult = Field(description="Authoritative global 70-unit Family A FWER result")
    mc_validations: list[R001CategoricalMCResult] = Field(default_factory=list, description="Methodological Monte Carlo validation results")
    provenance: ProvenanceMetadata | None = Field(default=None, description="Cryptographic provenance and execution environment metadata")

    def to_dict(self) -> dict[str, Any]:
        """Serialize study result to dictionary."""
        return self.model_dump()

    def to_deterministic_dict(self) -> dict[str, Any]:
        """Serialize study result to dictionary excluding execution_timestamp_utc for bitwise determinism comparison."""
        data = self.model_dump()
        data.pop("execution_timestamp_utc", None)
        if data.get("provenance"):
            data["provenance"].pop("timestamp_utc", None)
        return data



