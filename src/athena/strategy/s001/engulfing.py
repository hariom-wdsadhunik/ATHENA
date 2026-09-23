"""Engulfing pattern detector for Strategy S001.

Strict body-only engulfing with size ratio threshold and boundary equality rejection.
"""

from athena.strategy.s001.models import SignalDirection


class EngulfingPatternDetector:
    """Detects strict body engulfing patterns for S001 confirmation.

    Invariants:
    1. Body engulfing only (wicks are ignored).
    2. Current body must be >= 1.1 * previous body.
    3. Strict equality rejection: if Close[k] == Open[k-1], reject confirmation.
    4. Direction alignment: Bullish for LONG setups, Bearish for SHORT setups.
    """

    def __init__(self, body_multiplier: float = 1.1) -> None:
        self.body_multiplier = body_multiplier

    def is_bullish_engulfing(
        self,
        prev_open: float,
        prev_close: float,
        curr_open: float,
        curr_close: float,
    ) -> bool:
        """Check for strict bullish body engulfing pattern.

        Conditions:
        - Previous bar bearish: Close[k-1] < Open[k-1]
        - Current bar bullish: Close[k] > Open[k]
        - Body engulfing: Open[k] <= Close[k-1] and Close[k] > Open[k-1]
        - Strict boundary equality: If Close[k] == Open[k-1], REJECT.
        - Relative body size: (Close[k] - Open[k]) >= 1.1 * (Open[k-1] - Close[k-1])
        """
        # Previous bar must be strictly bearish
        if prev_close >= prev_open:
            return False

        # Current bar must be strictly bullish
        if curr_close <= curr_open:
            return False

        # Strict boundary equality rejection
        if curr_close == prev_open:
            return False

        # Body engulfing conditions
        if curr_open > prev_close or curr_close < prev_open:
            return False

        prev_body = prev_open - prev_close
        curr_body = curr_close - curr_open

        # Relative body size multiplier check
        return curr_body >= (self.body_multiplier * prev_body)

    def is_bearish_engulfing(
        self,
        prev_open: float,
        prev_close: float,
        curr_open: float,
        curr_close: float,
    ) -> bool:
        """Check for strict bearish body engulfing pattern.

        Conditions:
        - Previous bar bullish: Close[k-1] > Open[k-1]
        - Current bar bearish: Close[k] < Open[k]
        - Body engulfing: Open[k] >= Close[k-1] and Close[k] < Open[k-1]
        - Strict boundary equality: If Close[k] == Open[k-1], REJECT.
        - Relative body size: (Open[k] - Close[k]) >= 1.1 * (Close[k-1] - Open[k-1])
        """
        # Previous bar must be strictly bullish
        if prev_close <= prev_open:
            return False

        # Current bar must be strictly bearish
        if curr_close >= curr_open:
            return False

        # Strict boundary equality rejection
        if curr_close == prev_open:
            return False

        # Body engulfing conditions
        if curr_open < prev_close or curr_close > prev_open:
            return False

        prev_body = prev_close - prev_open
        curr_body = curr_open - curr_close

        # Relative body size multiplier check
        return curr_body >= (self.body_multiplier * prev_body)

    def check_engulfing(
        self,
        direction: SignalDirection,
        prev_open: float,
        prev_close: float,
        curr_open: float,
        curr_close: float,
    ) -> bool:
        """Validate engulfing candle against expected signal direction."""
        if direction == SignalDirection.LONG:
            return self.is_bullish_engulfing(prev_open, prev_close, curr_open, curr_close)
        return self.is_bearish_engulfing(prev_open, prev_close, curr_open, curr_close)

