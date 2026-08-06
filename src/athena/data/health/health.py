"""Deterministic Dataset Health Scoring Engine for ATHENA v2.

Computes a deterministic 0-100 Health Score and categorizes status into EXCELLENT, GOOD, WARNING, CRITICAL.
"""

from enum import StrEnum

from athena.data.validation.report import DatasetValidationReport


class HealthStatus(StrEnum):
    """Categorized Dataset Health Status."""

    EXCELLENT = "EXCELLENT"
    GOOD = "GOOD"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class DatasetHealthCalculator:
    """Calculates deterministic Health Score (0-100) and HealthStatus."""

    def calculate(self, report: DatasetValidationReport) -> tuple[float, HealthStatus]:
        """Compute health score and status from validation report.

        Args:
            report: DatasetValidationReport instance.

        Returns:
            Tuple of (health_score float 0-100, HealthStatus enum).
        """
        score = 100.0

        # Critical Violations Penalty
        if report.critical_violations_count > 0:
            score -= float(report.critical_violations_count * 30.0)

        # Invalid OHLC Penalty
        if report.invalid_ohlc_count > 0:
            score -= float(report.invalid_ohlc_count * 25.0)

        # Duplicate Candles Penalty
        if report.total_rows > 0 and report.duplicate_candles_count > 0:
            dup_ratio = float(report.duplicate_candles_count) / float(report.total_rows)
            score -= float(dup_ratio * 100.0 * 1.5)

        # Missing Candles Penalty
        if report.total_rows > 0 and report.missing_candles_count > 0:
            missing_ratio = float(report.missing_candles_count) / float(report.total_rows + report.missing_candles_count)
            score -= float(missing_ratio * 100.0 * 0.8)

        # Warnings Penalty
        if report.warning_violations_count > 0:
            score -= float(report.warning_violations_count * 2.5)

        # Bound score in [0.0, 100.0]
        final_score = max(0.0, min(100.0, score))
        final_score = round(final_score, 1)

        # Status Categorization
        if final_score >= 90.0:
            status = HealthStatus.EXCELLENT
        elif final_score >= 75.0:
            status = HealthStatus.GOOD
        elif final_score >= 50.0:
            status = HealthStatus.WARNING
        else:
            status = HealthStatus.CRITICAL

        return final_score, status
