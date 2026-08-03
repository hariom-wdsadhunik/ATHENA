"""Catalog Exporters for ATHENA v2.

Exports catalog search queries, comparison matrices, and ranking leaderboards
to Markdown, HTML, JSON, and CSV file formats.
"""

import csv
import io
import json
from collections.abc import Sequence

from athena.catalog.models import ComparisonMatrix, ExperimentRecord, RankingResult


class CatalogExporter:
    """Multi-format exporter for catalog queries, comparisons, and rankings."""

    @staticmethod
    def records_to_markdown(records: Sequence[ExperimentRecord]) -> str:
        """Export experiment records to a formatted Markdown table."""
        lines = [
            "# ATHENA Research Catalog Export",
            "",
            "| Experiment ID | Strategy | Symbol | Timeframe | Sharpe Ratio | Max Drawdown | Stat Sig |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for rec in records:
            sharpe = rec.metrics.get("sharpe_ratio", 0.0)
            mdd = rec.metrics.get("max_drawdown", 0.0)
            sig = "✓ Yes" if rec.metrics.get("is_statistically_significant", False) else "✗ No"
            lines.append(
                f"| `{rec.experiment_id}` | {rec.strategy_name} | {rec.symbol} | {rec.timeframe} | {sharpe:.4f} | {mdd:.4f} | {sig} |"
            )
        return "\n".join(lines)

    @staticmethod
    def records_to_csv(records: Sequence[ExperimentRecord]) -> str:
        """Export experiment records to a CSV string."""
        output = io.StringIO()
        fieldnames = [
            "experiment_id",
            "timestamp_utc",
            "symbol",
            "timeframe",
            "strategy_name",
            "validation_method",
            "execution_time_seconds",
            "git_commit_hash",
            "config_sha256",
            "sharpe_ratio",
            "max_drawdown",
            "cagr",
            "win_rate",
        ]
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()

        for rec in records:
            writer.writerow(
                {
                    "experiment_id": rec.experiment_id,
                    "timestamp_utc": rec.timestamp_utc,
                    "symbol": rec.symbol,
                    "timeframe": rec.timeframe,
                    "strategy_name": rec.strategy_name,
                    "validation_method": rec.validation_method,
                    "execution_time_seconds": rec.execution_time_seconds,
                    "git_commit_hash": rec.git_commit_hash,
                    "config_sha256": rec.config_sha256,
                    "sharpe_ratio": rec.metrics.get("sharpe_ratio", 0.0),
                    "max_drawdown": rec.metrics.get("max_drawdown", 0.0),
                    "cagr": rec.metrics.get("cagr", 0.0),
                    "win_rate": rec.metrics.get("win_rate", 0.0),
                }
            )
        return output.getvalue()

    @staticmethod
    def comparison_to_markdown(matrix: ComparisonMatrix) -> str:
        """Export side-by-side comparison matrix to Markdown."""
        lines = [
            "# ATHENA Experiment Comparison Matrix",
            "",
            "| Metric | " + " | ".join(matrix.experiment_ids) + " | Best | Worst |",
            "| :--- | " + " | ".join([":---"] * len(matrix.experiment_ids)) + " | :--- | :--- |",
        ]
        for mc in matrix.metrics_comparison:
            vals = [f"{mc.values.get(exp_id, 0.0):.4f}" for exp_id in matrix.experiment_ids]
            lines.append(
                f"| **{mc.metric_name}** | "
                + " | ".join(vals)
                + f" | `{mc.best_experiment_id}` | `{mc.worst_experiment_id}` |"
            )

        if matrix.summary_notes:
            lines.extend(["", "### Notes"])
            for note in matrix.summary_notes:
                lines.append(f"- {note}")

        return "\n".join(lines)

    @staticmethod
    def ranking_to_markdown(ranking: RankingResult) -> str:
        """Export ranking leaderboard to Markdown."""
        lines = [
            "# ATHENA Research Ranking Leaderboard",
            "",
            "| Rank | Experiment ID | Composite Score | Pareto Efficient | Sharpe | Max DD |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for re in ranking.ranked_experiments:
            pareto_str = "★ Pareto" if re.is_pareto_efficient else "—"
            sharpe = re.metrics.get("sharpe_ratio", 0.0)
            mdd = re.metrics.get("max_drawdown", 0.0)
            lines.append(
                f"| {re.rank} | `{re.experiment_id}` | {re.composite_score:.4f} | {pareto_str} | {sharpe:.4f} | {mdd:.4f} |"
            )
        return "\n".join(lines)

    @staticmethod
    def records_to_html(records: Sequence[ExperimentRecord]) -> str:
        """Export experiment records to a styled HTML document."""
        rows_html = ""
        for rec in records:
            sharpe = rec.metrics.get("sharpe_ratio", 0.0)
            mdd = rec.metrics.get("max_drawdown", 0.0)
            rows_html += f"<tr><td><code>{rec.experiment_id}</code></td><td>{rec.strategy_name}</td><td>{rec.symbol}</td><td>{sharpe:.4f}</td><td>{mdd:.4f}</td></tr>\n"

        return f"""<!DOCTYPE html>
<html>
<head><title>ATHENA Research Catalog Export</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 20px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
th {{ background-color: #0f172a; color: white; }}
tr:nth-child(even) {{ background-color: #f8fafc; }}
</style>
</head>
<body>
<h1>ATHENA Research Catalog Export</h1>
<table>
<thead><tr><th>Experiment ID</th><th>Strategy</th><th>Symbol</th><th>Sharpe</th><th>Max DD</th></tr></thead>
<tbody>
{rows_html}
</tbody>
</table>
</body>
</html>"""

    @staticmethod
    def records_to_json(records: Sequence[ExperimentRecord]) -> str:
        """Export experiment records to formatted JSON."""
        return json.dumps([rec.model_dump(mode="json") for rec in records], indent=2)
