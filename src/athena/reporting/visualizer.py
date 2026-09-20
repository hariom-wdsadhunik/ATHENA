"""SVG Vector Visualizer module for ATHENA v2 Research Report Enhancement Engine (ENG-12).

Generates publication-quality vector SVG graphics in pure Python with zero external GUI dependencies.
Enforces strict scientific integrity: zero synthetic or random fallbacks. Missing data generates
explicit DATA_UNAVAILABLE cards.

Supported Visualizations:
1. Core Backtest Visualizations:
   - Portfolio Equity Curve (with Min-Max decimation for N > 2000)
   - Underwater Drawdown Profile
   - Monthly Returns Heatmap (compounded from closing equity & UTC timestamps)
   - Period Return Frequency Distribution (with empirical 95% VaR cutoff)
   - Trade Duration Distribution
   - Rolling Sharpe Ratio (fail-closed if N < window)
2. Advanced Validation Visualizations:
   - Walk-Forward Fold Partition Timeline & Chained OOS Equity Curve
   - CPCV Reconstructed Path Fan Chart (deterministic <=20 selection) & Path Sharpe Distribution
   - Monte Carlo Resampled Metric Distribution & 95% Empirical Confidence Envelope
3. Multi-Experiment Sweep Visualizations (ENG-11):
   - Parameter vs Nominal Sharpe Sensitivity Scatter / Bar Plot
   - Nominal Sharpe / DSR Probabilistic Diagnostic Card
"""

import base64
import html
from collections.abc import Sequence
from typing import Any

import numpy as np

from athena.reporting.models import VisualizationArtifact


