"""Standard quantitative feature transformers for ATHENA v2."""

import numpy as np
import pyarrow as pa

from athena.core.exceptions import FeatureCalculationError
from athena.core.registry import Registry
from athena.features.base import AbstractFeatureTransformer

FEATURE_TRANSFORMER_REGISTRY = Registry[AbstractFeatureTransformer]("feature_transformers")


def get_fractional_weights(d: float, size: int) -> np.ndarray:
    w = [1.0]
    for k in range(1, size):
        w.append(-w[-1] * (d - k + 1) / k)
    return np.array(w[::-1])


@FEATURE_TRANSFORMER_REGISTRY.register("FractionalDiffTransformer")
class FractionalDiffTransformer(AbstractFeatureTransformer):
    """Fractionally differenced time-series transformer for memory preservation & stationarity."""

    def __init__(self, d: float = 0.4, threshold: float = 1e-4, lookback_window: int = 50) -> None:
        super().__init__(name=f"frac_diff_{d}", category="stationarity", lookback_window=lookback_window)
        self.d = d
        self.threshold = threshold

    def transform(self, table: pa.Table) -> pa.Array:
        try:
            close_prices = table["close"].to_numpy()
            n = len(close_prices)
            weights = get_fractional_weights(self.d, self.lookback_window)
            weights = weights[np.abs(weights) >= self.threshold]
            window_len = len(weights)

            res = np.full(n, np.nan, dtype=np.float64)
            if n < window_len:
                return pa.array(res, type=pa.float64())

            windows = np.lib.stride_tricks.sliding_window_view(close_prices, window_len)
            res[window_len - 1 :] = windows @ weights

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"Fractional differentiation failed: {err}") from err


@FEATURE_TRANSFORMER_REGISTRY.register("RollingVolatilityTransformer")
class RollingVolatilityTransformer(AbstractFeatureTransformer):
    """Rolling standard deviation of log returns."""

    def __init__(self, window: int = 20) -> None:
        super().__init__(name=f"vol_std_{window}", category="volatility", lookback_window=window)
        self.window = window

    def transform(self, table: pa.Table) -> pa.Array:
        try:
            close = table["close"].to_numpy()
            n = len(close)
            res = np.full(n, np.nan, dtype=np.float64)
            if n <= self.window:
                return pa.array(res, type=pa.float64())

            log_returns = np.zeros_like(close)
            log_returns[1:] = np.log(close[1:] / close[:-1])

            windows = np.lib.stride_tricks.sliding_window_view(log_returns, self.window)
            res[self.window :] = np.std(windows[1:], axis=1, ddof=1)

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"Rolling volatility calculation failed: {err}") from err


@FEATURE_TRANSFORMER_REGISTRY.register("RollingZScoreTransformer")
class RollingZScoreTransformer(AbstractFeatureTransformer):
    """Rolling Z-score normalization: (x - mean) / std."""

    def __init__(self, window: int = 20) -> None:
        super().__init__(name=f"zscore_{window}", category="normalization", lookback_window=window)
        self.window = window

    def transform(self, table: pa.Table) -> pa.Array:
        try:
            close = table["close"].to_numpy()
            n = len(close)
            res = np.full(n, np.nan, dtype=np.float64)
            if n < self.window:
                return pa.array(res, type=pa.float64())

            windows = np.lib.stride_tricks.sliding_window_view(close, self.window)
            means = np.mean(windows, axis=1)
            stds = np.std(windows, axis=1, ddof=1)

            curr_close = close[self.window - 1 :]
            valid = stds > 1e-12
            zscores = np.where(valid, (curr_close - means) / np.where(valid, stds, 1.0), 0.0)
            res[self.window - 1 :] = zscores

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"Rolling Z-score calculation failed: {err}") from err


@FEATURE_TRANSFORMER_REGISTRY.register("RSIFeatureTransformer")
class RSIFeatureTransformer(AbstractFeatureTransformer):
    """Relative Strength Index (RSI) momentum transformer."""

    def __init__(self, period: int = 14) -> None:
        super().__init__(name=f"mom_rsi_{period}", category="momentum", lookback_window=period + 1)
        self.period = period

    def transform(self, table: pa.Table) -> pa.Array:
        try:
            close = table["close"].to_numpy()
            n = len(close)
            res = np.full(n, np.nan, dtype=np.float64)

            if n <= self.period:
                return pa.array(res, type=pa.float64())

            diff = np.diff(close)
            gains = np.where(diff > 0, diff, 0.0)
            losses = np.where(diff < 0, -diff, 0.0)

            gain_windows = np.lib.stride_tricks.sliding_window_view(gains, self.period)
            loss_windows = np.lib.stride_tricks.sliding_window_view(losses, self.period)

            avg_gains = np.mean(gain_windows, axis=1)
            avg_losses = np.mean(loss_windows, axis=1)

            rsi_vals = np.where(
                avg_losses == 0,
                100.0,
                100.0 - (100.0 / (1.0 + (avg_gains / np.where(avg_losses == 0, 1.0, avg_losses)))),
            )
            res[self.period :] = rsi_vals

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"RSI calculation failed: {err}") from err


@FEATURE_TRANSFORMER_REGISTRY.register("ATRFeatureTransformer")
class ATRFeatureTransformer(AbstractFeatureTransformer):
    """Average True Range (ATR) extreme volatility transformer."""

    def __init__(self, period: int = 14) -> None:
        super().__init__(name=f"vol_atr_{period}", category="volatility", lookback_window=period + 1)
        self.period = period

    def transform(self, table: pa.Table) -> pa.Array:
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

            tr1 = high[1:] - low[1:]
            tr2 = np.abs(high[1:] - close[:-1])
            tr3 = np.abs(low[1:] - close[:-1])
            tr[1:] = np.maximum(tr1, np.maximum(tr2, tr3))

            tr_windows = np.lib.stride_tricks.sliding_window_view(tr, self.period)
            res[self.period :] = np.mean(tr_windows[1:], axis=1)

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"ATR calculation failed: {err}") from err


@FEATURE_TRANSFORMER_REGISTRY.register("WilliamsFractalTransformer")
class WilliamsFractalTransformer(AbstractFeatureTransformer):
    """Williams Fractal feature transformer.

    Identifies 5-bar Williams Fractals. Emits +1 for high fractal, -1 for low fractal, 0 otherwise.
    Strictly causal: a fractal centered at bar t is confirmed only at bar t+2, so signal appears at t+2.
    """

    def __init__(self, period: int = 2) -> None:
        super().__init__(name=f"fractal_{period}", category="market_structure", lookback_window=period * 2 + 1)
        self.period = period

    def transform(self, table: pa.Table) -> pa.Array:
        try:
            high = table["high"].to_numpy()
            low = table["low"].to_numpy()
            n = len(high)

            res = np.zeros(n, dtype=np.float64)
            if n < 5:
                return pa.array(res, type=pa.float64())

            for t in range(2, n - 2):
                conf_idx = t + 2
                if (
                    high[t] > high[t - 2]
                    and high[t] > high[t - 1]
                    and high[t] > high[t + 1]
                    and high[t] > high[t + 2]
                ):
                    res[conf_idx] = 1.0
                elif (
                    low[t] < low[t - 2]
                    and low[t] < low[t - 1]
                    and low[t] < low[t + 1]
                    and low[t] < low[t + 2]
                ):
                    res[conf_idx] = -1.0

            return pa.array(res, type=pa.float64())
        except Exception as err:
            raise FeatureCalculationError(f"Williams Fractal calculation failed: {err}") from err

