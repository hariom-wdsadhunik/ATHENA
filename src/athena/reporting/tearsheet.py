"""Reporting Tearsheet Engine for ATHENA v2.

Compiles simulation outputs and statistical validation results into standalone Markdown and HTML tearsheets.
"""

import json
from pathlib import Path

from athena.core.exceptions import ReportingError
from athena.models.research import ValidationResult
from athena.simulation.result import SimulationResult


class ReportGenerator:
    """Generates Markdown, JSON, and HTML research reports for ATHENA v2 experiments."""

    def generate_markdown_report(
        self,
        validation_result: ValidationResult,
        sim_result: SimulationResult,
        output_path: str | Path,
    ) -> Path:
        """Generate Markdown research summary report.

        Args:
            validation_result: ValidationResult object.
            sim_result: SimulationResult object.
            output_path: Target output file path.

        Returns:
            Absolute Path to generated file.

        Raises:
            ReportingError: If file writing fails.
        """

        file_path = Path(output_path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            status_symbol = "PASS" if validation_result.is_statistically_significant else "FAIL"

            md_lines = [
                f"# ATHENA v2 Quantitative Research Report",
                f"",
                f"**Experiment ID**: `{validation_result.experiment_id}`  ",
                f"**Validation Status**: `{status_symbol}`  ",
                f"**P-Value**: `{validation_result.p_value:.4f}`  ",
                f"",
                f"## 1. Summary Performance Metrics",
                f"",
                f"| Metric | Value | Unit |",
                f"|---|---|---|",
                f"| Initial Capital | ${sim_result._initial_capital:,.2f} | USD |",
                f"| Total Return | {sim_result.total_return * 100.0:.2f}% | % |",
                f"| Annualized Sharpe Ratio | {sim_result.sharpe_ratio:.2f} | ratio |",
                f"| Maximum Drawdown | {sim_result.max_drawdown * 100.0:.2f}% | % |",
                f"| Total Executed Trades | {sim_result.num_trades} | count |",
                f"",
                f"## 2. Statistical Hypothesis Tests",
                f"",
                f"| Test Gate | Probability / Score | Gate Threshold | Result |",
                f"|---|---|---|---|",
                f"| Probabilistic Sharpe Ratio (PSR) | {validation_result.probabilistic_sharpe_ratio:.4f} | 0.9500 | {'PASS' if validation_result.probabilistic_sharpe_ratio >= 0.95 else 'FAIL'} |",
                f"| Deflated Sharpe Ratio (DSR) | {validation_result.deflated_sharpe_ratio:.4f} | 0.9500 | {'PASS' if validation_result.deflated_sharpe_ratio >= 0.95 else 'FAIL'} |",
                f"",
            ]

            content = "\n".join(md_lines)
            file_path.write_text(content, encoding="utf-8")
            return file_path.resolve()
        except Exception as err:
            raise ReportingError(f"Failed to generate Markdown report at {output_path}: {err}") from err

    def generate_json_report(
        self,
        validation_result: ValidationResult,
        sim_result: SimulationResult,
        output_path: str | Path,
    ) -> Path:
        """Generate JSON summary report.

        Args:
            validation_result: ValidationResult object.
            sim_result: SimulationResult object.
            output_path: Target output file path.

        Returns:
            Absolute Path to written file.
        """
        file_path = Path(output_path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            report_dict = {
                "validation": validation_result.model_dump(),
                "simulation": sim_result.to_dict(),
            }
            file_path.write_text(json.dumps(report_dict, indent=2, default=str), encoding="utf-8")
            return file_path.resolve()
        except Exception as err:
            raise ReportingError(f"Failed to generate JSON report at {output_path}: {err}") from err

    def generate_tearsheet(
        self,
        validation_result: ValidationResult,
        sim_result: SimulationResult,
        output_path: str | Path,
    ) -> Path:
        """Generate standalone HTML tearsheet report.

        Args:
            validation_result: ValidationResult object.
            sim_result: SimulationResult object.
            output_path: Target output HTML file path.

        Returns:
            Absolute Path to written HTML file.
        """
        file_path = Path(output_path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            status_color = "#10B981" if validation_result.is_statistically_significant else "#EF4444"
            status_text = "PASSED" if validation_result.is_statistically_significant else "FAILED"

            html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>ATHENA v2 Research Tearsheet</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 40px; background: #0F172A; color: #F8FAFC; }}
        .card {{ background: #1E293B; border-radius: 12px; padding: 24px; margin-bottom: 24px; border: 1px solid #334155; }}
        h1 {{ color: #38BDF8; margin-top: 0; }}
        .badge {{ display: inline-block; padding: 6px 12px; border-radius: 6px; font-weight: bold; background: {status_color}; color: #FFFFFF; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #334155; }}
        th {{ background: #0F172A; color: #94A3B8; }}
    </style>
</head>
<body>
    <div class="card">
        <h1>ATHENA v2 Research Tearsheet</h1>
        <p>Experiment ID: <code>{validation_result.experiment_id}</code></p>
        <p>Validation Status: <span class="badge">{status_text}</span></p>
    </div>
    <div class="card">
        <h2>Performance Summary</h2>
        <table>
            <tr><th>Metric</th><th>Value</th></tr>
            <tr><td>Total Return</td><td>{sim_result.total_return * 100.0:.2f}%</td></tr>
            <tr><td>Annualized Sharpe Ratio</td><td>{sim_result.sharpe_ratio:.2f}</td></tr>
            <tr><td>Max Drawdown</td><td>{sim_result.max_drawdown * 100.0:.2f}%</td></tr>
            <tr><td>Executed Trades</td><td>{sim_result.num_trades}</td></tr>
        </table>
    </div>
    <div class="card">
        <h2>Statistical Decision Gates</h2>
        <table>
            <tr><th>Test</th><th>Score</th><th>Threshold</th></tr>
            <tr><td>Probabilistic Sharpe Ratio (PSR)</td><td>{validation_result.probabilistic_sharpe_ratio:.4f}</td><td>0.9500</td></tr>
            <tr><td>Deflated Sharpe Ratio (DSR)</td><td>{validation_result.deflated_sharpe_ratio:.4f}</td><td>0.9500</td></tr>
        </table>
    </div>
</body>
</html>"""
            file_path.write_text(html, encoding="utf-8")
            return file_path.resolve()
        except Exception as err:
            raise ReportingError(f"Failed to generate HTML tearsheet at {output_path}: {err}") from err