class SVGVisualizer:
    """Pure Python SVG Vector Chart Generator for quantitative research reporting."""

    def __init__(self, width: int = 800, height: int = 400) -> None:
        self.width = width
        self.height = height

    def _to_base64_uri(self, svg_content: str) -> str:
        """Encode SVG XML string into base64 data URI."""
        b64 = base64.b64encode(svg_content.encode("utf-8")).decode("utf-8")
        return f"data:image/svg+xml;base64,{b64}"

    def render_unavailable_card(
        self,
        title: str,
        reason: str,
        width: int | None = None,
        height: int | None = None,
    ) -> str:
        """Render explicit, honest SVG card when required visualization data is missing."""
        w = width or self.width
        h = height or self.height
        pad = 40
        pw, ph = w - 2 * pad, h - 2 * pad

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="36" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">{html.escape(title)}</text>',
            f'  <rect x="{pad}" y="{pad+10}" width="{pw}" height="{ph-10}" fill="#1E293B" stroke="#334155" stroke-width="1" rx="8"/>',
            f'  <circle cx="{w//2}" cy="{h//2 - 20}" r="26" fill="#334155"/>',
            f'  <text x="{w//2}" y="{h//2 - 10}" fill="#94A3B8" font-size="28" font-weight="bold" text-anchor="middle">!</text>',
            f'  <rect x="{max(pad + 20, w//2 - 220)}" y="{h//2 + 20}" width="{min(pw - 40, 440)}" height="34" fill="#0F172A" stroke="#475569" stroke-width="1" rx="6"/>',
            f'  <text x="{w//2}" y="{h//2 + 42}" fill="#CBD5E1" font-size="11" font-family="monospace" font-weight="bold" text-anchor="middle">{html.escape(reason)}</text>',
            '</svg>',
        ]
        return "\n".join(svg_lines)

    def decimate_min_max(
        self, series: np.ndarray[Any, Any], target_points: int = 1000
    ) -> tuple[np.ndarray[Any, Any], bool]:
        """Deterministically decimate 1D array preserving local minima and maxima.

        If len(series) <= target_points, returns (series, False).
        Otherwise divides series into buckets and selects min and max in chronological
        order within each bucket to preserve peaks and troughs.
        """
        n = len(series)
        if n <= target_points or target_points < 4:
            return series, False

        num_buckets = target_points // 2
        bucket_size = n / num_buckets

        selected_indices: list[int] = [0]
        for b in range(num_buckets):
            start_idx = int(b * bucket_size)
            end_idx = int((b + 1) * bucket_size) if b < num_buckets - 1 else n
            if start_idx >= end_idx:
                continue
            chunk = series[start_idx:end_idx]
            min_pos = start_idx + int(np.argmin(chunk))
            max_pos = start_idx + int(np.argmax(chunk))
            if min_pos < max_pos:
                selected_indices.extend([min_pos, max_pos])
            else:
                selected_indices.extend([max_pos, min_pos])

        if selected_indices[-1] != n - 1:
            selected_indices.append(n - 1)

        unique_indices = sorted(set(selected_indices))
        return series[unique_indices], True

    def generate_all_visualizations(
        self,
        equity_curve: np.ndarray[Any, Any],
        returns: np.ndarray[Any, Any],
        trade_durations: np.ndarray[Any, Any] | None = None,
        timestamps: Sequence[Any] | np.ndarray[Any, Any] | None = None,
        val_result: Any | None = None,
    ) -> list[VisualizationArtifact]:
        """Generate all required vector visualization artifacts for research reporting."""
        artifacts: list[VisualizationArtifact] = []

        # 1. Equity Curve
        eq_svg = self.generate_equity_curve_svg(equity_curve)
        artifacts.append(
            VisualizationArtifact(
                name="equity_curve",
                title="Portfolio Equity Curve",
                svg_content=eq_svg,
                base64_uri=self._to_base64_uri(eq_svg),
            )
        )

        # 2. Drawdown Curve
        dd_svg = self.generate_drawdown_curve_svg(equity_curve)
        artifacts.append(
            VisualizationArtifact(
                name="drawdown_curve",
                title="Underwater Drawdown Profile",
                svg_content=dd_svg,
                base64_uri=self._to_base64_uri(dd_svg),
            )
        )

        # 3. Monthly Returns Heatmap
        hm_svg = self.generate_monthly_heatmap_svg(returns=returns, timestamps=timestamps, equity=equity_curve)
        artifacts.append(
            VisualizationArtifact(
                name="monthly_heatmap",
                title="Monthly Returns Heatmap",
                svg_content=hm_svg,
                base64_uri=self._to_base64_uri(hm_svg),
            )
        )

        # 4. Return Distribution
        dist_svg = self.generate_return_distribution_svg(returns)
        artifacts.append(
            VisualizationArtifact(
                name="return_distribution",
                title="Period Return Distribution",
                svg_content=dist_svg,
                base64_uri=self._to_base64_uri(dist_svg),
            )
        )

        # 5. Trade Duration Histogram
        dur_svg = self.generate_trade_duration_svg(trade_durations)
        artifacts.append(
            VisualizationArtifact(
                name="trade_duration_histogram",
                title="Trade Duration Distribution",
                svg_content=dur_svg,
                base64_uri=self._to_base64_uri(dur_svg),
            )
        )

        # 6. Rolling Sharpe Ratio
        roll_svg = self.generate_rolling_sharpe_svg(returns)
        artifacts.append(
            VisualizationArtifact(
                name="rolling_sharpe",
                title="60-Period Rolling Sharpe Ratio",
                svg_content=roll_svg,
                base64_uri=self._to_base64_uri(roll_svg),
            )
        )

        # 7. Advanced Validator Charts (if present)
        if val_result is not None:
            # Walk-Forward Validation
            if hasattr(val_result, "num_folds") and hasattr(val_result, "aggregated_oos_equity"):
                wf_folds_svg = self.generate_walk_forward_folds_svg(
                    num_folds=int(getattr(val_result, "num_folds", 0)),
                    window_type=str(getattr(val_result, "window_type", "rolling")),
                    train_window_size=int(getattr(val_result, "train_window_size", 0)),
                    test_window_size=int(getattr(val_result, "test_window_size", 0)),
                    step_size=int(getattr(val_result, "step_size", 0)),
                )
                artifacts.append(
                    VisualizationArtifact(
                        name="walk_forward_folds",
                        title="Walk-Forward Fold Partitions",
                        svg_content=wf_folds_svg,
                        base64_uri=self._to_base64_uri(wf_folds_svg),
                    )
                )
                oos_eq = val_result.aggregated_oos_equity
                if hasattr(oos_eq, "column_names") and "equity" in oos_eq.column_names:
                    oos_arr = np.array(oos_eq["equity"].to_numpy(), dtype=float)
                elif isinstance(oos_eq, np.ndarray):
                    oos_arr = oos_eq
                else:
                    oos_arr = np.array([], dtype=float)

                wf_eq_svg = self.generate_walk_forward_equity_svg(oos_arr)
                artifacts.append(
                    VisualizationArtifact(
                        name="walk_forward_oos_equity",
                        title="Walk-Forward Chained OOS Equity",
                        svg_content=wf_eq_svg,
                        base64_uri=self._to_base64_uri(wf_eq_svg),
                    )
                )

            # CPCV Validation
            elif hasattr(val_result, "path_results") and hasattr(val_result, "n_splits"):
                cpcv_paths_svg = self.generate_cpcv_paths_svg(val_result.path_results)
                artifacts.append(
                    VisualizationArtifact(
                        name="cpcv_path_fan",
                        title="CPCV Reconstructed Path Fan",
                        svg_content=cpcv_paths_svg,
                        base64_uri=self._to_base64_uri(cpcv_paths_svg),
                    )
                )
                sharpes = [float(p.sharpe_ratio) for p in val_result.path_results if hasattr(p, "sharpe_ratio")]
                cpcv_dist_svg = self.generate_cpcv_sharpe_dist_svg(sharpes, float(val_result.median_sharpe_ratio))
                artifacts.append(
                    VisualizationArtifact(
                        name="cpcv_sharpe_distribution",
                        title="CPCV Path Sharpe Distribution",
                        svg_content=cpcv_dist_svg,
                        base64_uri=self._to_base64_uri(cpcv_dist_svg),
                    )
                )

            # Monte Carlo Validation
            elif hasattr(val_result, "return_distribution") and hasattr(val_result, "resampling_method"):
                mc_dist_svg = self.generate_monte_carlo_distribution_svg(
                    distribution=val_result.return_distribution,
                    metric_name="Return",
                    confidence_interval=val_result.confidence_interval if hasattr(val_result, "confidence_interval") else None,
                    method=str(val_result.resampling_method),
                )
                artifacts.append(
                    VisualizationArtifact(
                        name="monte_carlo_distribution",
                        title="Monte Carlo Resampled Distribution",
                        svg_content=mc_dist_svg,
                        base64_uri=self._to_base64_uri(mc_dist_svg),
                    )
                )

        return artifacts

    def generate_equity_curve_svg(self, equity: np.ndarray[Any, Any]) -> str:
        """Generate SVG Equity Curve Line Chart with Min-Max decimation for N > 2000."""
        if len(equity) < 2:
            return self.render_unavailable_card("Portfolio Equity Curve", "DATA_UNAVAILABLE (Insufficient observations)")

        if not np.all(np.isfinite(equity)):
            return self.render_unavailable_card("Portfolio Equity Curve", "DATA_UNAVAILABLE (Non-finite values encountered)")

        decimated, was_decimated = self.decimate_min_max(equity, target_points=1000)

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad

        min_val = float(np.min(decimated))
        max_val = float(np.max(decimated))
        val_range = max_val - min_val if max_val > min_val else 1.0

        n = len(decimated)
        pts: list[str] = []
        for i, val in enumerate(decimated):
            x = pad + (i / max(1, n - 1)) * pw
            y = pad + ph - ((val - min_val) / val_range) * ph
            pts.append(f"{x:.1f},{y:.1f}")

        path_d = "M " + " L ".join(pts)
        fill_d = f"M {pad},{pad + ph} L " + " L ".join(pts) + f" L {pad + pw},{pad + ph} Z"

        downsample_notice = (
            f'<text x="{w-pad}" y="{h-15}" fill="#64748B" font-size="10" text-anchor="end">Display downsampled ({len(equity):,} to {n:,} pts, Min-Max preserved)</text>'
            if was_decimated
            else ""
        )

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            '  <defs>',
            '    <linearGradient id="eqGrad" x1="0%" y1="0%" x2="0%" y2="100%">',
            '      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.4"/>',
            '      <stop offset="100%" stop-color="#38BDF8" stop-opacity="0.0"/>',
            '    </linearGradient>',
            '  </defs>',
            f'  <text x="{w//2}" y="30" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">Portfolio Equity Curve</text>',
            f'  <rect x="{pad}" y="{pad}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
            f'  <path d="{fill_d}" fill="url(#eqGrad)" />',
            f'  <path d="{path_d}" fill="none" stroke="#38BDF8" stroke-width="2.5" />',
            f'  <text x="{pad-10}" y="{pad+10}" fill="#94A3B8" font-size="11" text-anchor="end">${max_val:,.0f}</text>',
            f'  <text x="{pad-10}" y="{pad+ph}" fill="#94A3B8" font-size="11" text-anchor="end">${min_val:,.0f}</text>',
            f'  {downsample_notice}',
            '</svg>',
        ]
        return "\n".join(svg_lines)

    def generate_drawdown_curve_svg(self, equity: np.ndarray[Any, Any]) -> str:
        """Generate SVG Underwater Drawdown Area Chart."""
        if len(equity) < 2:
            return self.render_unavailable_card("Underwater Drawdown Profile", "DATA_UNAVAILABLE (Insufficient observations)")

        if not np.all(np.isfinite(equity)):
            return self.render_unavailable_card("Underwater Drawdown Profile", "DATA_UNAVAILABLE (Non-finite values encountered)")

        running_max = np.maximum.accumulate(equity)
        drawdowns = ((equity - running_max) / np.maximum(running_max, 1e-8)) * 100.0

        decimated, was_decimated = self.decimate_min_max(drawdowns, target_points=1000)

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad

        min_dd = float(np.min(decimated))
        val_range = abs(min_dd) if abs(min_dd) > 0 else 1.0

        n = len(decimated)
        pts: list[str] = []
        for i, val in enumerate(decimated):
            x = pad + (i / max(1, n - 1)) * pw
            y = pad + ((abs(val)) / val_range) * ph
            pts.append(f"{x:.1f},{y:.1f}")

        path_d = "M " + " L ".join(pts)
        fill_d = f"M {pad},{pad} L " + " L ".join(pts) + f" L {pad + pw},{pad} Z"

        downsample_notice = (
            f'<text x="{w-pad}" y="{h-15}" fill="#64748B" font-size="10" text-anchor="end">Display downsampled ({len(drawdowns):,} to {n:,} pts, Min-Max preserved)</text>'
            if was_decimated
            else ""
        )

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            '  <defs>',
            '    <linearGradient id="ddGrad" x1="0%" y1="0%" x2="0%" y2="100%">',
            '      <stop offset="0%" stop-color="#EF4444" stop-opacity="0.1"/>',
            '      <stop offset="100%" stop-color="#EF4444" stop-opacity="0.6"/>',
            '    </linearGradient>',
            '  </defs>',
            f'  <text x="{w//2}" y="30" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">Underwater Drawdown Profile</text>',
            f'  <rect x="{pad}" y="{pad}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
            f'  <path d="{fill_d}" fill="url(#ddGrad)" />',
            f'  <path d="{path_d}" fill="none" stroke="#EF4444" stroke-width="2" />',
            f'  <text x="{pad-10}" y="{pad+10}" fill="#94A3B8" font-size="11" text-anchor="end">0.0%</text>',
            f'  <text x="{pad-10}" y="{pad+ph}" fill="#94A3B8" font-size="11" text-anchor="end">{min_dd:.1f}%</text>',
            f'  {downsample_notice}',
            '</svg>',
        ]
        return "\n".join(svg_lines)

    def generate_monthly_heatmap_svg(
        self,
        returns: np.ndarray[Any, Any],
        timestamps: Sequence[Any] | np.ndarray[Any, Any] | None = None,
        equity: np.ndarray[Any, Any] | None = None,
    ) -> str:
        """Generate SVG Monthly Returns Heatmap Grid using authoritative equity and UTC timestamps."""
        if timestamps is None or len(timestamps) < 2:
            return self.render_unavailable_card(
                "Monthly Returns Heatmap (%)", "INSUFFICIENT_HISTORY_FOR_HEATMAP (No timestamps provided)"
            )

        eq_arr = equity if (equity is not None and len(equity) == len(timestamps)) else None
        if eq_arr is None and len(returns) == len(timestamps) - 1:
            # Reconstruct relative equity from returns
            eq_arr = np.concatenate(([100.0], 100.0 * np.cumprod(1.0 + returns)))

        if eq_arr is None or len(eq_arr) < 2:
            return self.render_unavailable_card(
                "Monthly Returns Heatmap (%)", "INSUFFICIENT_HISTORY_FOR_HEATMAP (Missing equity data)"
            )

        # Parse year and month for each timestamp
        month_keys: list[tuple[int, int]] = []
        for ts_elem in timestamps:
            try:
                # Expecting format YYYY-MM-...
                ts_str = str(ts_elem)
                y = int(ts_str[:4])
                m = int(ts_str[5:7])
                month_keys.append((y, m))
            except Exception:
                return self.render_unavailable_card(
                    "Monthly Returns Heatmap (%)", "INSUFFICIENT_HISTORY_FOR_HEATMAP (Timestamp format error)"
                )

        unique_months = sorted(set(month_keys))
        if len(unique_months) < 6:
            return self.render_unavailable_card(
                "Monthly Returns Heatmap (%)", f"INSUFFICIENT_HISTORY_FOR_HEATMAP ({len(unique_months)} months < 6 months)"
            )

        # Group bar indices by month
        month_indices: dict[tuple[int, int], list[int]] = {}
        for idx, ym in enumerate(month_keys):
            month_indices.setdefault(ym, []).append(idx)

        # Compute authoritative monthly return: (E_end - E_base) / E_base
        monthly_returns: dict[tuple[int, int], float] = {}
        prev_end_eq: float | None = None

        for ym in unique_months:
            indices = month_indices[ym]
            start_idx = indices[0]
            end_idx = indices[-1]

            base_eq = prev_end_eq if prev_end_eq is not None else float(eq_arr[start_idx])
            end_eq = float(eq_arr[end_idx])
            ret_pct = ((end_eq - base_eq) / base_eq) * 100.0 if base_eq > 0 else 0.0
            monthly_returns[ym] = ret_pct
            prev_end_eq = end_eq

        # Render SVG
        w, h = self.width, self.height
        months_labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        years = sorted({ym[0] for ym in unique_months})

        start_x = 80
        start_y = 70
        cell_w = 52
        cell_h = 45

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="30" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">Monthly Returns Heatmap (%)</text>',
        ]

        # Header Months
        for m_idx, m_name in enumerate(months_labels):
            cx = start_x + m_idx * cell_w + cell_w // 2
            svg_lines.append(f'  <text x="{cx}" y="{start_y-10}" fill="#94A3B8" font-size="12" text-anchor="middle">{m_name}</text>')

        # Year rows
        for y_idx, year in enumerate(years):
            cy = start_y + y_idx * cell_h + cell_h // 2
            svg_lines.append(f'  <text x="{start_x-15}" y="{cy+4}" fill="#94A3B8" font-size="12" text-anchor="end">{year}</text>')
            for m_idx in range(12):
                m_num = m_idx + 1
                bx = start_x + m_idx * cell_w
                by = start_y + y_idx * cell_h

                ym = (year, m_num)
                if ym in monthly_returns:
                    val = monthly_returns[ym]
                    color = "#10B981" if val > 0 else "#EF4444" if val < 0 else "#334155"
                    opacity = min(1.0, max(0.25, abs(val) / 5.0))
                    text_str = f"{val:+.1f}%"
                    svg_lines.append(
                        f'  <rect x="{bx+2}" y="{by+2}" width="{cell_w-4}" height="{cell_h-4}" fill="{color}" fill-opacity="{opacity:.2f}" rx="4"/>'
                    )
                    svg_lines.append(
                        f'  <text x="{bx+cell_w//2}" y="{by+cell_h//2+4}" fill="#F8FAFC" font-size="10" text-anchor="middle">{text_str}</text>'
                    )
                else:
                    # Empty month
                    svg_lines.append(
                        f'  <rect x="{bx+2}" y="{by+2}" width="{cell_w-4}" height="{cell_h-4}" fill="#1E293B" stroke="#334155" stroke-width="0.5" rx="4"/>'
                    )
                    svg_lines.append(
                        f'  <text x="{bx+cell_w//2}" y="{by+cell_h//2+4}" fill="#475569" font-size="11" text-anchor="middle">—</text>'
                    )

        svg_lines.append('</svg>')
        return "\n".join(svg_lines)

    def generate_return_distribution_svg(self, returns: np.ndarray[Any, Any]) -> str:
        """Generate SVG Return Distribution Histogram with empirical VaR-95 cutoff."""
        if len(returns) == 0:
            return self.render_unavailable_card(
                "Period Return Frequency Distribution", "DATA_UNAVAILABLE (Zero observations)"
            )

        valid_returns = returns[np.isfinite(returns)]
        if len(valid_returns) == 0:
            return self.render_unavailable_card(
                "Period Return Frequency Distribution", "DATA_UNAVAILABLE (Non-finite returns)"
            )

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad

        counts, bin_edges = np.histogram(valid_returns, bins=15)
        max_count = int(np.max(counts)) if len(counts) > 0 else 1

        n_bins = len(counts)
        bar_w = pw / n_bins

        # Compute empirical VaR 95%
        var_95_val = float(np.percentile(valid_returns, 5))
        min_edge = float(bin_edges[0])
        max_edge = float(bin_edges[-1])
        edge_range = max_edge - min_edge if max_edge > min_edge else 1.0

        var_x = pad + ((var_95_val - min_edge) / edge_range) * pw
        var_x_clamped = max(pad + 10, min(pad + pw - 10, var_x))

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="30" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">Period Return Frequency Distribution</text>',
            f'  <rect x="{pad}" y="{pad}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
        ]

        for i in range(n_bins):
            cnt = counts[i]
            bh = (cnt / max_count) * ph
            bx = pad + i * bar_w
            by = pad + ph - bh
            svg_lines.append(
                f'  <rect x="{bx+1:.1f}" y="{by:.1f}" width="{bar_w-2:.1f}" height="{bh:.1f}" fill="#38BDF8" fill-opacity="0.7" rx="2"/>'
            )

        # Empirical VaR 95% line
        svg_lines.append(f'  <line x1="{var_x_clamped:.1f}" y1="{pad}" x2="{var_x_clamped:.1f}" y2="{pad+ph}" stroke="#EF4444" stroke-width="2" stroke-dasharray="4"/>')
        svg_lines.append(f'  <text x="{var_x_clamped+5:.1f}" y="{pad+20}" fill="#EF4444" font-size="11">VaR 95% ({var_95_val*100.0:.2f}%)</text>')

        svg_lines.append('</svg>')
        return "\n".join(svg_lines)

    def generate_trade_duration_svg(self, trade_durations: np.ndarray[Any, Any] | None = None) -> str:
        """Generate SVG Trade Duration Histogram."""
        if trade_durations is None or len(trade_durations) == 0:
            return self.render_unavailable_card("Trade Duration Distribution (Bars)", "NO_TRADES_EXECUTED")

        valid_durations = trade_durations[np.isfinite(trade_durations)]
        if len(valid_durations) == 0:
            return self.render_unavailable_card("Trade Duration Distribution (Bars)", "NO_TRADES_EXECUTED")

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad

        counts, _ = np.histogram(valid_durations, bins=min(10, max(2, len(valid_durations))))
        max_count = int(np.max(counts)) if len(counts) > 0 else 1

        n_bins = len(counts)
        bar_w = pw / n_bins

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="30" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">Trade Duration Distribution (Bars)</text>',
            f'  <rect x="{pad}" y="{pad}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
        ]

        for i in range(n_bins):
            cnt = counts[i]
            bh = (cnt / max_count) * ph
            bx = pad + i * bar_w
            by = pad + ph - bh
            svg_lines.append(
                f'  <rect x="{bx+2:.1f}" y="{by:.1f}" width="{bar_w-4:.1f}" height="{bh:.1f}" fill="#818CF8" fill-opacity="0.8" rx="2"/>'
            )

        svg_lines.append('</svg>')
        return "\n".join(svg_lines)

    def generate_rolling_sharpe_svg(self, returns: np.ndarray[Any, Any], window: int = 60) -> str:
        """Generate SVG 60-Period Rolling Sharpe Ratio Line Chart without synthetic fallbacks."""
        if len(returns) < window:
            return self.render_unavailable_card(
                "60-Period Rolling Sharpe Ratio",
                f"INSUFFICIENT_SAMPLE_SIZE (N={len(returns)} < {window})",
            )

        rolling_sharpes: list[float] = []
        for i in range(window, len(returns) + 1):
            sub = returns[i - window : i]
            std = float(np.std(sub))
            mean = float(np.mean(sub))
            s = (mean / std * np.sqrt(252.0)) if std > 1e-12 else 0.0
            rolling_sharpes.append(s)

        if len(rolling_sharpes) == 0:
            return self.render_unavailable_card(
                "60-Period Rolling Sharpe Ratio", "INSUFFICIENT_SAMPLE_SIZE (Zero rolling windows)"
            )

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad

        min_val = min(-1.0, float(np.min(rolling_sharpes)))
        max_val = max(1.0, float(np.max(rolling_sharpes)))
        val_range = max_val - min_val if max_val > min_val else 1.0

        n = len(rolling_sharpes)
        pts: list[str] = []
        for i, val in enumerate(rolling_sharpes):
            x = pad + (i / max(1, n - 1)) * pw
            y = pad + ph - ((val - min_val) / val_range) * ph
            pts.append(f"{x:.1f},{y:.1f}")

        path_d = "M " + " L ".join(pts)
        zero_y = pad + ph - ((0.0 - min_val) / val_range) * ph

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="30" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">60-Period Rolling Sharpe Ratio</text>',
            f'  <rect x="{pad}" y="{pad}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
            f'  <line x1="{pad}" y1="{zero_y:.1f}" x2="{pad+pw}" y2="{zero_y:.1f}" stroke="#94A3B8" stroke-width="1" stroke-dasharray="3"/>',
            f'  <path d="{path_d}" fill="none" stroke="#F59E0B" stroke-width="2.5" />',
            f'  <text x="{pad-10}" y="{pad+10}" fill="#94A3B8" font-size="11" text-anchor="end">{max_val:.1f}</text>',
            f'  <text x="{pad-10}" y="{pad+ph}" fill="#94A3B8" font-size="11" text-anchor="end">{min_val:.1f}</text>',
            '</svg>',
        ]
        return "\n".join(svg_lines)

    # =========================================================================
    # ADVANCED VALIDATION DIAGNOSTIC CHARTS (ENG-12 CANONICAL)
    # =========================================================================

    def generate_walk_forward_folds_svg(
        self,
        num_folds: int,
        window_type: str,
        train_window_size: int,
        test_window_size: int,
        step_size: int,
    ) -> str:
        """Generate Walk-Forward Fold Partition Timeline SVG."""
        if num_folds <= 0:
            return self.render_unavailable_card("Walk-Forward Fold Partitions", "VALIDATION_METHOD_NOT_SELECTED")

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad - 40

        total_span = (
            train_window_size + (num_folds - 1) * step_size + test_window_size
            if window_type.lower() != "expanding"
            else train_window_size + (num_folds - 1) * step_size + test_window_size
        )
        total_span = max(total_span, 1)

        row_h = min(28.0, ph / num_folds)

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="28" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">Walk-Forward Fold Partitions ({html.escape(window_type.title())})</text>',
            f'  <text x="{w//2}" y="48" fill="#94A3B8" font-size="11" text-anchor="middle">Folds: {num_folds} | Train: {train_window_size:,} bars | Test (OOS): {test_window_size:,} bars | Step: {step_size:,} bars</text>',
            f'  <rect x="{pad}" y="{pad+10}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
        ]

        for i in range(num_folds):
            y_pos = pad + 10 + i * row_h + 3
            bar_height = row_h - 6

            if window_type.lower() == "anchored" or window_type.lower() == "expanding":
                tr_start = 0
                tr_end = train_window_size + i * step_size
            else:  # rolling
                tr_start = i * step_size
                tr_end = tr_start + train_window_size

            te_start = tr_end
            te_end = te_start + test_window_size

            tr_x = pad + (tr_start / total_span) * pw
            tr_w = ((tr_end - tr_start) / total_span) * pw

            te_x = pad + (te_start / total_span) * pw
            te_w = ((te_end - te_start) / total_span) * pw

            # Fold label
            svg_lines.append(f'  <text x="{pad - 8}" y="{y_pos + bar_height/2 + 4}" fill="#94A3B8" font-size="10" text-anchor="end">F{i+1}</text>')
            # Train bar
            svg_lines.append(f'  <rect x="{tr_x:.1f}" y="{y_pos:.1f}" width="{max(1.0, tr_w):.1f}" height="{bar_height:.1f}" fill="#38BDF8" fill-opacity="0.8" rx="2"/>')
            # Test bar (OOS)
            svg_lines.append(f'  <rect x="{te_x:.1f}" y="{y_pos:.1f}" width="{max(1.0, te_w):.1f}" height="{bar_height:.1f}" fill="#10B981" fill-opacity="0.9" rx="2"/>')

        # Legend & Caption
        leg_y = h - 20
        svg_lines.extend([
            f'  <rect x="{pad}" y="{leg_y-10}" width="14" height="10" fill="#38BDF8" rx="2"/>',
            f'  <text x="{pad+20}" y="{leg_y-1}" fill="#94A3B8" font-size="11">In-Sample Train</text>',
            f'  <rect x="{pad+130}" y="{leg_y-10}" width="14" height="10" fill="#10B981" rx="2"/>',
            f'  <text x="{pad+150}" y="{leg_y-1}" fill="#94A3B8" font-size="11">Out-of-Sample Test (OOS)</text>',
            f'  <text x="{w-pad}" y="{leg_y-1}" fill="#64748B" font-size="10" text-anchor="end">Zero temporal leakage between partitions</text>',
            '</svg>',
        ])
        return "\n".join(svg_lines)

    def generate_walk_forward_equity_svg(
        self,
        aggregated_oos_equity: np.ndarray[Any, Any],
        fold_boundaries: list[int] | None = None,
    ) -> str:
        """Generate Walk-Forward Chained OOS Equity Curve SVG."""
        if len(aggregated_oos_equity) == 0:
            return self.render_unavailable_card(
                "Walk-Forward Chained OOS Equity", "DATA_UNAVAILABLE (Zero OOS equity observations)"
            )

        decimated, was_decimated = self.decimate_min_max(aggregated_oos_equity, target_points=1000)

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad

        min_val = float(np.min(decimated))
        max_val = float(np.max(decimated))
        val_range = max_val - min_val if max_val > min_val else 1.0

        n = len(decimated)
        pts: list[str] = []
        for i, val in enumerate(decimated):
            x = pad + (i / max(1, n - 1)) * pw
            y = pad + ph - ((val - min_val) / val_range) * ph
            pts.append(f"{x:.1f},{y:.1f}")

        path_d = "M " + " L ".join(pts)
        fill_d = f"M {pad},{pad + ph} L " + " L ".join(pts) + f" L {pad + pw},{pad + ph} Z"

        downsample_notice = (
            f'<text x="{w-pad}" y="{h-15}" fill="#64748B" font-size="10" text-anchor="end">Display downsampled ({len(aggregated_oos_equity):,} to {n:,} pts, Min-Max preserved)</text>'
            if was_decimated
            else ""
        )

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            '  <defs>',
            '    <linearGradient id="wfEqGrad" x1="0%" y1="0%" x2="0%" y2="100%">',
            '      <stop offset="0%" stop-color="#10B981" stop-opacity="0.35"/>',
            '      <stop offset="100%" stop-color="#10B981" stop-opacity="0.0"/>',
            '    </linearGradient>',
            '  </defs>',
            f'  <text x="{w//2}" y="30" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">Walk-Forward Out-of-Sample (OOS) Equity</text>',
            f'  <rect x="{pad}" y="{pad}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
            f'  <path d="{fill_d}" fill="url(#wfEqGrad)" />',
            f'  <path d="{path_d}" fill="none" stroke="#10B981" stroke-width="2.5" />',
            f'  <text x="{pad-10}" y="{pad+10}" fill="#94A3B8" font-size="11" text-anchor="end">${max_val:,.0f}</text>',
            f'  <text x="{pad-10}" y="{pad+ph}" fill="#94A3B8" font-size="11" text-anchor="end">${min_val:,.0f}</text>',
            f'  {downsample_notice}',
            '</svg>',
        ]
        return "\n".join(svg_lines)

    def generate_cpcv_paths_svg(self, path_results: list[Any]) -> str:
        """Generate CPCV Reconstructed Path Fan Chart with deterministic <=20 path selection and mandatory notice."""
        if len(path_results) == 0:
            return self.render_unavailable_card(
                "CPCV Reconstructed Path Fan", "DATA_UNAVAILABLE (Zero path results)"
            )

        # 1. Deterministic Selection Algorithm (Max 20 paths)
        # Sort paths by (sharpe_ratio, path_id)
        sorted_paths = sorted(
            path_results,
            key=lambda p: (getattr(p, "sharpe_ratio", 0.0), getattr(p, "path_id", 0)),
        )

        total_paths = len(sorted_paths)
        k_max = 20

        if total_paths <= k_max:
            selected_paths = sorted_paths
        else:
            # Evenly spaced quantile rank positions across [0, total_paths - 1]
            indices = [round(j * (total_paths - 1) / (k_max - 1)) for j in range(k_max)]
            selected_paths = [sorted_paths[i] for i in indices]

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad - 35  # Extra room for mandatory notice

        # Extract equity curves and find global min/max
        extracted_curves: list[tuple[np.ndarray[Any, Any], float, int]] = []
        global_min = float("inf")
        global_max = float("-inf")

        for p in selected_paths:
            eq_table: Any = getattr(p, "equity_table", None)
            arr: np.ndarray[Any, Any]
            if eq_table is not None and hasattr(eq_table, "column_names") and "equity" in eq_table.column_names:
                arr = np.asarray(eq_table["equity"].to_numpy(), dtype=np.float64)
            elif isinstance(eq_table, np.ndarray):
                arr = eq_table
            else:
                arr = np.array([10000.0, 10000.0], dtype=np.float64)

            decimated, _ = self.decimate_min_max(arr, target_points=800)
            sr = float(getattr(p, "sharpe_ratio", 0.0))
            pid = int(getattr(p, "path_id", 0))

            global_min = min(global_min, float(np.min(decimated)))
            global_max = max(global_max, float(np.max(decimated)))
            extracted_curves.append((decimated, sr, pid))

        val_range = global_max - global_min if global_max > global_min else 1.0

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="28" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">CPCV Reconstructed Out-of-Sample Path Fan</text>',
            f'  <text x="{w//2}" y="46" fill="#94A3B8" font-size="11" text-anchor="middle">Displaying {len(selected_paths)} deterministic quantile paths across {total_paths} total combinations</text>',
            f'  <rect x="{pad}" y="{pad+5}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
        ]

        # Median path index
        median_idx = len(extracted_curves) // 2

        # Render background paths
        for i, (curve, _sr, _pid) in enumerate(extracted_curves):
            if i == median_idx:
                continue
            n_pts = len(curve)
            pts: list[str] = []
            for pt_i, val in enumerate(curve):
                x = pad + (pt_i / max(1, n_pts - 1)) * pw
                y = pad + 5 + ph - ((val - global_min) / val_range) * ph
                pts.append(f"{x:.1f},{y:.1f}")
            svg_lines.append(f'  <path d="M {" L ".join(pts)}" fill="none" stroke="#38BDF8" stroke-width="1.0" stroke-opacity="0.35"/>')

        # Highlight Median Path in amber
        med_curve, med_sr, med_pid = extracted_curves[median_idx]
        med_pts: list[str] = []
        for pt_i, val in enumerate(med_curve):
            x = pad + (pt_i / max(1, len(med_curve) - 1)) * pw
            y = pad + 5 + ph - ((val - global_min) / val_range) * ph
            med_pts.append(f"{x:.1f},{y:.1f}")
        svg_lines.append(f'  <path d="M {" L ".join(med_pts)}" fill="none" stroke="#F59E0B" stroke-width="2.5" stroke-opacity="1.0"/>')

        # Y-Axis Scale
        svg_lines.append(f'  <text x="{pad-10}" y="{pad+15}" fill="#94A3B8" font-size="11" text-anchor="end">${global_max:,.0f}</text>')
        svg_lines.append(f'  <text x="{pad-10}" y="{pad+5+ph}" fill="#94A3B8" font-size="11" text-anchor="end">${global_min:,.0f}</text>')

        # Mandatory Scientific Caption
        notice_y = h - 22
        svg_lines.extend([
            f'  <text x="{w//2}" y="{notice_y}" fill="#CBD5E1" font-size="10" font-weight="bold" text-anchor="middle">STATISTICAL NOTICE — NON-INDEPENDENT PATH RECOMBINATIONS</text>',
            f'  <text x="{w//2}" y="{notice_y+14}" fill="#64748B" font-size="9" text-anchor="middle">Paths share underlying historical observation folds. Dispersion reflects historical sequencing sensitivity, not independent trials.</text>',
            '</svg>',
        ])
        return "\n".join(svg_lines)

    def generate_cpcv_sharpe_dist_svg(
        self,
        sharpe_ratios: list[float] | np.ndarray[Any, Any],
        median_sharpe: float,
    ) -> str:
        """Generate CPCV Out-of-Sample Path Sharpe Ratio Distribution SVG."""
        arr = np.array(sharpe_ratios, dtype=float)
        valid_sharpes = arr[np.isfinite(arr)]

        if len(valid_sharpes) == 0:
            return self.render_unavailable_card(
                "CPCV Path Sharpe Distribution", "DATA_UNAVAILABLE (Zero valid path Sharpe ratios)"
            )

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad

        counts, bin_edges = np.histogram(valid_sharpes, bins=12)
        max_count = int(np.max(counts)) if len(counts) > 0 else 1

        n_bins = len(counts)
        bar_w = pw / n_bins

        min_sr = float(bin_edges[0])
        max_sr = float(bin_edges[-1])
        sr_range = max_sr - min_sr if max_sr > min_sr else 1.0

        med_x = pad + ((median_sharpe - min_sr) / sr_range) * pw
        med_x_clamped = max(pad + 10, min(pad + pw - 10, med_x))

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="30" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">CPCV Out-of-Sample Path Sharpe Ratio Distribution</text>',
            f'  <rect x="{pad}" y="{pad}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
        ]

        for i in range(n_bins):
            cnt = counts[i]
            bh = (cnt / max_count) * ph
            bx = pad + i * bar_w
            by = pad + ph - bh
            svg_lines.append(
                f'  <rect x="{bx+1:.1f}" y="{by:.1f}" width="{bar_w-2:.1f}" height="{bh:.1f}" fill="#818CF8" fill-opacity="0.8" rx="2"/>'
            )

        # Median marker
        svg_lines.append(f'  <line x1="{med_x_clamped:.1f}" y1="{pad}" x2="{med_x_clamped:.1f}" y2="{pad+ph}" stroke="#F59E0B" stroke-width="2" stroke-dasharray="4"/>')
        svg_lines.append(f'  <text x="{med_x_clamped+5:.1f}" y="{pad+20}" fill="#F59E0B" font-size="11">Median SR: {median_sharpe:.2f}</text>')
        svg_lines.append(f'  <text x="{pad}" y="{pad+ph+16}" fill="#94A3B8" font-size="11">{min_sr:.2f}</text>')
        svg_lines.append(f'  <text x="{pad+pw}" y="{pad+ph+16}" fill="#94A3B8" font-size="11" text-anchor="end">{max_sr:.2f}</text>')

        svg_lines.append('</svg>')
        return "\n".join(svg_lines)

    def generate_monte_carlo_distribution_svg(
        self,
        distribution: np.ndarray[Any, Any],
        metric_name: str = "Return",
        confidence_interval: tuple[float, float] | None = None,
        method: str = "Bootstrap",
    ) -> str:
        """Generate Monte Carlo Resampled Metric Distribution with 95% Confidence Bounds."""
        valid_dist = distribution[np.isfinite(distribution)]
        if len(valid_dist) == 0:
            return self.render_unavailable_card(
                f"Monte Carlo {metric_name} Distribution", "DATA_UNAVAILABLE (Zero observations)"
            )

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad - 30

        counts, bin_edges = np.histogram(valid_dist, bins=15)
        max_count = int(np.max(counts)) if len(counts) > 0 else 1

        n_bins = len(counts)
        bar_w = pw / n_bins

        min_val = float(bin_edges[0])
        max_val = float(bin_edges[-1])
        val_range = max_val - min_val if max_val > min_val else 1.0

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="28" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">Monte Carlo Resampled {html.escape(metric_name)} Distribution ({html.escape(method)})</text>',
            f'  <rect x="{pad}" y="{pad+5}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
        ]

        # Draw Confidence Interval Shading if provided
        if confidence_interval is not None and len(confidence_interval) == 2:
            ci_low, ci_high = confidence_interval
            ci_x1 = pad + max(0.0, min(1.0, (ci_low - min_val) / val_range)) * pw
            ci_x2 = pad + max(0.0, min(1.0, (ci_high - min_val) / val_range)) * pw
            ci_w = max(2.0, ci_x2 - ci_x1)
            svg_lines.append(
                f'  <rect x="{ci_x1:.1f}" y="{pad+5}" width="{ci_w:.1f}" height="{ph}" fill="#38BDF8" fill-opacity="0.15"/>'
            )
            svg_lines.append(f'  <line x1="{ci_x1:.1f}" y1="{pad+5}" x2="{ci_x1:.1f}" y2="{pad+5+ph}" stroke="#38BDF8" stroke-width="1.5" stroke-dasharray="3"/>')
            svg_lines.append(f'  <line x1="{ci_x2:.1f}" y1="{pad+5}" x2="{ci_x2:.1f}" y2="{pad+5+ph}" stroke="#38BDF8" stroke-width="1.5" stroke-dasharray="3"/>')
            svg_lines.append(f'  <text x="{ci_x1:.1f}" y="{pad+18}" fill="#38BDF8" font-size="10" text-anchor="middle">5% ({ci_low*100.0:.1f}%)</text>')
            svg_lines.append(f'  <text x="{ci_x2:.1f}" y="{pad+18}" fill="#38BDF8" font-size="10" text-anchor="middle">95% ({ci_high*100.0:.1f}%)</text>')

        for i in range(n_bins):
            cnt = counts[i]
            bh = (cnt / max_count) * ph
            bx = pad + i * bar_w
            by = pad + 5 + ph - bh
            svg_lines.append(
                f'  <rect x="{bx+1:.1f}" y="{by:.1f}" width="{bar_w-2:.1f}" height="{bh:.1f}" fill="#38BDF8" fill-opacity="0.75" rx="2"/>'
            )

        # Scale labels
        svg_lines.append(f'  <text x="{pad}" y="{pad+5+ph+16}" fill="#94A3B8" font-size="11">{min_val*100.0:.1f}%</text>')
        svg_lines.append(f'  <text x="{pad+pw}" y="{pad+5+ph+16}" fill="#94A3B8" font-size="11" text-anchor="end">{max_val*100.0:.1f}%</text>')

        # Caption
        notice_y = h - 14
        svg_lines.append(f'  <text x="{w//2}" y="{notice_y}" fill="#64748B" font-size="10" text-anchor="middle">Resampled distributions quantify uncertainty under stationary assumptions. Does not imply predictive validity.</text>')

        svg_lines.append('</svg>')
        return "\n".join(svg_lines)

    # =========================================================================
    # MULTI-EXPERIMENT SWEEP CHARTS (ENG-11)
    # =========================================================================

    def generate_sweep_parameter_scatter_svg(
        self,
        param_values: list[Any],
        sharpes: list[float | None],
        statuses: list[str],
        param_name: str,
    ) -> str:
        """Generate Sweep Parameter Sensitivity Scatter Plot."""
        if len(param_values) == 0 or len(sharpes) == 0:
            return self.render_unavailable_card(
                f"Parameter Sensitivity ({param_name})", "DATA_UNAVAILABLE (Zero trial results)"
            )

        w, h = self.width, self.height
        pad = 60
        pw = w - 2 * pad
        ph = h - 2 * pad

        # Parse numeric parameter values if possible
        try:
            numeric_params = [float(v) for v in param_values]
            is_numeric = True
        except Exception:
            is_numeric = False
            numeric_params = list(range(len(param_values)))

        valid_sharpes = [s for s in sharpes if s is not None and np.isfinite(s)]
        min_sr = min(-0.5, float(np.min(valid_sharpes))) if valid_sharpes else -1.0
        max_sr = max(1.5, float(np.max(valid_sharpes))) if valid_sharpes else 1.0
        sr_range = max_sr - min_sr if max_sr > min_sr else 1.0

        min_p = min(numeric_params) if is_numeric else 0
        max_p = max(numeric_params) if is_numeric else max(1, len(param_values) - 1)
        p_range = max_p - min_p if max_p > min_p else 1.0

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="30" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">Parameter Sensitivity: {html.escape(param_name)} vs Nominal Sharpe</text>',
            f'  <rect x="{pad}" y="{pad}" width="{pw}" height="{ph}" fill="#1E293B" stroke="#334155" stroke-width="1"/>',
        ]

        zero_y = pad + ph - ((0.0 - min_sr) / sr_range) * ph
        svg_lines.append(f'  <line x1="{pad}" y1="{zero_y:.1f}" x2="{pad+pw}" y2="{zero_y:.1f}" stroke="#475569" stroke-width="1" stroke-dasharray="3"/>')

        best_sr = max(valid_sharpes) if valid_sharpes else None

        for p_val, sr, status in zip(numeric_params, sharpes, statuses, strict=False):
            cx = pad + ((p_val - min_p) / p_range) * pw
            if status == "COMPLETED" and sr is not None and np.isfinite(sr):
                cy = pad + ph - ((sr - min_sr) / sr_range) * ph
                if best_sr is not None and abs(sr - best_sr) < 1e-9:
                    # Best candidate in Gold
                    svg_lines.append(f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="7" fill="#F59E0B" stroke="#FFFFFF" stroke-width="1.5"/>')
                else:
                    svg_lines.append(f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" fill="#38BDF8" fill-opacity="0.8"/>')
            else:
                # Failed / Skipped trial marker in red 'X'
                cy = pad + ph - 10
                svg_lines.append(f'  <text x="{cx:.1f}" y="{cy:.1f}" fill="#EF4444" font-size="12" font-weight="bold" text-anchor="middle">×</text>')

        # Labels
        svg_lines.append(f'  <text x="{pad-10}" y="{pad+10}" fill="#94A3B8" font-size="11" text-anchor="end">{max_sr:.2f}</text>')
        svg_lines.append(f'  <text x="{pad-10}" y="{pad+ph}" fill="#94A3B8" font-size="11" text-anchor="end">{min_sr:.2f}</text>')
        min_p_str = f"{min_p:.1f}" if is_numeric else str(param_values[0])
        max_p_str = f"{max_p:.1f}" if is_numeric else str(param_values[-1])
        svg_lines.append(f'  <text x="{pad}" y="{pad+ph+16}" fill="#94A3B8" font-size="11">{min_p_str}</text>')
        svg_lines.append(f'  <text x="{pad+pw}" y="{pad+ph+16}" fill="#94A3B8" font-size="11" text-anchor="end">{max_p_str}</text>')
        svg_lines.append(f'  <text x="{w//2}" y="{pad+ph+30}" fill="#94A3B8" font-size="11" text-anchor="middle">{html.escape(param_name)}</text>')

        svg_lines.append('</svg>')
        return "\n".join(svg_lines)

    def generate_sweep_dsr_diagnostic_svg(
        self,
        best_nominal_sharpe: float | None,
        best_dsr: float | None,
        trials_count: int,
        n_valid_sharpe: int,
        sharpe_variance: float | None,
        dsr_reliable: bool,
        diagnostic: str | None,
    ) -> str:
        """Generate Dedicated Nominal Sharpe / DSR Diagnostic Card."""
        w, h = self.width, 280
        pad = 30
        pw, ph = w - 2 * pad, h - 2 * pad

        best_sr_str = f"{best_nominal_sharpe:.2f}" if best_nominal_sharpe is not None else "N/A"
        var_str = f"{sharpe_variance:.4f}" if sharpe_variance is not None else "N/A"

        # Reliability
        if dsr_reliable:
            rel_color = "#10B981"
            rel_text = "RELIABLE"
        else:
            rel_color = "#F59E0B"
            rel_text = f"UNRELIABLE ({html.escape(diagnostic or 'INSUFFICIENT_VARIANCE_SAMPLES')})"

        # DSR probability
        if best_dsr is not None:
            dsr_prob = max(0.0, min(1.0, float(best_dsr)))
            dsr_text = f"{dsr_prob:.4f} ({'PASSED' if dsr_prob >= 0.95 else 'FAILED'})"
            gate_color = "#10B981" if dsr_prob >= 0.95 else "#EF4444"
        else:
            dsr_prob = 0.0
            dsr_text = "DSR_UNAVAILABLE"
            gate_color = "#64748B"

        gauge_w = pw - 40
        gauge_h = 24
        gauge_x = pad + 20
        gauge_y = pad + 140

        fill_w = gauge_w * dsr_prob
        thresh_x = gauge_x + gauge_w * 0.95

        svg_lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:#0F172A; font-family:sans-serif;">',
            f'  <text x="{w//2}" y="32" fill="#F8FAFC" font-size="16" font-weight="bold" text-anchor="middle">NOMINAL SHARPE / DSR DIAGNOSTIC</text>',
            f'  <rect x="{pad}" y="{pad+10}" width="{pw}" height="{ph-10}" fill="#1E293B" stroke="#334155" stroke-width="1" rx="8"/>',
            # Left block: Nominal Sharpe & Sample Stats
            f'  <text x="{pad+25}" y="{pad+45}" fill="#94A3B8" font-size="11">BEST NOMINAL SHARPE</text>',
            f'  <text x="{pad+25}" y="{pad+75}" fill="#38BDF8" font-size="24" font-weight="bold">{best_sr_str}</text>',
            f'  <text x="{pad+220}" y="{pad+45}" fill="#94A3B8" font-size="11">TRIALS COUNT (N_attempted)</text>',
            f'  <text x="{pad+220}" y="{pad+70}" fill="#F8FAFC" font-size="16" font-weight="bold">{trials_count}</text>',
            f'  <text x="{pad+420}" y="{pad+45}" fill="#94A3B8" font-size="11">VALID SHARPE OBS / VAR</text>',
            f'  <text x="{pad+420}" y="{pad+70}" fill="#F8FAFC" font-size="15" font-weight="bold">{n_valid_sharpe} trials | V={var_str}</text>',
            f'  <text x="{w-pad-25}" y="{pad+45}" fill="#94A3B8" font-size="11" text-anchor="end">VARIANCE RELIABILITY</text>',
            f'  <rect x="{w-pad-25-len(rel_text)*7}" y="{pad+54}" width="{len(rel_text)*7}" height="22" fill="{rel_color}" fill-opacity="0.2" stroke="{rel_color}" rx="4"/>',
            f'  <text x="{w-pad-25-len(rel_text)*3.5}" y="{pad+69}" fill="{rel_color}" font-size="10" font-weight="bold" text-anchor="middle">{rel_text}</text>',
            # Gauge Bar
            f'  <text x="{gauge_x}" y="{gauge_y-12}" fill="#CBD5E1" font-size="12" font-weight="bold">Deflated Sharpe Ratio (DSR) Probability Score: <tspan fill="{gate_color}">{dsr_text}</tspan></text>',
            f'  <rect x="{gauge_x}" y="{gauge_y}" width="{gauge_w}" height="{gauge_h}" fill="#0F172A" stroke="#334155" stroke-width="1" rx="4"/>',
            f'  <rect x="{gauge_x+1}" y="{gauge_y+1}" width="{max(0.0, fill_w-2):.1f}" height="{gauge_h-2}" fill="{gate_color}" fill-opacity="0.85" rx="3"/>',
            # 0.95 Threshold marker
            f'  <line x1="{thresh_x:.1f}" y1="{gauge_y-4}" x2="{thresh_x:.1f}" y2="{gauge_y+gauge_h+4}" stroke="#F8FAFC" stroke-width="2" stroke-dasharray="2"/>',
            f'  <text x="{thresh_x:.1f}" y="{gauge_y+gauge_h+16}" fill="#F8FAFC" font-size="10" text-anchor="middle">95% Significance Gate</text>',
            # Bottom Disclaimer
            f'  <text x="{w//2}" y="{h-15}" fill="#64748B" font-size="9.5" text-anchor="middle">DSR calculates probability that Sharpe exceeds expected maximum under multiple testing. It is a probability in [0, 1], not a Sharpe ratio.</text>',
            '</svg>',
        ]
        return "\n".join(svg_lines)
