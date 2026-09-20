"""Multi-Experiment Sweep Reporting Engine for ATHENA v2 (ENG-11 / ENG-12).

Generates standalone institutional tearsheets and summary reports for multi-experiment sweeps.
Embeds parameter sensitivity scatter plots and nominal Sharpe / DSR probabilistic diagnostic cards.
Enforces strict scientific integrity: DSR is displayed strictly as a probability in [0, 1].
"""

import base64
import html
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from athena.core.exceptions import ReportingError
from athena.orchestration.models import SweepResult
from athena.reporting.models import (
    SweepCandidateSummary,
    SweepReportData,
    VisualizationArtifact,
)
from athena.reporting.visualizer import SVGVisualizer


class SweepReportBuilder:
    """Constructs structured SweepReportData models from SweepResult containers."""

    def __init__(self, visualizer: SVGVisualizer | None = None) -> None:
        self.visualizer = visualizer or SVGVisualizer()

    def build(
        self,
        sweep_result: SweepResult,
        strategy_name: str = "MultiCandidateStrategy",
        symbol: str = "PORTFOLIO",
        timeframe: str = "1d",
    ) -> SweepReportData:
        """Assemble complete SweepReportData model.

        Args:
            sweep_result: Orchestrated SweepResult model.
            strategy_name: Target strategy name string.
            symbol: Target market data symbol.
            timeframe: Target bar timeframe.

        Returns:
            Validated SweepReportData instance.
        """
        trials = sweep_result.trials
        valid_trials = [t for t in trials if t.nominal_sharpe is not None and np.isfinite(t.nominal_sharpe)]

        # Sort valid trials by nominal Sharpe descending
        sorted_trials = sorted(valid_trials, key=lambda t: float(t.nominal_sharpe if t.nominal_sharpe is not None else -1e9), reverse=True)

        # Build candidate summaries
        top_candidates: list[SweepCandidateSummary] = []
        for rank, t in enumerate(sorted_trials[:20]):
            sr = float(t.nominal_sharpe if t.nominal_sharpe is not None else 0.0)
            metrics = t.metrics
            tot_ret = float(metrics.get("total_return", 0.0))
            max_dd = float(metrics.get("max_drawdown", 0.0))
            win_rate = float(metrics.get("win_rate", 0.0))

            is_best = (t.trial_id == sweep_result.best_trial_id) or (rank == 0)
            top_candidates.append(
                SweepCandidateSummary(
                    candidate_id=t.trial_id,
                    params=t.parameters,
                    sharpe_ratio=sr,
                    total_return=tot_ret,
                    max_drawdown=max_dd,
                    win_rate=win_rate,
                    is_pareto_optimal=False,
                    is_best=is_best,
                )
            )

        # Statistical aggregates across valid trials
        sharpes = [float(t.nominal_sharpe) for t in valid_trials if t.nominal_sharpe is not None]
        mean_sr = float(np.mean(sharpes)) if sharpes else 0.0
        std_sr = float(np.std(sharpes)) if sharpes else 0.0
        best_sr = float(sweep_result.best_nominal_sharpe) if sweep_result.best_nominal_sharpe is not None else (max(sharpes) if sharpes else 0.0)
        dsr_prob = float(sweep_result.best_dsr) if sweep_result.best_dsr is not None else 0.0
        sharpe_var = float(sweep_result.sharpe_variance) if sweep_result.sharpe_variance is not None else (float(np.var(sharpes)) if len(sharpes) > 1 else 0.0)

        # Best candidate params
        best_candidate_params: dict[str, Any] = {}
        for t in trials:
            if t.trial_id == sweep_result.best_trial_id:
                best_candidate_params = t.parameters
                break
        if not best_candidate_params and sorted_trials:
            best_candidate_params = sorted_trials[0].parameters

        # Visualizations
        visualizations: list[VisualizationArtifact] = []

        # 1. Parameter Sensitivity Scatter
        # Detect parameter with maximum variation
        param_keys = list(best_candidate_params.keys()) if best_candidate_params else []
        selected_param = "param"
        for k in param_keys:
            vals = {str(t.parameters.get(k)) for t in valid_trials if k in t.parameters}
            if len(vals) > 1:
                selected_param = k
                break

        param_values: list[Any] = []
        trial_sharpes: list[float | None] = []
        trial_statuses: list[str] = []

        for t in trials:
            if selected_param in t.parameters:
                pval = t.parameters[selected_param]
                param_values.append(pval)
                trial_sharpes.append(t.nominal_sharpe)
                trial_statuses.append(str(t.status.value if hasattr(t.status, "value") else t.status))

        scatter_svg = self.visualizer.generate_sweep_parameter_scatter_svg(
            param_values=param_values,
            sharpes=trial_sharpes,
            statuses=trial_statuses,
            param_name=selected_param,
        )
        scatter_b64 = f"data:image/svg+xml;base64,{base64.b64encode(scatter_svg.encode('utf-8')).decode('ascii')}"
        visualizations.append(
            VisualizationArtifact(
                name="sweep_parameter_scatter",
                title=f"Parameter Sensitivity ({selected_param} vs Nominal Sharpe)",
                svg_content=scatter_svg,
                base64_uri=scatter_b64,
            )
        )

        # 2. DSR Probabilistic Diagnostic Card
        dsr_status_str = sweep_result.diagnostic or ("RELIABLE (N >= 30)" if sweep_result.dsr_reliable else "UNRELIABLE (Insufficient Sample)")
        dsr_svg = self.visualizer.generate_sweep_dsr_diagnostic_svg(
            best_nominal_sharpe=sweep_result.best_nominal_sharpe,
            best_dsr=sweep_result.best_dsr,
            trials_count=sweep_result.trials_count,
            n_valid_sharpe=sweep_result.n_valid_sharpe,
            sharpe_variance=sweep_result.sharpe_variance,
            dsr_reliable=sweep_result.dsr_reliable,
            diagnostic=sweep_result.diagnostic,
        )
        dsr_b64 = f"data:image/svg+xml;base64,{base64.b64encode(dsr_svg.encode('utf-8')).decode('ascii')}"
        visualizations.append(
            VisualizationArtifact(
                name="sweep_dsr_diagnostic",
                title="Nominal Sharpe / DSR Probabilistic Diagnostic",
                svg_content=dsr_svg,
                base64_uri=dsr_b64,
            )
        )

        return SweepReportData(
            sweep_id=sweep_result.sweep_id,
            timestamp_utc=datetime.now(UTC).isoformat(),
            strategy_name=strategy_name,
            symbol=symbol,
            timeframe=timeframe,
            search_type=sweep_result.search_type,
            total_candidates_evaluated=sweep_result.n_attempted,
            valid_sharpe_candidates=sweep_result.n_valid_sharpe,
            best_candidate_id=str(sweep_result.best_trial_id or "NONE"),
            best_candidate_params=best_candidate_params,
            best_nominal_sharpe=best_sr,
            mean_sharpe=mean_sr,
            std_sharpe=std_sr,
            sharpe_variance=sharpe_var,
            dsr_probability=dsr_prob,
            dsr_reliable=sweep_result.dsr_reliable,
            dsr_status=dsr_status_str,
            top_candidates=top_candidates,
            visualizations=visualizations,
        )


