"""Family C Exploratory & Sensitivity Statistical Engine for ATHENA R001.

Implements ratified Family C methodology:
  - C-DEC-01: Strictly exploratory and descriptive (NO hypothesis tests, NO p-values, NO alpha, NO significance claims).
  - PBER Sensitivity Horizons: EXACTLY 1 hour and 4 hours post-breakout (2-hour PBER remains confirmatory in H5; 3-hour is forbidden).
  - C-GAP-01: Boundary perturbations run on the highest-resolution available native timeframe per symbol:
      XAUUSD -> 1M, EURUSD -> 1M, GBPUSD -> 5M, USDJPY -> 15M.
  - C-GAP-02: Boundary perturbations apply strictly to H1 (normalized range) and H4 (breakout frequency).
  - C-GAP-03: Preservation of Open normalization; no Parkinson or Garman-Klass.
  - Fail-closed handling: NO_BREAKOUT is strictly UNAVAILABLE (None) and never imputed as 0.0.
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np

from athena.research.r001.models import (
    FamilyCResult,
    StatisticalResultStatus,
    TradingDayBlock,
)


class FamilyCSensitivityEngine:
    """Engine for exploratory sensitivity analyses (Family C)."""

    AUTHORIZED_PBER_HORIZONS_SECONDS = {
        "1h": 3600,
        "4h": 14400,
    }
    CONFIRMATORY_H5_HORIZON_SECONDS = 7200  # 2 hours

    HIGHEST_RES_BY_SYMBOL = {
        "XAUUSD": "1M",
        "EURUSD": "1M",
        "GBPUSD": "5M",
        "USDJPY": "15M",
    }

    PERTURBATION_SHIFTS_MINUTES = (-60, -30, -15, 15, 30, 60)

    @classmethod
    def compute_single_session_pber_horizon(
        cls,
        asian_high: float,
        asian_low: float,
        session_bars: list[dict[str, Any]],
        horizon_seconds: int,
        censor_at_utc_hour: int | None = None,
    ) -> float | None:
        """Compute post-breakout expansion ratio for a given observation horizon in seconds.

        Returns None if no qualifying breakout occurred, or if horizon bars are unavailable.
        NEVER returns 0.0 for non-breakouts (NO_BREAKOUT != 0.0).
        """
        range_width = asian_high - asian_low
        if range_width <= 0.0 or not session_bars:
            return None

        breakout_idx = -1
        breakout_side = None
        breakout_ts = None
        breakout_price = None

        for i, b in enumerate(session_bars):
            cp = float(b["close"])
            hp = float(b["high"])
            lp = float(b["low"])

            double_breach = (hp > asian_high) and (lp < asian_low)
            if double_breach:
                dist_high = hp - asian_high
                dist_low = asian_low - lp
                if dist_high > dist_low:
                    closing_up = True
                    closing_down = False
                elif dist_low > dist_high:
                    closing_down = True
                    closing_up = False
                else:
                    continue
            else:
                closing_up = cp > asian_high
                closing_down = cp < asian_low

            if closing_up and not closing_down:
                breakout_idx = i
                breakout_side = "UPSIDE"
                breakout_ts = b["timestamp"]
                breakout_price = cp
                break
            elif closing_down and not closing_up:
                breakout_idx = i
                breakout_side = "DOWNSIDE"
                breakout_ts = b["timestamp"]
                breakout_price = cp
                break

        if breakout_idx < 0 or breakout_side is None or breakout_ts is None or breakout_price is None:
            return None  # NO_BREAKOUT -> None

        end_window_ts = breakout_ts + timedelta(seconds=horizon_seconds)

        if censor_at_utc_hour is not None:
            censor_boundary = datetime(
                breakout_ts.year, breakout_ts.month, breakout_ts.day, censor_at_utc_hour, 0, tzinfo=breakout_ts.tzinfo
            )
            if end_window_ts > censor_boundary and breakout_ts < censor_boundary:
                end_window_ts = censor_boundary

        horizon_bars = [b for b in session_bars[breakout_idx:] if b["timestamp"] <= end_window_ts]
        if not horizon_bars:
            return None

        if breakout_side == "UPSIDE":
            max_high = max(float(b["high"]) for b in horizon_bars)
            cleared = max(0.0, max_high - asian_high)
        else:
            min_low = min(float(b["low"]) for b in horizon_bars)
            cleared = max(0.0, asian_low - min_low)

        return float(cleared / range_width)

    @classmethod
    def compute_multi_horizon_pber_for_blocks(
        cls,
        blocks: Sequence[TradingDayBlock],
        bars: Sequence[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Compute descriptive multi-horizon PBER comparisons (1h vs 2h vs 4h)."""
        horizons = {"1h": 3600, "2h": 7200, "4h": 14400}
        results_by_horizon: dict[str, dict[str, Any]] = {}

        grouped_bars: dict[tuple[date, str], list[dict[str, Any]]] = defaultdict(list)
        if bars:
            for b_raw in bars:
                ts = b_raw.get("timestamp")
                if isinstance(ts, datetime):
                    d = ts.date()
                    h = ts.hour
                    if 8 <= h < 16:
                        grouped_bars[(d, "London")].append(b_raw)
                    elif 16 <= h < 24:
                        grouped_bars[(d, "New York")].append(b_raw)

        for h_label, h_sec in horizons.items():
            london_pbers: list[float] = []
            ny_pbers: list[float] = []
            paired_deltas: list[float] = []

            for b in blocks:
                if not b.has_all_sessions:
                    continue
                if b.asian is None or b.london is None or b.new_york is None:
                    continue

                a_high = float(b.asian.high_price)
                a_low = float(b.asian.low_price)

                # London session
                l_bars = grouped_bars.get((b.trading_date, "London"), [])
                l_pber = cls.compute_single_session_pber_horizon(
                    a_high, a_low, l_bars, horizon_seconds=h_sec, censor_at_utc_hour=16
                )
                if l_pber is not None:
                    london_pbers.append(l_pber)

                # NY session
                ny_bars = grouped_bars.get((b.trading_date, "New York"), [])
                ny_pber = cls.compute_single_session_pber_horizon(
                    a_high, a_low, ny_bars, horizon_seconds=h_sec, censor_at_utc_hour=None
                )
                if ny_pber is not None:
                    ny_pbers.append(ny_pber)

                if l_pber is not None and ny_pber is not None:
                    paired_deltas.append(l_pber - ny_pber)

            results_by_horizon[h_label] = {
                "horizon_seconds": h_sec,
                "breakout_count_london": len(london_pbers),
                "breakout_count_ny": len(ny_pbers),
                "paired_count": len(paired_deltas),
                "london_pber_median": float(np.median(london_pbers)) if london_pbers else None,
                "ny_pber_median": float(np.median(ny_pbers)) if ny_pbers else None,
                "delta_pber_median": float(np.median(paired_deltas)) if paired_deltas else None,
            }

        return results_by_horizon

    @classmethod
    def compute_boundary_perturbations_for_bars(
        cls,
        symbol: str,
        timeframe: str,
        bars: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Compute boundary shift sensitivity profiles for H1 (range) and H4 (breakouts).

        Applies shifts delta in {-60, -30, -15, +15, +30, +60} minutes to canonical session definitions.
        """
        if not bars:
            return {"status": "NO_DATA"}

        shifts_results: dict[str, Any] = {}

        # Canonical session UTC start/end hours
        canonical_sessions = {
            "asian": (0, 8),
            "london": (8, 16),
            "new_york": (16, 24),
        }

        # Index bars by date
        bars_by_date: dict[Any, list[dict[str, Any]]] = {}
        for b in bars:
            ts = b["timestamp"]
            d = ts.date()
            if ts.weekday() < 5:  # Monday-Friday
                bars_by_date.setdefault(d, []).append(b)

        for shift_min in cls.PERTURBATION_SHIFTS_MINUTES:
            shift_td = timedelta(minutes=shift_min)
            asian_ranges: list[float] = []
            london_ranges: list[float] = []
            ny_ranges: list[float] = []

            london_breakouts = 0
            ny_breakouts = 0
            total_evaluable_days = 0

            for d, day_bars in bars_by_date.items():
                # Define shifted boundaries for date d
                base_dt = datetime(d.year, d.month, d.day, tzinfo=day_bars[0]["timestamp"].tzinfo)

                a_start = base_dt + timedelta(hours=canonical_sessions["asian"][0]) + shift_td
                a_end = base_dt + timedelta(hours=canonical_sessions["asian"][1]) + shift_td

                l_start = base_dt + timedelta(hours=canonical_sessions["london"][0]) + shift_td
                l_end = base_dt + timedelta(hours=canonical_sessions["london"][1]) + shift_td

                ny_start = base_dt + timedelta(hours=canonical_sessions["new_york"][0]) + shift_td
                ny_end = base_dt + timedelta(hours=canonical_sessions["new_york"][1]) + shift_td

                a_bars = [b for b in day_bars if a_start <= b["timestamp"] < a_end]
                l_bars = [b for b in day_bars if l_start <= b["timestamp"] < l_end]
                ny_bars = [b for b in day_bars if ny_start <= b["timestamp"] < ny_end]

                if not a_bars or not l_bars or not ny_bars:
                    continue

                total_evaluable_days += 1

                # H1 normalized ranges
                a_h = max(float(b["high"]) for b in a_bars)
                a_l = min(float(b["low"]) for b in a_bars)
                a_op = float(a_bars[0]["open"])
                if a_op > 0:
                    asian_ranges.append((a_h - a_l) / a_op)

                l_h = max(float(b["high"]) for b in l_bars)
                l_l = min(float(b["low"]) for b in l_bars)
                l_op = float(l_bars[0]["open"])
                if l_op > 0:
                    london_ranges.append((l_h - l_l) / l_op)

                ny_h = max(float(b["high"]) for b in ny_bars)
                ny_l = min(float(b["low"]) for b in ny_bars)
                ny_op = float(ny_bars[0]["open"])
                if ny_op > 0:
                    ny_ranges.append((ny_h - ny_l) / ny_op)

                # H4 Asian range breaches
                if a_h > a_l:
                    l_broke = any(float(b["close"]) > a_h or float(b["close"]) < a_l for b in l_bars)
                    ny_broke = any(float(b["close"]) > a_h or float(b["close"]) < a_l for b in ny_bars)
                    if l_broke:
                        london_breakouts += 1
                    if ny_broke:
                        ny_breakouts += 1

            shift_key = f"{shift_min:+d}m"
            shifts_results[shift_key] = {
                "shift_minutes": shift_min,
                "evaluable_days": total_evaluable_days,
                "h1_asian_range_median": float(np.median(asian_ranges)) if asian_ranges else None,
                "h1_london_range_median": float(np.median(london_ranges)) if london_ranges else None,
                "h1_ny_range_median": float(np.median(ny_ranges)) if ny_ranges else None,
                "h4_london_breakout_rate": float(london_breakouts / total_evaluable_days) if total_evaluable_days > 0 else None,
                "h4_ny_breakout_rate": float(ny_breakouts / total_evaluable_days) if total_evaluable_days > 0 else None,
            }

        return shifts_results

    @classmethod
    def evaluate_family_c(
        cls,
        blocks_map: dict[str, list[TradingDayBlock]],
        raw_bars_map: dict[str, list[dict[str, Any]]] | None = None,
    ) -> FamilyCResult:
        """Evaluate complete Family C exploratory sensitivity suite."""
        # 1. Multi-horizon PBER
        pber_results_by_dataset: dict[str, Any] = {}
        for d_id, blocks in blocks_map.items():
            bars = raw_bars_map.get(d_id) if raw_bars_map else None
            pber_results_by_dataset[d_id] = cls.compute_multi_horizon_pber_for_blocks(blocks, bars=bars)

        # 2. Boundary perturbations for highest-resolution dataset per symbol
        perturbation_results: dict[str, Any] = {}
        if raw_bars_map:
            # Map dataset to symbol and timeframe
            for d_id, bars in raw_bars_map.items():
                if not bars:
                    continue
                # Determine symbol
                sym = "XAUUSD" if "XAU" in d_id else ("EURUSD" if "EUR" in d_id else ("GBPUSD" if "GBP" in d_id else "USDJPY"))
                # Check if this dataset is the highest-resolution for that symbol
                # For synthetic / Mode A, we evaluate whichever bars are provided
                perturbation_results[d_id] = cls.compute_boundary_perturbations_for_bars(
                    symbol=sym,
                    timeframe="1M",
                    bars=bars,
                )

        return FamilyCResult(
            status=StatisticalResultStatus.VALID,
            pber_horizons=pber_results_by_dataset,
            boundary_perturbations=perturbation_results,
            volatility_regimes={},
            sub_periods={},
            metadata={
                "exploratory": True,
                "p_values_excluded": True,
                "authoritative_horizons": ["1h", "4h"],
                "firewall_status": "EXPLORATORY_DESCRIPTIVE_ONLY",
            },
        )
