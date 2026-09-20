"""Pydantic data models for ATHENA v2 Research Report Enhancement Engine.

Defines typed schemas for Executive Summary, Performance Metrics, Statistical Validation,
Risk Analysis, Experiment Metadata, and Visualizations.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExecutiveSummaryData(BaseModel):
    """Executive Summary section schema."""
    model_config = ConfigDict(frozen=True)

    experiment_id: str
    symbol: str
    timeframe: str
    row_count: int
    start_date: str
    end_date: str
    strategy_name: str
    strategy_params: dict[str, Any] = Field(default_factory=dict)
    validation_method: str
    execution_time_seconds: float


class PerformanceMetricsData(BaseModel):
    """Performance Metrics section schema."""
    model_config = ConfigDict(frozen=True)

    initial_capital: float
    ending_equity: float
    total_return: float
    cagr: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    profit_factor: float
    win_rate: float
    expectancy: float
    max_drawdown: float
    avg_drawdown: float
    exposure_time_pct: float
    total_trades: int


class WalkForwardSummaryData(BaseModel):
    """Walk-Forward validation summary data."""
    model_config = ConfigDict(frozen=True)

    n_folds: int
    mean_oos_sharpe: float
    std_oos_sharpe: float
    positive_folds_ratio: float
    total_oos_return: float
    is_stable: bool


class CPCVSummaryData(BaseModel):
    """CPCV validation summary data."""
    model_config = ConfigDict(frozen=True)

    n_paths: int
    n_splits: int
    k_test: int
    pbo: float
    mean_sharpe: float
    median_sharpe: float
    std_sharpe: float
    iqr_sharpe: float
    prob_loss: float


class MonteCarloSummaryData(BaseModel):
    """Monte Carlo validation summary data."""
    model_config = ConfigDict(frozen=True)

    n_simulations: int
    confidence_level: float
    var_sharpe_5pct: float
    prob_underperforming_rf: float
    max_drawdown_95ci: float


class StatisticalValidationData(BaseModel):
    """Statistical Validation section schema."""
    model_config = ConfigDict(frozen=True)

    probabilistic_sharpe_ratio: float
    deflated_sharpe_ratio: float  # Deflated Sharpe Ratio probability in [0, 1]
    p_value: float
    is_statistically_significant: bool
    walk_forward_summary: dict[str, Any] = Field(default_factory=dict)
    cpcv_summary: dict[str, Any] = Field(default_factory=dict)
    monte_carlo_summary: dict[str, Any] = Field(default_factory=dict)
    walk_forward_details: WalkForwardSummaryData | None = None
    cpcv_details: CPCVSummaryData | None = None
    monte_carlo_details: MonteCarloSummaryData | None = None


class DrawdownDetails(BaseModel):
    """Single drawdown detail record."""
    model_config = ConfigDict(frozen=True)

    rank: int
    depth: float
    duration_periods: int
    start_date: str
    peak_date: str
    valley_date: str
    recovery_date: str


class TradeDetails(BaseModel):
    """Single trade detail record."""
    model_config = ConfigDict(frozen=True)

    trade_id: int
    entry_time: str
    exit_time: str
    pnl: float
    return_pct: float
    duration_periods: int


class RiskAnalysisData(BaseModel):
    """Risk Analysis section schema."""
    model_config = ConfigDict(frozen=True)

    var_95: float
    cvar_95: float
    skewness: float
    kurtosis: float
    max_consecutive_wins: int
    max_consecutive_losses: int
    top_drawdowns: list[DrawdownDetails] = Field(default_factory=list)
    best_trades: list[TradeDetails] = Field(default_factory=list)
    worst_trades: list[TradeDetails] = Field(default_factory=list)


class ExperimentMetadataData(BaseModel):
    """Experiment Metadata section schema."""
    model_config = ConfigDict(frozen=True)

    git_commit_hash: str
    dataset_sha256: str
    config_sha256: str
    timestamp_utc: str
    python_version: str
    athena_version: str


class VisualizationArtifact(BaseModel):
    """Single SVG chart visualization artifact."""
    model_config = ConfigDict(frozen=True)

    name: str
    title: str
    svg_content: str
    base64_uri: str


class EnhancedReportData(BaseModel):
    """Master root container for publication-quality research reports."""
    model_config = ConfigDict(frozen=True)

    executive_summary: ExecutiveSummaryData
    performance_metrics: PerformanceMetricsData
    statistical_validation: StatisticalValidationData
    risk_analysis: RiskAnalysisData
    experiment_metadata: ExperimentMetadataData
    visualizations: list[VisualizationArtifact] = Field(default_factory=list)


class SweepCandidateSummary(BaseModel):
    """Single candidate summary in a multi-experiment sweep report."""
    model_config = ConfigDict(frozen=True)

    candidate_id: str
    params: dict[str, Any]
    sharpe_ratio: float
    total_return: float
    max_drawdown: float
    win_rate: float
    is_pareto_optimal: bool = False
    is_best: bool = False


class SweepReportData(BaseModel):
    """Master root container for sweep reports."""
    model_config = ConfigDict(frozen=True)

    sweep_id: str
    timestamp_utc: str
    strategy_name: str
    symbol: str
    timeframe: str
    search_type: str
    total_candidates_evaluated: int
    valid_sharpe_candidates: int
    best_candidate_id: str
    best_candidate_params: dict[str, Any]
    best_nominal_sharpe: float
    mean_sharpe: float
    std_sharpe: float
    sharpe_variance: float
    dsr_probability: float  # Deflated Sharpe Ratio probability in [0, 1]
    dsr_reliable: bool
    dsr_status: str
    top_candidates: list[SweepCandidateSummary]
    visualizations: list[VisualizationArtifact] = Field(default_factory=list)
