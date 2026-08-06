"""Adapter Registry and Factory for ATHENA Data Management Layer."""

from athena.core.exceptions import DataIngestionError
from athena.data.adapters.base import AbstractDataAdapter
from athena.data.adapters.binance import BinanceAdapter
from athena.data.adapters.mt5 import MT5DataAdapter
from athena.data.adapters.tradingview import TradingViewAdapter


class AdapterRegistry:
    """Registry mapping source_type strings to polymorphic AbstractDataAdapter instances."""

    def __init__(self) -> None:
        self._adapters: dict[str, AbstractDataAdapter] = {}

    def register(self, name: str, adapter: AbstractDataAdapter) -> None:
        """Register a new data adapter."""
        self._adapters[name.lower()] = adapter

    def get(self, name: str) -> AbstractDataAdapter:
        """Retrieve adapter by name."""
        key = name.lower()
        if key not in self._adapters:
            raise DataIngestionError(
                f"Unsupported data source type: '{name}'. Registered sources: {list(self._adapters.keys())}",
                context={"source_type": name},
            )
        return self._adapters[key]


# Global Adapter Registry Singleton
ADAPTER_REGISTRY = AdapterRegistry()
ADAPTER_REGISTRY.register("mt5", MT5DataAdapter())
ADAPTER_REGISTRY.register("tradingview", TradingViewAdapter())
ADAPTER_REGISTRY.register("binance", BinanceAdapter())
