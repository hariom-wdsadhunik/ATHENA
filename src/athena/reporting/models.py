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


class StatisticalValidationData(BaseModel):
    """Statistical Validation section schema."""
    model_config = ConfigDict(frozen=True)

    probabilistic_sharpe_ratio: float
    deflated_sharpe_ratio: float
    p_value: float
    is_statistically_significant: bool
    walk_forward_summary: dict[str, Any] = Field(default_factory=dict)
    cpcv_summary: dict[str, Any] = Field(default_factory=dict)
    monte_carlo_summary: dict[str, Any] = Field(default_factory=dict)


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