class SweepReportGenerator:
    """Generates standalone HTML, Markdown, and JSON tearsheet reports for multi-experiment sweeps."""

    def __init__(self, builder: SweepReportBuilder | None = None) -> None:
        self.builder = builder or SweepReportBuilder()

    def generate_html_report(self, data: SweepReportData, output_path: str | Path) -> Path:
        """Render standalone responsive HTML tearsheet for multi-experiment sweep."""
        file_path = Path(output_path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            esc_sweep_id = html.escape(str(data.sweep_id), quote=True)
            esc_strat = html.escape(str(data.strategy_name), quote=True)
            esc_sym = html.escape(str(data.symbol), quote=True)
            esc_tf = html.escape(str(data.timeframe), quote=True)
            esc_search = html.escape(str(data.search_type), quote=True)
            esc_best_id = html.escape(str(data.best_candidate_id), quote=True)
            esc_dsr_status = html.escape(str(data.dsr_status), quote=True)

            sig_color = "#10B981" if data.dsr_probability >= 0.95 else "#EF4444"
            sig_badge = "PASS" if data.dsr_probability >= 0.95 else "FAIL"

            charts_html: list[str] = []
            for viz in data.visualizations:
                charts_html.append(
                    f'<div class="card chart-card"><h2>{html.escape(viz.title, quote=True)}</h2><div class="svg-container">{viz.svg_content}</div></div>'
                )

            # Candidates rows
            cand_rows: list[str] = []
            for rank, c in enumerate(data.top_candidates):
                badge = ' <span class="badge-best">BEST</span>' if c.is_best else ""
                params_str = ", ".join(f"{k}={v}" for k, v in c.params.items())
                cand_rows.append(
                    f"<tr><td>{rank + 1}</td>"
                    f"<td><code>{html.escape(c.candidate_id, quote=True)}</code>{badge}</td>"
                    f"<td><code>{html.escape(params_str, quote=True)}</code></td>"
                    f"<td class=\"{'positive' if c.sharpe_ratio >= 0 else 'negative'}\">{c.sharpe_ratio:.4f}</td>"
                    f"<td class=\"{'positive' if c.total_return >= 0 else 'negative'}\">{c.total_return * 100.0:.2f}%</td>"
                    f"<td class=\"negative\">{c.max_drawdown * 100.0:.2f}%</td>"
                    f"<td>{c.win_rate * 100.0:.2f}%</td></tr>"
                )

            html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none';">
    <title>ATHENA Sweep Tearsheet — {esc_sweep_id}</title>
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
            --amber: #F59E0B;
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
            background: {sig_color};
            color: #FFF;
            font-weight: bold;
            padding: 6px 14px;
            border-radius: 6px;
            font-size: 14px;
        }}
        .badge-best {{
            background: var(--amber);
            color: #000;
            font-size: 10px;
            font-weight: bold;
            padding: 2px 6px;
            border-radius: 4px;
            margin-left: 6px;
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
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h1>ATHENA Multi-Experiment Sweep Tearsheet</h1>
            <p style="color:var(--text-muted); margin:4px 0 0 0;">Sweep ID: <code>{esc_sweep_id}</code> | Method: <code>{esc_search}</code></p>
        </div>
        <span class="badge">DSR: {sig_badge} ({data.dsr_probability:.4f})</span>
    </div>

    <div class="grid">
        <div class="card">
            <h2>Sweep Overview</h2>
            <table>
                <tr><td>Strategy</td><td><code>{esc_strat}</code></td></tr>
                <tr><td>Symbol / Timeframe</td><td><code>{esc_sym}</code> / <code>{esc_tf}</code></td></tr>
                <tr><td>Candidates Evaluated</td><td>{data.total_candidates_evaluated:,}</td></tr>
                <tr><td>Valid Sharpe Candidates</td><td>{data.valid_sharpe_candidates:,}</td></tr>
                <tr><td>Best Candidate ID</td><td><code>{esc_best_id}</code></td></tr>
            </table>
        </div>

        <div class="card">
            <h2>Optimization & Statistical Defense</h2>
            <table>
                <tr><td>Best Nominal Sharpe</td><td class="positive">{data.best_nominal_sharpe:.4f}</td></tr>
                <tr><td>Mean Candidate Sharpe</td><td>{data.mean_sharpe:.4f}</td></tr>
                <tr><td>Sharpe Std Dev</td><td>{data.std_sharpe:.4f}</td></tr>
                <tr><td>DSR Probability</td><td class="{'positive' if data.dsr_probability >= 0.95 else 'negative'}">{data.dsr_probability:.4f}</td></tr>
                <tr><td>DSR Reliability Status</td><td><code>{esc_dsr_status}</code></td></tr>
            </table>
        </div>
    </div>

    <div class="grid">
        {''.join(charts_html)}
    </div>

    <div class="card">
        <h2>Top 20 Evaluated Candidates</h2>
        <table>
            <tr><th>#</th><th>Candidate ID</th><th>Parameters</th><th>Nominal Sharpe</th><th>Total Return</th><th>Max Drawdown</th><th>Win Rate</th></tr>
            {''.join(cand_rows)}
        </table>
    </div>
</body>
</html>"""
            file_path.write_text(html_doc, encoding="utf-8")
            return file_path.resolve()
        except Exception as err:
            raise ReportingError(f"Failed to generate sweep HTML tearsheet at {output_path}: {err}") from err

    def generate_markdown_report(self, data: SweepReportData, output_path: str | Path) -> Path:
        """Render comprehensive Markdown report for multi-experiment sweep."""
        file_path = Path(output_path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            sig_badge = "PASS" if data.dsr_probability >= 0.95 else "FAIL"

            lines = [
                "# ATHENA Multi-Experiment Sweep Report",
                "",
                "> [!NOTE]",
                f"> **Sweep ID**: `{data.sweep_id}` | **Search**: `{data.search_type}` | **DSR Status**: `{sig_badge}` ({data.dsr_probability:.4f})",
                "",
                "## 1. Sweep Summary",
                "",
                "| Parameter | Value |",
                "|---|---|",
                f"| **Strategy** | `{data.strategy_name}` |",
                f"| **Symbol / Timeframe** | `{data.symbol}` / `{data.timeframe}` |",
                f"| **Total Candidates Evaluated** | {data.total_candidates_evaluated:,} |",
                f"| **Valid Sharpe Candidates** | {data.valid_sharpe_candidates:,} |",
                f"| **Best Candidate ID** | `{data.best_candidate_id}` |",
                f"| **Best Nominal Sharpe** | {data.best_nominal_sharpe:.4f} |",
                f"| **Mean Candidate Sharpe** | {data.mean_sharpe:.4f} |",
                f"| **Sharpe Std Dev** | {data.std_sharpe:.4f} |",
                f"| **DSR Probability** | {data.dsr_probability:.4f} |",
                f"| **DSR Reliability Status** | `{data.dsr_status}` |",
                "",
                "## 2. Visualizations",
                "",
            ]

            for viz in data.visualizations:
                lines.extend([
                    f"### {viz.title}",
                    "",
                    f"![{viz.title}]({viz.base64_uri})",
                    "",
                ])

            lines.extend([
                "## 3. Top Candidates",
                "",
                "| Rank | Candidate ID | Nominal Sharpe | Total Return | Max Drawdown | Win Rate |",
                "|---|---|---|---|---|---|",
            ])

            for rank, c in enumerate(data.top_candidates):
                star = " ★" if c.is_best else ""
                lines.append(
                    f"| {rank + 1} | `{c.candidate_id}`{star} | {c.sharpe_ratio:.4f} | {c.total_return * 100.0:.2f}% | {c.max_drawdown * 100.0:.2f}% | {c.win_rate * 100.0:.2f}% |"
                )

            lines.append("")
            file_path.write_text("\n".join(lines), encoding="utf-8")
            return file_path.resolve()
        except Exception as err:
            raise ReportingError(f"Failed to generate sweep Markdown report at {output_path}: {err}") from err

    def generate_json_report(self, data: SweepReportData, output_path: str | Path) -> Path:
        """Render JSON report export for multi-experiment sweep."""
        file_path = Path(output_path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(json.dumps(data.model_dump(mode="json"), indent=2, default=str), encoding="utf-8")
            return file_path.resolve()
        except Exception as err:
            raise ReportingError(f"Failed to generate sweep JSON report at {output_path}: {err}") from err

    def generate_sweep_reports(
        self,
        sweep_result: SweepResult,
        output_dir: str | Path,
        strategy_name: str = "MultiCandidateStrategy",
        symbol: str = "PORTFOLIO",
        timeframe: str = "1d",
    ) -> dict[str, Path]:
        """Generate HTML, Markdown, and JSON sweep tearsheet reports.

        Args:
            sweep_result: Orchestrated SweepResult instance.
            output_dir: Target output directory.
            strategy_name: Target strategy name.
            symbol: Target symbol.
            timeframe: Target timeframe.

        Returns:
            Dictionary mapping artifact names ('tearsheet_html', 'report_md', 'report_json') to written paths.
        """
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        report_data = self.builder.build(
            sweep_result=sweep_result,
            strategy_name=strategy_name,
            symbol=symbol,
            timeframe=timeframe,
        )

        html_path = out_path / "sweep_tearsheet.html"
        md_path = out_path / "sweep_report.md"
        json_path = out_path / "sweep_report.json"

        self.generate_html_report(report_data, html_path)
        self.generate_markdown_report(report_data, md_path)
        self.generate_json_report(report_data, json_path)

        return {
            "tearsheet_html": html_path.resolve(),
            "report_md": md_path.resolve(),
            "report_json": json_path.resolve(),
        }
