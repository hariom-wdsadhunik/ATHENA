"""Standard quantitative feature transformers for ATHENA v2.

Implements vectorized feature transformations with zero look-ahead data leakage:
Fractional Differentiation, Rolling Volatility, Rolling Z-Score, RSI, and ATR.
"""

import numpy as np
import pyarrow as pa

from athena.core.exceptions import FeatureCalculationError
from athena.features.base import AbstractFeatureTransformer


def get_fractional_weights(d: float, size: int) -> np.ndarray:
    """Compute expansion weights for fractional differentiation.

    w_0 = 1, w_k = -w_{k-1} * (d - k + 1) / k
    """
    w = [1.0]
    for k in range(1, size):
        w.append(-w[-1] * (d - k + 1) / k)
    return np.array(w[::-1])


class FractionalDiffTransformer(AbstractFeatureTransformer):
    """Fractionally differenced time-series transformer for memory preservation & stationarity."""

    def __init__(self, d: float = 0.4, threshold: float = 1e-4, lookback_window: int = 50) -> None:
        super().__init__(name=f"frac_diff_{d}", category="stationarity", lookback_window=lookback_window)
        self.d = d
        self.threshold = threshold

    def transform(self, table: pa.Table) -> pa.Array:
        """Compute fractionally differenced series on close prices."""
        try:
            close_prices = table["close"].to_numpy()
            n = len(close_prices)
            weights = get_fractional_weights(self.d, self.lookback_window)

            # Keep weights exceeding absolute threshold
            weights = weights[np.abs(weights) >= self.threshold]
            window_len = len(weights)

            res = np.full(n, np.nan, dtype=np.float64)
            for i in range(window_len - 1, n):
                window = close_prices[i - window_len + 1 : i + 1]
                res[i] = np.dot(weights, window)

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"Fractional differentiation failed: {err}") from err


class RollingVolatilityTransformer(AbstractFeatureTransformer):
    """Rolling standard deviation of log returns."""

    def __init__(self, window: int = 20) -> None:
        super().__init__(name=f"vol_std_{window}", category="volatility", lookback_window=window)
        self.window = window

    def transform(self, table: pa.Table) -> pa.Array:
        """Compute rolling standard deviation of log returns."""
        try:
            close = table["close"].to_numpy()
            log_returns = np.zeros_like(close)
            log_returns[1:] = np.log(close[1:] / close[:-1])

            n = len(close)
            res = np.full(n, np.nan, dtype=np.float64)

            for i in range(self.window, n):
                sub = log_returns[i - self.window + 1 : i + 1]
                res[i] = np.std(sub, ddof=1)

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"Rolling volatility calculation failed: {err}") from err


class RollingZScoreTransformer(AbstractFeatureTransformer):
    """Rolling Z-score normalization: (x - mean) / std."""

    def __init__(self, window: int = 20) -> None:
        super().__init__(name=f"zscore_{window}", category="normalization", lookback_window=window)
        self.window = window

    def transform(self, table: pa.Table) -> pa.Array:
        """Compute rolling Z-score on close prices."""
        try:
            close = table["close"].to_numpy()
            n = len(close)
            res = np.full(n, np.nan, dtype=np.float64)

            for i in range(self.window - 1, n):
                sub = close[i - self.window + 1 : i + 1]
                mean = np.mean(sub)
                std = np.std(sub, ddof=1)
                if std > 1e-12:
                    res[i] = (close[i] - mean) / std
                else:
                    res[i] = 0.0

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"Rolling Z-score calculation failed: {err}") from err


class RSIFeatureTransformer(AbstractFeatureTransformer):
    """Relative Strength Index (RSI) momentum transformer."""

    def __init__(self, period: int = 14) -> None:
        super().__init__(name=f"mom_rsi_{period}", category="momentum", lookback_window=period + 1)
        self.period = period

    def transform(self, table: pa.Table) -> pa.Array:
        """Compute RSI indicator values."""
        try:
            close = table["close"].to_numpy()
            n = len(close)
            res = np.full(n, np.nan, dtype=np.float64)

            if n <= self.period:
                return pa.array(res, type=pa.float64())

            diff = np.diff(close)
            gains = np.where(diff > 0, diff, 0.0)
            losses = np.where(diff < 0, -diff, 0.0)

            for i in range(self.period, n):
                avg_gain = np.mean(gains[i - self.period : i])
                avg_loss = np.mean(losses[i - self.period : i])

                if avg_loss == 0:
                    res[i] = 100.0
                else:
                    rs = avg_gain / avg_loss
                    res[i] = 100.0 - (100.0 / (1.0 + rs))

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"RSI calculation failed: {err}") from err


class ATRFeatureTransformer(AbstractFeatureTransformer):
    """Average True Range (ATR) extreme volatility transformer."""

    def __init__(self, period: int = 14) -> None:
        super().__init__(name=f"vol_atr_{period}", category="volatility", lookback_window=period + 1)
        self.period = period

    def transform(self, table: pa.Table) -> pa.Array:
        """Compute True Range and ATR."""
        try:
            high = table["high"].to_numpy()
            low = table["low"].to_numpy()
            close = table["close"].to_numpy()
            n = len(close)

            res = np.full(n, np.nan, dtype=np.float64)
            if n <= self.period:
                return pa.array(res, type=pa.float64())

            tr = np.zeros(n, dtype=np.float64)
            tr[0] = high[0] - low[0]

            for i in range(1, n):
                tr1 = high[i] - low[i]
                tr2 = abs(high[i] - close[i - 1])
                tr3 = abs(low[i] - close[i - 1])
                tr[i] = max(tr1, tr2, tr3)

            for i in range(self.period, n):
                res[i] = np.mean(tr[i - self.period + 1 : i + 1])

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"ATR calculation failed: {err}") from err
