"""Pluggable Report Renderers for ATHENA v2 Research Report Enhancement Engine.

Provides concrete renderer implementations for Markdown, HTML, and JSON reports.
"""

import html
import json
from abc import ABC, abstractmethod

from athena.reporting.models import EnhancedReportData


class AbstractReportRenderer(ABC):
    """Abstract base class for quantitative research report renderers."""

    @abstractmethod
    def render(self, data: EnhancedReportData) -> str:
        """Render EnhancedReportData model into target string format."""
        pass


class MarkdownReportRenderer(AbstractReportRenderer):
    """Renders publication-quality Markdown research reports with embedded SVG charts."""

    def render(self, data: EnhancedReportData) -> str:
        exec_s = data.executive_summary
        perf_s = data.performance_metrics
        stat_s = data.statistical_validation
        risk_s = data.risk_analysis
        meta_s = data.experiment_metadata

        status_badge = "PASS" if stat_s.is_statistically_significant else "FAIL"

        lines = [
            "# ATHENA v2 Quantitative Research Report",
            "",
            "> [!NOTE]",
            f"> **Experiment ID**: `{exec_s.experiment_id}` | **Status**: `{status_badge}` | **P-Value**: `{stat_s.p_value:.4f}` | **Execution**: `{exec_s.execution_time_seconds:.2f}s`",
            "",
            "## 1. Executive Summary",
            "",
            "| Parameter | Value |",
            "|---|---|",
            f"| **Symbol** | `{exec_s.symbol}` |",
            f"| **Timeframe** | `{exec_s.timeframe}` |",
            f"| **Data Rows** | `{exec_s.row_count:,}` |",
            f"| **Date Range** | {exec_s.start_date} to {exec_s.end_date} |",
            f"| **Strategy** | `{exec_s.strategy_name}` |",
            f"| **Validation Method** | `{exec_s.validation_method}` |",
            "",
            "## 2. Performance Metrics",
            "",
            "| Metric | Value | Unit / Scale |",
            "|---|---|---|",
            f"| **Initial Capital** | ${perf_s.initial_capital:,.2f} | USD |",
            f"| **Ending Equity** | ${perf_s.ending_equity:,.2f} | USD |",
            f"| **Total Return** | {perf_s.total_return * 100.0:.2f}% | % |",
            f"| **CAGR** | {perf_s.cagr * 100.0:.2f}% | % Annualized |",
            f"| **Sharpe Ratio** | {perf_s.sharpe_ratio:.2f} | Annualized |",
            f"| **Sortino Ratio** | {perf_s.sortino_ratio:.2f} | Annualized |",
            f"| **Calmar Ratio** | {perf_s.calmar_ratio:.2f} | Ratio |",
            f"| **Profit Factor** | {perf_s.profit_factor:.2f} | Gross Win / Loss |",
            f"| **Win Rate** | {perf_s.win_rate * 100.0:.2f}% | % Trades |",
            f"| **Expectancy** | ${perf_s.expectancy:,.2f} | USD / Trade |",
            f"| **Max Drawdown** | {perf_s.max_drawdown * 100.0:.2f}% | % Depth |",
            f"| **Avg Drawdown** | {perf_s.avg_drawdown * 100.0:.2f}% | % Depth |",
            f"| **Exposure Time** | {perf_s.exposure_time_pct * 100.0:.2f}% | % Active Periods |",
            f"| **Total Executed Trades** | {perf_s.total_trades} | Count |",
            "",
            "## 3. Statistical Validation & Hypothesis Testing",
            "",
            "| Hypothesis Gate | Score / Probability | Gate Threshold | Result |",
            "|---|---|---|---|",
            f"| **Probabilistic Sharpe Ratio (PSR)** | {stat_s.probabilistic_sharpe_ratio:.4f} | 0.9500 | {'PASS' if stat_s.probabilistic_sharpe_ratio >= 0.95 else 'FAIL'} |",
            f"| **Deflated Sharpe Ratio (DSR)** | {stat_s.deflated_sharpe_ratio:.4f} | 0.9500 | {'PASS' if stat_s.deflated_sharpe_ratio >= 0.95 else 'FAIL'} |",
            "",
        ]

        if stat_s.walk_forward_details:
            wf = stat_s.walk_forward_details
            lines.extend([
                "### Walk-Forward Validation Summary",
                "",
                "| Metric | Value |",
                "|---|---|",
                f"| **Folds Evaluated** | {wf.n_folds} |",
                f"| **Mean Out-of-Sample Sharpe** | {wf.mean_oos_sharpe:.4f} |",
                f"| **Std Dev OOS Sharpe** | {wf.std_oos_sharpe:.4f} |",
                f"| **Positive Folds Ratio** | {wf.positive_folds_ratio * 100.0:.1f}% |",
                f"| **Total Chained OOS Return** | {wf.total_oos_return * 100.0:.2f}% |",
                f"| **Stability Assessment** | {'STABLE' if wf.is_stable else 'UNSTABLE'} |",
                "",
            ])

        if stat_s.cpcv_details:
            cpcv = stat_s.cpcv_details
            lines.extend([
                "### Combinatorial Purged Cross-Validation (CPCV) Summary",
                "",
                "> [!NOTE]",
                "> Reconstructed OOS paths share historical market bars and are not statistically independent.",
                "",
                "| Metric | Value |",
                "|---|---|",
                f"| **Total Reconstructed Paths** | {cpcv.n_paths} |",
                f"| **Combinatorial Splits / Test Folds** | N={cpcv.n_splits}, k={cpcv.k_test} |",
                f"| **Probability of Backtest Overfitting (PBO)** | {cpcv.pbo * 100.0:.2f}% |",
                f"| **Median Path Sharpe** | {cpcv.median_sharpe:.4f} |",
                f"| **Mean Path Sharpe** | {cpcv.mean_sharpe:.4f} |",
                f"| **Sharpe IQR (Q75 - Q25)** | {cpcv.iqr_sharpe:.4f} |",
                f"| **Sharpe Std Dev** | {cpcv.std_sharpe:.4f} |",
                f"| **Path Probability of Loss** | {cpcv.prob_loss * 100.0:.2f}% |",
                "",
            ])

        if stat_s.monte_carlo_details:
            mc = stat_s.monte_carlo_details
            lines.extend([
                "### Monte Carlo Resampling Validation Summary",
                "",
                "> [!NOTE]",
                "> Resampling preserves statistical moments but breaks serial correlation structure.",
                "",
                "| Metric | Value |",
                "|---|---|",
                f"| **Simulations** | {mc.n_simulations:,} |",
                f"| **Confidence Level** | {mc.confidence_level * 100.0:.1f}% |",
                f"| **5% VaR Sharpe Ratio** | {mc.var_sharpe_5pct:.4f} |",
                f"| **P(Sharpe <= 0)** | {mc.prob_underperforming_rf * 100.0:.2f}% |",
                f"| **95% Worst Max Drawdown** | {mc.max_drawdown_95ci * 100.0:.2f}% |",
                "",
            ])

        lines.extend([
            "## 4. Risk & Tail Analysis",
            "",
            "### Risk Metrics",
            "| Risk Metric | Value | Description |",
            "|---|---|---|",
            f"| **Value at Risk (VaR 95%)** | {risk_s.var_95 * 100.0:.2f}% | 95th Percentile Loss |",
            f"| **Conditional VaR (CVaR 95%)** | {risk_s.cvar_95 * 100.0:.2f}% | Expected Shortfall |",
            f"| **Return Skewness** | {risk_s.skewness:.4f} | Asymmetry |",
            f"| **Return Kurtosis** | {risk_s.kurtosis:.4f} | Tail Fatness |",
            f"| **Max Consecutive Wins** | {risk_s.max_consecutive_wins} | Streak |",
            f"| **Max Consecutive Losses** | {risk_s.max_consecutive_losses} | Streak |",
            "",
        ])

        # Top Drawdowns Table
        if risk_s.top_drawdowns:
            lines.extend([
                "### Top 5 Drawdown Episodes",
                "",
                "| Rank | Depth | Duration (Bars) | Peak Date | Valley Date | Recovery Date |",
                "|---|---|---|---|---|---|",
            ])
            for dd in risk_s.top_drawdowns:
                lines.append(f"| {dd.rank} | {dd.depth*100.0:.2f}% | {dd.duration_periods} | {dd.peak_date} | {dd.valley_date} | {dd.recovery_date} |")
            lines.append("")

        # Best & Worst Trades Table
        if risk_s.best_trades:
            lines.extend([
                "### Top 5 Best Trades",
                "",
                "| Trade ID | Entry Time | Exit Time | PnL ($) | Return (%) | Duration |",
                "|---|---|---|---|---|---|",
            ])
            for t in risk_s.best_trades:
                lines.append(f"| {t.trade_id} | {t.entry_time} | {t.exit_time} | ${t.pnl:,.2f} | {t.return_pct*100.0:.2f}% | {t.duration_periods} |")
            lines.append("")

        if risk_s.worst_trades:
            lines.extend([
                "### Top 5 Worst Trades",
                "",
                "| Trade ID | Entry Time | Exit Time | PnL ($) | Return (%) | Duration |",
                "|---|---|---|---|---|---|",
            ])
            for t in risk_s.worst_trades:
                lines.append(f"| {t.trade_id} | {t.entry_time} | {t.exit_time} | ${t.pnl:,.2f} | {t.return_pct*100.0:.2f}% | {t.duration_periods} |")
            lines.append("")

        # Visualizations
        if data.visualizations:
            lines.extend([
                "## 5. Visualizations & Charts",
                "",
            ])
            for viz in data.visualizations:
                lines.extend([
                    f"### {viz.title}",
                    "",
                    f"![{viz.title}]({viz.base64_uri})",
                    "",
                ])

        # Metadata
        lines.extend([
            "## 6. Experiment Metadata & Reproducibility Digest",
            "",
            "| Parameter | Value |",
            "|---|---|",
            f"| **Git Commit Hash** | `{meta_s.git_commit_hash}` |",
            f"| **Dataset SHA256** | `{meta_s.dataset_sha256}` |",
            f"| **Config SHA256** | `{meta_s.config_sha256}` |",
            f"| **Timestamp (UTC)** | {meta_s.timestamp_utc} |",
            f"| **Python Version** | {meta_s.python_version} |",
            f"| **ATHENA Version** | {meta_s.athena_version} |",
            "",
            "---",
            "*ATHENA Quantitative Research Laboratory — Publication Quality Research Engine*",
            "",
        ])

        return "\n".join(lines)


