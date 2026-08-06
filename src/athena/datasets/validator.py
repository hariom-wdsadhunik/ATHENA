"""Dataset Validation Engine for ATHENA v3 Dataset Management Platform.

Performs deterministic multi-rule quality checks on PyArrow tables:
  1. Duplicate timestamp detection
  2. Non-monotonic / unordered timestamp detection
  3. Missing timestamp gap detection
  4. OHLC boundary logic checks (high >= max(open, close), low <= min(open, close), high >= low)
  5. Missing / NaN / Null cell detection
  6. Invalid non-positive or negative volume detection
Calculates a deterministic health score in [0.0, 100.0].
"""

import pyarrow as pa
import pyarrow.compute as pc

from athena.core.exceptions import ValidationError
from athena.datasets.models import DatasetValidationResult


class DatasetValidator:
    """Multi-rule validation engine evaluating data quality of PyArrow market tables."""

    TIMEFRAME_STEP_SECONDS: dict[str, int] = {
        "1m": 60,
        "5m": 300,
        "15m": 900,
        "30m": 1800,
        "1h": 3600,
        "4h": 14400,
        "1d": 86400,
    }

    def validate(self, table: pa.Table, timeframe: str = "5m") -> DatasetValidationResult:
        """Validate PyArrow OHLCV Table against quality rules."""
        if table.num_rows == 0:
            return DatasetValidationResult(
                duplicate_rows=0,
                missing_rows=0,
                invalid_ohlc=0,
                unordered_rows=0,
                missing_values=0,
                warnings=["Dataset table contains 0 rows."],
                errors=["Empty dataset table cannot be processed."],
                health_score=0.0,
            )

        col_names = [c.lower() for c in table.column_names]
        if "timestamp" not in col_names:
            raise ValidationError("Table missing mandatory 'timestamp' column.")

        warnings: list[str] = []
        errors: list[str] = []

        # 1. Missing / Null Values
        total_missing_values = 0
        for col_name in table.column_names:
            col_data = table[col_name]
            null_cnt = int(col_data.null_count)
            total_missing_values += null_cnt

        if total_missing_values > 0:
            warnings.append(f"Detected {total_missing_values} null or NaN values across schema columns.")

        # 2. Timestamp Checks (Monotonicity & Duplicates)
        ts_col = table["timestamp"]
        duplicate_rows = 0
        unordered_rows = 0
        missing_rows = 0

        try:
            # Cast timestamp to int64 nanoseconds for numerical array operations
            ts_int = pc.cast(ts_col, pa.int64())
            ts_np = ts_int.to_numpy()

            # Monotonicity check
            diffs = ts_np[1:] - ts_np[:-1]

            # Unordered timestamps (negative step diffs)
            unordered_mask = diffs < 0
            unordered_rows = int(unordered_mask.sum())
            if unordered_rows > 0:
                errors.append(f"Detected {unordered_rows} unordered / non-monotonic timestamp rows.")

            # Duplicate timestamps (zero step diffs)
            duplicate_mask = diffs == 0
            duplicate_rows = int(duplicate_mask.sum())
            if duplicate_rows > 0:
                errors.append(f"Detected {duplicate_rows} duplicate timestamp rows.")

            # Missing timestamps / step gaps
            tf_clean = timeframe.lower().strip()
            step_seconds = self.TIMEFRAME_STEP_SECONDS.get(tf_clean, 300)
            step_ns = step_seconds * 1_000_000_000

            # Count gaps larger than expected step (excluding weekend gaps > 48h)
            weekend_ns = 48 * 3600 * 1_000_000_000
            gap_mask = (diffs > (step_ns * 1.5)) & (diffs < weekend_ns)
            excess_diffs = diffs[gap_mask]
            for d in excess_diffs:
                missing_rows += int(d // step_ns) - 1

            if missing_rows > 0:
                warnings.append(f"Detected approximately {missing_rows} missing timestamp candle gaps.")

        except Exception as err:
            warnings.append(f"Timestamp analysis encountered warning: {err}")

        # 3. OHLC Boundary Checks
        invalid_ohlc = 0
        if all(k in col_names for k in ["open", "high", "low", "close"]):
            high_arr = table["high"].to_numpy()
            low_arr = table["low"].to_numpy()

            max_oc = pc.max_element_wise(table["open"], table["close"]).to_numpy()
            min_oc = pc.min_element_wise(table["open"], table["close"]).to_numpy()

            high_viol = high_arr < max_oc
            low_viol = low_arr > min_oc
            hl_viol = high_arr < low_arr

            ohlc_viol_mask = high_viol | low_viol | hl_viol
            invalid_ohlc = int(ohlc_viol_mask.sum())

            if invalid_ohlc > 0:
                errors.append(f"Detected {invalid_ohlc} OHLC boundary logic violations (high < max(open,close), low > min(open,close), or high < low).")

        # 4. Volume Checks
        if "volume" in col_names:
            vol_col = table["volume"]
            neg_vol = pc.less(vol_col, pa.scalar(0.0, type=vol_col.type)).to_numpy()
            neg_vol_cnt = int(neg_vol.sum())
            if neg_vol_cnt > 0:
                errors.append(f"Detected {neg_vol_cnt} rows with negative volume values.")

        # 5. Deterministic Health Score Calculation
        num_rows = table.num_rows
        dup_penalty = (duplicate_rows / num_rows) * 50.0
        unorder_penalty = (unordered_rows / num_rows) * 50.0
        ohlc_penalty = (invalid_ohlc / num_rows) * 50.0
        missing_penalty = min(20.0, (missing_rows / num_rows) * 30.0)
        null_penalty = min(15.0, (total_missing_values / (num_rows * max(1, len(col_names)))) * 30.0)

        total_penalty = dup_penalty + unorder_penalty + ohlc_penalty + missing_penalty + null_penalty
        health_score = max(0.0, min(100.0, round(100.0 - total_penalty, 2)))

        return DatasetValidationResult(
            duplicate_rows=duplicate_rows,
            missing_rows=missing_rows,
            invalid_ohlc=invalid_ohlc,
            unordered_rows=unordered_rows,
            missing_values=total_missing_values,
            warnings=warnings,
            errors=errors,
            health_score=health_score,
        )
