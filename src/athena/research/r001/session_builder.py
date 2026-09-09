"""Deterministic UTC Session Builder for ATHENA R001 — Market Session Structure Research Program.

Partitions M1 market bars into strict 8-hour UTC session windows:
  - Asian: 00:00:00 <= timestamp < 08:00:00 UTC
  - London: 08:00:00 <= timestamp < 16:00:00 UTC
  - New York: 16:00:00 <= timestamp < 24:00:00 UTC

Assembles complete, partial, and missing TradingDayBlock representations while strictly preserving
intra-day session dependence without zero substitution or synthetic imputation.
"""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta

import numpy as np
import pyarrow as pa

from athena.research.r001.models import (
    SessionObservation,
    SessionType,
    TradingDayBlock,
)


class SessionBuilder:
    """Master session builder engine partitioning UTC market bars into session windows and daily blocks."""

    ASIAN_START = time(0, 0, 0)
    LONDON_START = time(8, 0, 0)
    NY_START = time(16, 0, 0)

    @classmethod
    def classify_timestamp(cls, dt: datetime) -> tuple[date, SessionType]:
        """Classify a UTC datetime into its calendar date and SessionType.

        Boundary Rules:
          - 00:00:00 <= time < 08:00:00 UTC -> Asian
          - 08:00:00 <= time < 16:00:00 UTC -> London
          - 16:00:00 <= time < 24:00:00 UTC -> New York

        Strict boundary behavior:
          07:59:59.999 -> Asian
          08:00:00.000 -> London
          15:59:59.999 -> London
          16:00:00.000 -> New York
          23:59:59.999 -> New York
          00:00:00.000 (next day) -> Asian of new date
        """
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)

        t = dt.timetz().replace(tzinfo=None)
        utc_date = dt.date()

        if cls.ASIAN_START <= t < cls.LONDON_START:
            return utc_date, SessionType.ASIAN
        elif cls.LONDON_START <= t < cls.NY_START:
            return utc_date, SessionType.LONDON
        else:
            return utc_date, SessionType.NEW_YORK

    @classmethod
    def build_session_observations(
        cls,
        table: pa.Table,
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
    ) -> list[SessionObservation]:
        """Group PyArrow OHLCV table rows into SessionObservation objects partitioned by (date, session_type)."""
        if table.num_rows == 0:
            return []

        ts_pyarrow = table["timestamp"]
        open_col = table["open"].to_numpy()
        high_col = table["high"].to_numpy()
        low_col = table["low"].to_numpy()
        close_col = table["close"].to_numpy()

        # Compute C-level numpy int64 arrays for instant integer day and hour extraction
        ts_np = ts_pyarrow.to_numpy()
        days_int = ts_np.astype("datetime64[D]").astype(np.int64)
        hours = (ts_np.astype("datetime64[h]").astype(np.int64) % 24)

        # Session classification vector: 0=Asian, 1=London, 2=New York
        sess_codes = np.zeros(len(hours), dtype=np.uint8)
        sess_codes[(hours >= 8) & (hours < 16)] = 1
        sess_codes[hours >= 16] = 2

        sess_enum_map: dict[int, SessionType] = {0: SessionType.ASIAN, 1: SessionType.LONDON, 2: SessionType.NEW_YORK}
        raw_grouped_indices: dict[tuple[int, int], list[int]] = defaultdict(list)

        for i, (day_i, s_code) in enumerate(zip(days_int, sess_codes, strict=True)):
            raw_grouped_indices[(int(day_i), int(s_code))].append(i)

        epoch_date = date(1970, 1, 1)
        grouped_indices: dict[tuple[date, SessionType], list[int]] = {}
        for (day_val, code_val), idx_list in raw_grouped_indices.items():
            t_date = epoch_date + timedelta(days=day_val)
            grouped_indices[(t_date, sess_enum_map[code_val])] = idx_list

        observations: list[SessionObservation] = []

        # Sort key to ensure chronological order of output observations
        for (t_date, s_type), indices in sorted(grouped_indices.items(), key=lambda x: (x[0][0], x[0][1].value)):
            if not indices:
                continue

            first_i = indices[0]
            last_i = indices[-1]

            first_raw_ts = ts_pyarrow[first_i].as_py()
            last_raw_ts = ts_pyarrow[last_i].as_py()

            start_dt = first_raw_ts if isinstance(first_raw_ts, datetime) else datetime.fromtimestamp(first_raw_ts / 1e9, tz=UTC)
            end_dt = last_raw_ts if isinstance(last_raw_ts, datetime) else datetime.fromtimestamp(last_raw_ts / 1e9, tz=UTC)

            if start_dt.tzinfo is None:
                start_dt = start_dt.replace(tzinfo=UTC)
            if end_dt.tzinfo is None:
                end_dt = end_dt.replace(tzinfo=UTC)

            sess_high = float(high_col[indices].max())
            sess_low = float(low_col[indices].min())

            obs = SessionObservation(
                trading_date=t_date,
                session_type=s_type,
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                bars_count=len(indices),
                start_time=start_dt,
                end_time=end_dt,
                open_price=float(open_col[first_i]),
                high_price=sess_high,
                low_price=sess_low,
                close_price=float(close_col[last_i]),
            )
            observations.append(obs)

        return observations

    @classmethod
    def build_trading_day_blocks(
        cls,
        observations: list[SessionObservation],
        filter_weekends: bool = True,
    ) -> list[TradingDayBlock]:
        """Assemble a list of SessionObservation items into TradingDayBlock D_i objects grouped by UTC date."""
        blocks_map: dict[date, dict[SessionType, SessionObservation]] = defaultdict(dict)

        for obs in observations:
            if filter_weekends and obs.trading_date.weekday() >= 5:  # Saturday = 5, Sunday = 6
                continue
            blocks_map[obs.trading_date][obs.session_type] = obs

        blocks: list[TradingDayBlock] = []
        for t_date in sorted(blocks_map.keys()):
            sess_dict = blocks_map[t_date]
            block = TradingDayBlock(
                trading_date=t_date,
                asian=sess_dict.get(SessionType.ASIAN),
                london=sess_dict.get(SessionType.LONDON),
                new_york=sess_dict.get(SessionType.NEW_YORK),
            )
            blocks.append(block)

        return blocks

    @classmethod
    def build_blocks_from_table(
        cls,
        table: pa.Table,
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
        filter_weekends: bool = True,
    ) -> list[TradingDayBlock]:
        """Convenience method partitioning PyArrow Table directly into TradingDayBlock D_i structures."""
        observations = cls.build_session_observations(
            table=table, dataset_id=dataset_id, symbol=symbol, timeframe=timeframe
        )
        return cls.build_trading_day_blocks(observations, filter_weekends=filter_weekends)