class HTMLReportRenderer(AbstractReportRenderer):
    """Renders standalone, responsive HTML tearsheet reports with dark-mode institutional UI."""

    def render(self, data: EnhancedReportData) -> str:
        exec_s = data.executive_summary
        perf_s = data.performance_metrics
        stat_s = data.statistical_validation
        risk_s = data.risk_analysis
        meta_s = data.experiment_metadata

        status_color = "#10B981" if stat_s.is_statistically_significant else "#EF4444"
        status_badge = "PASSED" if stat_s.is_statistically_significant else "FAILED"

        # Escaped metadata & strings for HTML injection prevention
        esc_exp_id = html.escape(str(exec_s.experiment_id), quote=True)
        esc_sym = html.escape(str(exec_s.symbol), quote=True)
        esc_tf = html.escape(str(exec_s.timeframe), quote=True)
        esc_strat = html.escape(str(exec_s.strategy_name), quote=True)
        esc_val_method = html.escape(str(exec_s.validation_method), quote=True)
        esc_commit = html.escape(str(meta_s.git_commit_hash), quote=True)
        esc_ds_sha = html.escape(str(meta_s.dataset_sha256), quote=True)
        esc_cfg_sha = html.escape(str(meta_s.config_sha256), quote=True)
        esc_ts = html.escape(str(meta_s.timestamp_utc), quote=True)
        esc_py = html.escape(str(meta_s.python_version), quote=True)
        esc_ath = html.escape(str(meta_s.athena_version), quote=True)

        # Inline SVG Charts markup
        charts_html: list[str] = []
        for viz in data.visualizations:
            charts_html.append(
                f'<div class="card chart-card"><h2>{html.escape(viz.title, quote=True)}</h2><div class="svg-container">{viz.svg_content}</div></div>'
            )

        # Drawdowns Table HTML
        dd_rows: list[str] = []
        for dd in risk_s.top_drawdowns:
            dd_rows.append(
                f"<tr><td>{dd.rank}</td><td class=\"negative\">{dd.depth*100.0:.2f}%</td><td>{dd.duration_periods}</td>"
                f"<td>{html.escape(str(dd.peak_date), quote=True)}</td>"
                f"<td>{html.escape(str(dd.valley_date), quote=True)}</td>"
                f"<td>{html.escape(str(dd.recovery_date), quote=True)}</td></tr>"
            )

        # Best Trades HTML
        best_rows: list[str] = []
        for t in risk_s.best_trades:
            best_rows.append(
                f"<tr><td>{t.trade_id}</td>"
                f"<td>{html.escape(str(t.entry_time), quote=True)}</td>"
                f"<td>{html.escape(str(t.exit_time), quote=True)}</td>"
                f"<td class=\"positive\">${t.pnl:,.2f}</td><td class=\"positive\">{t.return_pct*100.0:.2f}%</td><td>{t.duration_periods}</td></tr>"
            )

        # Worst Trades HTML
        worst_rows: list[str] = []
        for t in risk_s.worst_trades:
            worst_rows.append(
                f"<tr><td>{t.trade_id}</td>"
                f"<td>{html.escape(str(t.entry_time), quote=True)}</td>"
                f"<td>{html.escape(str(t.exit_time), quote=True)}</td>"
                f"<td class=\"negative\">${t.pnl:,.2f}</td><td class=\"negative\">{t.return_pct*100.0:.2f}%</td><td>{t.duration_periods}</td></tr>"
            )

        # Validation Summary Cards HTML
        val_cards: list[str] = []
        if stat_s.walk_forward_details:
            wf = stat_s.walk_forward_details
            val_cards.append(f"""
        <div class="card">
            <h2>Walk-Forward Validation Summary</h2>
            <table>
                <tr><td>Folds Evaluated</td><td>{wf.n_folds}</td></tr>
                <tr><td>Mean OOS Sharpe</td><td>{wf.mean_oos_sharpe:.4f}</td></tr>
                <tr><td>Std Dev OOS Sharpe</td><td>{wf.std_oos_sharpe:.4f}</td></tr>
                <tr><td>Positive Folds Ratio</td><td>{wf.positive_folds_ratio * 100.0:.1f}%</td></tr>
                <tr><td>Total Chained OOS Return</td><td>{wf.total_oos_return * 100.0:.2f}%</td></tr>
                <tr><td>Stability Status</td><td>{"STABLE" if wf.is_stable else "UNSTABLE"}</td></tr>
            </table>
        </div>""")

        if stat_s.cpcv_details:
            cpcv = stat_s.cpcv_details
            val_cards.append(f"""
        <div class="card">
            <h2>CPCV Validation Summary</h2>
            <p style="color:var(--text-muted); font-size:12px; margin:4px 0 10px 0;">Notice: Reconstructed OOS paths share historical bars and are not statistically independent.</p>
            <table>
                <tr><td>Reconstructed Paths</td><td>{cpcv.n_paths} (N={cpcv.n_splits}, k={cpcv.k_test})</td></tr>
                <tr><td>Probability of Overfitting (PBO)</td><td>{cpcv.pbo * 100.0:.2f}%</td></tr>
                <tr><td>Median Path Sharpe</td><td>{cpcv.median_sharpe:.4f}</td></tr>
                <tr><td>Mean Path Sharpe</td><td>{cpcv.mean_sharpe:.4f}</td></tr>
                <tr><td>Sharpe IQR (Q75 - Q25)</td><td>{cpcv.iqr_sharpe:.4f}</td></tr>
                <tr><td>Sharpe Std Dev</td><td>{cpcv.std_sharpe:.4f}</td></tr>
                <tr><td>Path Probability of Loss</td><td>{cpcv.prob_loss * 100.0:.2f}%</td></tr>
            </table>
        </div>""")

        if stat_s.monte_carlo_details:
            mc = stat_s.monte_carlo_details
            val_cards.append(f"""
        <div class="card">
            <h2>Monte Carlo Resampling Summary</h2>
            <p style="color:var(--text-muted); font-size:12px; margin:4px 0 10px 0;">Notice: Resampling preserves statistical moments but breaks serial correlation structure.</p>
            <table>
                <tr><td>Simulations</td><td>{mc.n_simulations:,}</td></tr>
                <tr><td>Confidence Level</td><td>{mc.confidence_level * 100.0:.1f}%</td></tr>
                <tr><td>5% VaR Sharpe Ratio</td><td>{mc.var_sharpe_5pct:.4f}</td></tr>
                <tr><td>P(Sharpe &le; 0)</td><td>{mc.prob_underperforming_rf * 100.0:.2f}%</td></tr>
                <tr><td>95% CI Worst Drawdown</td><td>{mc.max_drawdown_95ci * 100.0:.2f}%</td></tr>
            </table>
        </div>""")

        val_cards_section = f'<div class="grid">{"".join(val_cards)}</div>' if val_cards else ""

        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none';">
    <title>ATHENA Research Tearsheet — {esc_exp_id}</title>
    <style>
        :root {{
            --bg: #0F172A;
            --card-bg: #1E293B;
            --border: #334155;
            --text: #F8FAFC;
            --text-muted: #94A3B8;
            --accent: #38BDF8;
            --green: #10B981;
            --red: #EF4444;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background-color: var(--bg);
            color: var(--text);
            margin: 0;
            padding: 32px;
        }}
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 24px;
            padding-bottom: 16px;
            border-bottom: 1px solid var(--border);
        }}
        .header h1 {{ margin: 0; color: var(--accent); font-size: 24px; }}
        .badge {{
            background: {status_color};
            color: #FFF;
            font-weight: bold;
            padding: 6px 14px;
            border-radius: 6px;
            font-size: 14px;
        }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
            gap: 20px;
            margin-bottom: 24px;
        }}
        .card {{
            background: var(--card-bg);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 20px;
        }}
        .card h2 {{ margin-top: 0; color: var(--accent); font-size: 18px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 14px; }}
        th, td {{ padding: 10px; text-align: left; border-bottom: 1px solid var(--border); }}
        th {{ color: var(--text-muted); background: rgba(15, 23, 42, 0.5); }}
        .positive {{ color: var(--green); font-weight: bold; }}
        .negative {{ color: var(--red); font-weight: bold; }}
        .svg-container {{ width: 100%; overflow: hidden; }}
        .hash {{ font-family: monospace; font-size: 12px; color: var(--text-muted); word-break: break-all; }}
        @media print {{ body {{ background: #FFF; color: #000; }} .card {{ border: 1px solid #CCC; background: #FFF; }} }}
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h1>ATHENA v2 Quantitative Research Tearsheet</h1>
            <p style="color:var(--text-muted); margin:4px 0 0 0;">Experiment ID: <code>{esc_exp_id}</code></p>
        </div>
        <span class="badge">{status_badge}</span>
    </div>

    <div class="grid">
        <div class="card">
            <h2>Executive Summary</h2>
            <table>
                <tr><td>Symbol</td><td><code>{esc_sym}</code></td></tr>
                <tr><td>Timeframe</td><td><code>{esc_tf}</code></td></tr>
                <tr><td>Dataset Rows</td><td>{exec_s.row_count:,}</td></tr>
                <tr><td>Strategy</td><td><code>{esc_strat}</code></td></tr>
                <tr><td>Validation Method</td><td><code>{esc_val_method}</code></td></tr>
                <tr><td>Execution Runtime</td><td>{exec_s.execution_time_seconds:.2f}s</td></tr>
            </table>
        </div>

        <div class="card">
            <h2>Key Performance Indicators</h2>
            <table>
                <tr><td>Total Return</td><td class="{ 'positive' if perf_s.total_return >= 0 else 'negative' }">{perf_s.total_return * 100.0:.2f}%</td></tr>
                <tr><td>CAGR</td><td>{perf_s.cagr * 100.0:.2f}%</td></tr>
                <tr><td>Sharpe Ratio</td><td>{perf_s.sharpe_ratio:.2f}</td></tr>
                <tr><td>Sortino Ratio</td><td>{perf_s.sortino_ratio:.2f}</td></tr>
                <tr><td>Calmar Ratio</td><td>{perf_s.calmar_ratio:.2f}</td></tr>
                <tr><td>Profit Factor</td><td>{perf_s.profit_factor:.2f}</td></tr>
                <tr><td>Win Rate</td><td>{perf_s.win_rate * 100.0:.2f}%</td></tr>
                <tr><td>Expectancy</td><td>${perf_s.expectancy:,.2f}</td></tr>
                <tr><td>Max Drawdown</td><td class="negative">{perf_s.max_drawdown * 100.0:.2f}%</td></tr>
            </table>
        </div>
    </div>

    <div class="grid">
        <div class="card">
            <h2>Statistical Decision Gates</h2>
            <table>
                <tr><th>Hypothesis Gate</th><th>Score</th><th>Threshold</th><th>Status</th></tr>
                <tr><td>Probabilistic Sharpe Ratio (PSR)</td><td>{stat_s.probabilistic_sharpe_ratio:.4f}</td><td>0.9500</td><td>{'PASS' if stat_s.probabilistic_sharpe_ratio >= 0.95 else 'FAIL'}</td></tr>
                <tr><td>Deflated Sharpe Ratio (DSR)</td><td>{stat_s.deflated_sharpe_ratio:.4f}</td><td>0.9500</td><td>{'PASS' if stat_s.deflated_sharpe_ratio >= 0.95 else 'FAIL'}</td></tr>
            </table>
        </div>

        <div class="card">
            <h2>Risk & Tail Analysis</h2>
            <table>
                <tr><td>Value at Risk (VaR 95%)</td><td>{risk_s.var_95 * 100.0:.2f}%</td></tr>
                <tr><td>Conditional VaR (CVaR 95%)</td><td>{risk_s.cvar_95 * 100.0:.2f}%</td></tr>
                <tr><td>Return Skewness</td><td>{risk_s.skewness:.4f}</td></tr>
                <tr><td>Return Kurtosis</td><td>{risk_s.kurtosis:.4f}</td></tr>
                <tr><td>Max Winning Streak</td><td>{risk_s.max_consecutive_wins} trades</td></tr>
                <tr><td>Max Losing Streak</td><td>{risk_s.max_consecutive_losses} trades</td></tr>
            </table>
        </div>
    </div>

    {val_cards_section}

    <div class="grid">
        {''.join(charts_html)}
    </div>

    <div class="card">
        <h2>Top 5 Drawdown Episodes</h2>
        <table>
            <tr><th>Rank</th><th>Depth</th><th>Duration (Bars)</th><th>Peak Date</th><th>Valley Date</th><th>Recovery Date</th></tr>
            {''.join(dd_rows)}
        </table>
    </div>

    <div class="grid">
        <div class="card">
            <h2>Top Best Trades</h2>
            <table>
                <tr><th>Trade ID</th><th>Entry</th><th>Exit</th><th>PnL ($)</th><th>Return (%)</th></tr>
                {''.join(best_rows)}
            </table>
        </div>
        <div class="card">
            <h2>Top Worst Trades</h2>
            <table>
                <tr><th>Trade ID</th><th>Entry</th><th>Exit</th><th>PnL ($)</th><th>Return (%)</th></tr>
                {''.join(worst_rows)}
            </table>
        </div>
    </div>

    <div class="card" style="margin-top:24px;">
        <h2>Experiment Metadata & Integrity Digest</h2>
        <table>
            <tr><td>Git Commit Hash</td><td class="hash">{esc_commit}</td></tr>
            <tr><td>Dataset SHA256</td><td class="hash">{esc_ds_sha}</td></tr>
            <tr><td>Config SHA256</td><td class="hash">{esc_cfg_sha}</td></tr>
            <tr><td>Timestamp (UTC)</td><td>{esc_ts}</td></tr>
            <tr><td>Python Version</td><td>{esc_py}</td></tr>
            <tr><td>ATHENA Version</td><td>{esc_ath}</td></tr>
        </table>
    </div>
</body>
</html>"""
        return html_content


class JSONReportRenderer(AbstractReportRenderer):
    """Renders structured JSON report exports."""

    def render(self, data: EnhancedReportData) -> str:
        return json.dumps(data.model_dump(mode="json"), indent=2, default=str)
