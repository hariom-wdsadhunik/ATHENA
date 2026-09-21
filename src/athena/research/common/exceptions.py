"""Exceptions for ATHENA research common infrastructure.

Enforces strict fail-closed error semantics for research pipelines.
"""

from athena.core.exceptions import DataError


class InsufficientPreSampleError(DataError):
    """Raised when available pre-sample history is less than the required warm-up window.

    Enforces strict fail-closed research semantics: execution must abort immediately
    without emitting partial study results or un-warmed regime classifications.
    """

    def __init__(
        self,
        symbol: str,
        available_days: int,
        required_days: int,
        message: str = "",
    ) -> None:
        msg = message or (
            f"Insufficient pre-sample history for {symbol}: "
            f"available={available_days} trading days, required={required_days} trading days (canonical minimum: 14). "
            f"Execution failed closed; zero study results emitted."
        )
        super().__init__(msg)
        self.symbol = symbol
        self.available_days = available_days
        self.required_days = required_days
