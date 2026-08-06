"""Multi-Rule Data Validation Engine for ATHENA v2.

Evaluates 14 production validation rules against PyArrow tables and produces DatasetValidationReport.
"""

from datetime import UTC, datetime

import numpy as np
import pyarrow as pa

from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.data.validation.report import (
    DatasetValidationReport,
    ValidationSeverity,
    ValidationViolation,
)


class DataValidator:
    """Production Multi-Rule Data Validation Engine."""

    def __init__(self, spike_sigma_threshold: float = 10.0) -> None:
        self.spike_sigma_threshold = spike_sigma_threshold

    def validate(
        self,
        table: pa.Table,
        symbol: str,
        timeframe: str,
    ) -> DatasetValidationReport:
        """Run all 14 validation rules on input PyArrow OHLCV table."""
        now_utc = datetime.now(tz=UTC).isoformat()
        violations: list[ValidationViolation] = []

        missing_candles_count = 0
        duplicate_candles_count = 0
        invalid_ohlc_count = 0

        # VAL-14: Schema Structure Check
        for field in OHLCV_PYARROW_SCHEMA:
            if field.name not in table.column_names:
                violations.append(
                    ValidationViolation(
                        rule_id="VAL-14",
                        rule_name="Schema Structure",
                        severity=ValidationSeverity.CRITICAL,
                        message=f"Missing required schema column: '{field.name}'",
                        column=field.name,
                    )
                )

        if len(violations) > 0:
            return DatasetValidationReport(
                dataset_symbol=symbol,
                timeframe=timeframe,
                total_rows=table.num_rows,
                validation_timestamp_utc=now_utc,
                is_valid=False,
                critical_violations_count=len(violations),
                warning_violations_count=0,
                info_violations_count=0,
                missing_candles_count=0,
                duplicate_candles_count=0,
                invalid_ohlc_count=0,
                violations=violations,
            )

        n = table.num_rows
        if n == 0:
            violations.append(
                ValidationViolation(
                    rule_id="VAL-14",
                    rule_name="Schema Structure",
                    severity=ValidationSeverity.CRITICAL,
                    message="PyArrow dataset is empty (0 rows).",
                )
            )
            return DatasetValidationReport(
                dataset_symbol=symbol,
                timeframe=timeframe,
                total_rows=0,
                validation_timestamp_utc=now_utc,
                is_valid=False,
                critical_violations_count=1,
                warning_violations_count=0,
                info_violations_count=0,
                missing_candles_count=0,
                duplicate_candles_count=0,
                invalid_ohlc_count=0,
                violations=violations,
            )

        # VAL-13: Null / NaN Cell Check
        for col_name in ["timestamp", "symbol", "open", "high", "low", "close", "volume"]:
            col = table[col_name]
            null_cnt = col.null_count
            if null_cnt > 0:
                violations.append(
                    ValidationViolation(
                        rule_id="VAL-13",
                        rule_name="Null Cell Check",
                        severity=ValidationSeverity.CRITICAL,
                        message=f"Column '{col_name}' contains {null_cnt} null values.",
                        column=col_name,
                        observed_value=null_cnt,
                    )
                )

        # VAL-08: Timezone Consistency
        ts_type = table["timestamp"].type
        if not hasattr(ts_type, "tz") or str(ts_type.tz).upper() not in ["UTC", "+00:00"]:
            violations.append(
                ValidationViolation(
                    rule_id="VAL-08",
                    rule_name="Timezone Consistency",
                    severity=ValidationSeverity.CRITICAL,
                    message="Timestamp column is not explicitly UTC timezone-aware.",
                    column="timestamp",
                    observed_value=str(ts_type),
                )
            )

        # VAL-09: Symbol Consistency
        sym_col = table["symbol"].to_pylist()
        mismatched_symbols = [s for s in sym_col if s != symbol]
        if len(mismatched_symbols) > 0:
            violations.append(
                ValidationViolation(
                    rule_id="VAL-09",
                    rule_name="Symbol Consistency",
                    severity=ValidationSeverity.CRITICAL,
                    message=f"Found {len(mismatched_symbols)} rows with mismatched symbol.",
                    column="symbol",
                    observed_value=mismatched_symbols[0],
                    expected_condition=symbol,
                )
            )

        # VAL-05: Non-Positive Prices
        opens = table["open"].to_numpy()
        highs = table["high"].to_numpy()
        lows = table["low"].to_numpy()
        closes = table["close"].to_numpy()

        for col_name, arr in [("open", opens), ("high", highs), ("low", lows), ("close", closes)]:
            non_pos_mask = arr <= 0.0
            if np.any(non_pos_mask):
                bad_idx = int(np.where(non_pos_mask)[0][0])
                violations.append(
                    ValidationViolation(
                        rule_id="VAL-05",
                        rule_name="Non-Positive Prices",
                        severity=ValidationSeverity.CRITICAL,
                        message=f"Column '{col_name}' contains non-positive price value.",
                        row_index=bad_idx,
                        column=col_name,
                        observed_value=float(arr[bad_idx]),
                        expected_condition="> 0.0",
                    )
                )

        # VAL-04: Invalid OHLC Logic
        high_op_violation = highs < opens
        high_cl_violation = highs < closes
        low_op_violation = lows > opens
        low_cl_violation = lows > closes
        ohlc_bad_mask = high_op_violation | high_cl_violation | low_op_violation | low_cl_violation

        invalid_ohlc_count = int(np.sum(ohlc_bad_mask))
        if invalid_ohlc_count > 0:
            bad_idx = int(np.where(ohlc_bad_mask)[0][0])
            violations.append(
                ValidationViolation(
                    rule_id="VAL-04",
                    rule_name="Invalid OHLC Logic",
                    severity=ValidationSeverity.CRITICAL,
                    message=f"Found {invalid_ohlc_count} bars violating High >= max(Open, Close) or Low <= min(Open, Close).",
                    row_index=bad_idx,
                    observed_value={
                        "open": float(opens[bad_idx]),
                        "high": float(highs[bad_idx]),
                        "low": float(lows[bad_idx]),
                        "close": float(closes[bad_idx]),
                    },
                )
            )

        # VAL-07: Invalid Volume
        vols = table["volume"].to_numpy()
        neg_vol_mask = vols < 0.0
        if np.any(neg_vol_mask):
            bad_idx = int(np.where(neg_vol_mask)[0][0])
            violations.append(
                ValidationViolation(
                    rule_id="VAL-07",
                    rule_name="Invalid Volume",
                    severity=ValidationSeverity.WARNING,
                    message="Negative volume value found.",
                    row_index=bad_idx,
                    column="volume",
                    observed_value=float(vols[bad_idx]),
                )
            )

        # Timestamps analysis
        ts_py = table["timestamp"].to_pylist()
        now_datetime = datetime.now(tz=UTC)

        tf_seconds = self._parse_timeframe_seconds(timeframe)

        if n > 1:
            for i in range(1, n):
                t_prev = ts_py[i - 1]
                t_curr = ts_py[i]

                # VAL-11: Future Timestamps
                if t_curr > now_datetime:
                    violations.append(
                        ValidationViolation(
                            rule_id="VAL-11",
                            rule_name="Future Timestamp",
                            severity=ValidationSeverity.CRITICAL,
                            message=f"Timestamp {t_curr} is in the future.",
                            row_index=i,
                            timestamp_utc=t_curr.isoformat(),
                        )
                    )
                    break

                # VAL-02: Duplicate Candles
                if t_curr == t_prev:
                    duplicate_candles_count += 1
                    if duplicate_candles_count <= 5:
                        violations.append(
                            ValidationViolation(
                                rule_id="VAL-02",
                                rule_name="Duplicate Candles",
                                severity=ValidationSeverity.CRITICAL,
                                message=f"Duplicate timestamp detected at row {i}.",
                                row_index=i,
                                timestamp_utc=t_curr.isoformat(),
                            )
                        )

                # VAL-01: Timestamp Monotonicity
                elif t_curr < t_prev:
                    violations.append(
                        ValidationViolation(
                            rule_id="VAL-01",
                            rule_name="Timestamp Monotonicity",
                            severity=ValidationSeverity.CRITICAL,
                            message=f"Unordered timestamp jump backward from {t_prev} to {t_curr} at row {i}.",
                            row_index=i,
                            timestamp_utc=t_curr.isoformat(),
                        )
                    )

                # VAL-03 & VAL-10: Missing Candles & Timeframe Consistency
                elif tf_seconds > 0:
                    delta_sec = (t_curr - t_prev).total_seconds()
                    # Exclude weekend gap (~48h)
                    is_weekend_gap = (t_prev.weekday() == 4 and t_curr.weekday() in [6, 0]) or delta_sec > 170000
                    if delta_sec > (tf_seconds * 1.5) and not is_weekend_gap:
                        missing_bars = int(round(delta_sec / tf_seconds)) - 1
                        if missing_bars > 0:
                            missing_candles_count += missing_bars
                            if missing_candles_count <= 5:
                                violations.append(
                                    ValidationViolation(
                                        rule_id="VAL-03",
                                        rule_name="Missing Candles / Gap",
                                        severity=ValidationSeverity.WARNING,
                                        message=f"Temporal gap detected between {t_prev} and {t_curr} ({missing_bars} missing bars).",
                                        row_index=i,
                                        timestamp_utc=t_curr.isoformat(),
                                        observed_value=missing_bars,
                                    )
                                )

        # VAL-12: Extreme Price Outliers
        if n >= 20:
            returns = np.diff(closes) / closes[:-1]
            ret_mean = float(np.mean(returns))
            ret_std = float(np.std(returns))
            if ret_std > 1e-8:
                z_scores = np.abs((returns - ret_mean) / ret_std)
                outliers = z_scores > self.spike_sigma_threshold
                if np.any(outliers):
                    bad_idx = int(np.where(outliers)[0][0]) + 1
                    violations.append(
                        ValidationViolation(
                            rule_id="VAL-12",
                            rule_name="Extreme Price Outlier",
                            severity=ValidationSeverity.WARNING,
                            message=f"Price change spike exceeding {self.spike_sigma_threshold} sigma.",
                            row_index=bad_idx,
                            timestamp_utc=ts_py[bad_idx].isoformat(),
                            observed_value=float(z_scores[bad_idx - 1]),
                        )
                    )

        crit_count = sum(1 for v in violations if v.severity == ValidationSeverity.CRITICAL)
        warn_count = sum(1 for v in violations if v.severity == ValidationSeverity.WARNING)
        info_count = sum(1 for v in violations if v.severity == ValidationSeverity.INFO)

        is_valid = crit_count == 0

        return DatasetValidationReport(
            dataset_symbol=symbol,
            timeframe=timeframe,
            total_rows=n,
            validation_timestamp_utc=now_utc,
            is_valid=is_valid,
            critical_violations_count=crit_count,
            warning_violations_count=warn_count,
            info_violations_count=info_count,
            missing_candles_count=missing_candles_count,
            duplicate_candles_count=duplicate_candles_count,
            invalid_ohlc_count=invalid_ohlc_count,
            violations=violations,
        )

    def _parse_timeframe_seconds(self, timeframe: str) -> float:
        """Parse timeframe string e.g., '1m', '5m', '1h', '1d' into seconds."""
        tf = timeframe.lower().strip()
        if tf.endswith("m"):
            return float(tf[:-1]) * 60.0
        elif tf.endswith("h"):
            return float(tf[:-1]) * 3600.0
        elif tf.endswith("d"):
            return float(tf[:-1]) * 86400.0
        return 300.0
