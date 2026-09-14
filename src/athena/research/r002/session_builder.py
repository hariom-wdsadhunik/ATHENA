"""Deterministic UTC Session Builder and Trading-Day Filter for ATHENA R002.

Enforces:
  - Canonical 8-hour UTC session boundaries (Asian 00-08, London 08-16, NY 16-24)
  - Ratified 80% session completeness rule (D-R002-14)
  - Indivisible matched trading day block triplets D_i = <Asian, London, NY> (D-R002-04)
  - Zero imputation, zero interpolation, zero partial-session substitution
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, time, timedelta

import numpy as np
import pyarrow as pa

from athena.research.r002.models import SessionTriplet
from athena.research.r002.stats import calculate_nsr

TIMEFRAME_STEP_SECONDS: dict[str, int] = {
    "1m": 60,
    "m1": 60,
    "5m": 300,
    "m5": 300,
    "15m": 900,
    "m15": 900,
    "1h": 3600,
    "h1": 3600,
    "60m": 3600,
    "4h": 14400,
    "h4": 14400,
    "240m": 14400,
}


def get_expected_session_bars(timeframe: str, session_duration_seconds: int = 28800) -> int:
    """Return theoretical nominal bar count for an 8-hour UTC analytical session window."""
    tf_clean = timeframe.lower().strip()
    step = TIMEFRAME_STEP_SECONDS.get(tf_clean, 60)
    return max(1, session_duration_seconds // step)


@dataclass(frozen=True)
class RawSessionData:
    """Raw aggregated candle data for an 8-hour session window."""

    bars_count: int
    open_price: float
    high_price: float
    low_price: float
    close_price: float


class R002SessionBuilder:
    """Master session builder engine enforcing D-R002-04 and D-R002-14."""

    ASIAN_START = time(0, 0, 0)
    LONDON_START = time(8, 0, 0)
    NY_START = time(16, 0, 0)

    @classmethod
    def build_matched_triplets_from_table(
        cls,
        table: pa.Table,
        timeframe: str,
        completeness_threshold: float = 0.80,
        filter_weekends: bool = True,
    ) -> tuple[list[SessionTriplet], int, int]:
        """Group PyArrow Table into matched SessionTriplet objects enforcing D-R002-14.

        Args:
            table: PyArrow Table containing timestamp, open, high, low, close columns.
            timeframe: Timeframe resolution (e.g. '1m', '5m', '15m', '1h', '4h').
            completeness_threshold: Minimum coverage ratio per session (default 0.80, D-R002-14).
            filter_weekends: If True, drops weekend days (Saturday/Sunday).

        Returns:
            Tuple of (eligible_triplets, total_raw_days, dropped_days_count).
        """
        if table.num_rows == 0:
            return [], 0, 0

        expected_bars = get_expected_session_bars(timeframe)
        min_required_bars = max(1, int(math_ceil_compat(expected_bars * completeness_threshold)))

        ts_col = table["timestamp"]
        open_col = table["open"].to_numpy()
        high_col = table["high"].to_numpy()
        low_col = table["low"].to_numpy()
        close_col = table["close"].to_numpy()

        ts_np = ts_col.to_numpy()
        days_int = ts_np.astype("datetime64[D]").astype(np.int64)
        hours = (ts_np.astype("datetime64[h]").astype(np.int64) % 24)

        # 0=Asian, 1=London, 2=NY
        sess_codes = np.zeros(len(hours), dtype=np.uint8)
        sess_codes[(hours >= 8) & (hours < 16)] = 1
        sess_codes[hours >= 16] = 2

        # Group indices by (day_int, sess_code)
        grouped_indices: dict[tuple[int, int], list[int]] = defaultdict(list)
        for i, (day_val, code_val) in enumerate(zip(days_int, sess_codes, strict=True)):
            grouped_indices[(int(day_val), int(code_val))].append(i)

        epoch_date = date(1970, 1, 1)

        # Organize by calendar date: date -> {0: RawSessionData, 1: RawSessionData, 2: RawSessionData}
        daily_sessions: dict[date, dict[int, RawSessionData]] = defaultdict(dict)

        for (d_int, c_int), idxs in grouped_indices.items():
            t_date = epoch_date + timedelta(days=d_int)
            if filter_weekends and t_date.weekday() >= 5:
                continue

            first_i = idxs[0]
            last_i = idxs[-1]
            s_open = float(open_col[first_i])
            s_close = float(close_col[last_i])
            s_high = float(high_col[idxs].max())
            s_low = float(low_col[idxs].min())

            daily_sessions[t_date][c_int] = RawSessionData(
                bars_count=len(idxs),
                open_price=s_open,
                high_price=s_high,
                low_price=s_low,
                close_price=s_close,
            )

        total_raw_days = len(daily_sessions)
        eligible_triplets: list[SessionTriplet] = []
        dropped_days_count = 0

        for t_date in sorted(daily_sessions.keys()):
            sessions = daily_sessions[t_date]

            # D-R002-14: All three sessions must exist and have coverage >= completeness_threshold
            asian = sessions.get(0)
            london = sessions.get(1)
            ny = sessions.get(2)

            if asian is None or london is None or ny is None:
                dropped_days_count += 1
                continue

            # Check completeness threshold on EACH session
            if (
                asian.bars_count < min_required_bars
                or london.bars_count < min_required_bars
                or ny.bars_count < min_required_bars
            ):
                dropped_days_count += 1
                continue

            # Check sanity: open > 0, high >= low
            if (
                asian.open_price <= 0.0
                or london.open_price <= 0.0
                or ny.open_price <= 0.0
                or asian.high_price < asian.low_price
                or london.high_price < london.low_price
                or ny.high_price < ny.low_price
            ):
                dropped_days_count += 1
                continue

            asian_nsr = calculate_nsr(asian.high_price, asian.low_price, asian.open_price)
            london_nsr = calculate_nsr(london.high_price, london.low_price, london.open_price)
            ny_nsr = calculate_nsr(ny.high_price, ny.low_price, ny.open_price)

            eligible_triplets.append(
                SessionTriplet(
                    trading_date=t_date,
                    asian_nsr=asian_nsr,
                    london_nsr=london_nsr,
                    ny_nsr=ny_nsr,
                )
            )

        return eligible_triplets, total_raw_days, dropped_days_count


def math_ceil_compat(val: float) -> int:
    """Return ceiling of float value as integer."""
    import math

    return int(math.ceil(val))
