"""Market execution drag models for ATHENA v2 simulation engine.

Defines AbstractDragModel, LinearSlippageModel, and SquareRootSlippageModel.
"""

from abc import ABC, abstractmethod

from athena.core.exceptions import ExecutionDragError
from athena.core.types import TradeSide


class AbstractDragModel(ABC):
    """Abstract base class for market execution fee and slippage drag calculations."""

    @abstractmethod
    def calculate_drag(self, price: float, quantity: float, side: TradeSide) -> tuple[float, float]:
        """Calculate transaction fee and price slippage drag.

        Args:
            price: Execution asset price.
            quantity: Base asset transaction quantity.
            side: Executed trade direction (BUY/SELL).

        Returns:
            Tuple of (fee_in_quote_currency, slippage_in_price_units).
        """


class LinearSlippageModel(AbstractDragModel):
    """Linear market drag model with fixed fee rate and linear slippage coefficient."""

    def __init__(self, fee_rate: float = 0.0005, slippage_coeff: float = 0.0001) -> None:
        if fee_rate < 0.0 or slippage_coeff < 0.0:
            raise ExecutionDragError("Fee rate and slippage coefficient must be non-negative.")
        self.fee_rate = fee_rate
        self.slippage_coeff = slippage_coeff

    def calculate_drag(self, price: float, quantity: float, side: TradeSide) -> tuple[float, float]:
        """Calculate linear fee and slippage drag."""
        if price <= 0.0 or quantity <= 0.0:
            raise ExecutionDragError(f"Invalid price ({price}) or quantity ({quantity}) for drag calculation.")

        notional = price * quantity
        fee = notional * self.fee_rate
        slippage = price * self.slippage_coeff
        return fee, slippage


class SquareRootSlippageModel(AbstractDragModel):
    """Square-root market impact slippage drag model based on participation volume."""

    def __init__(self, fee_rate: float = 0.0005, impact_coeff: float = 0.1) -> None:
        if fee_rate < 0.0 or impact_coeff < 0.0:
            raise ExecutionDragError("Fee rate and impact coefficient must be non-negative.")
        self.fee_rate = fee_rate
        self.impact_coeff = impact_coeff

    def calculate_drag(self, price: float, quantity: float, side: TradeSide) -> tuple[float, float]:
        """Calculate square-root impact slippage drag."""
        if price <= 0.0 or quantity <= 0.0:
            raise ExecutionDragError(f"Invalid price ({price}) or quantity ({quantity}) for drag calculation.")

        notional = price * quantity
        fee = notional * self.fee_rate
        # Square-root impact approximation
        slippage = price * self.impact_coeff * (quantity ** 0.5) * 0.001
        return fee, slippage
