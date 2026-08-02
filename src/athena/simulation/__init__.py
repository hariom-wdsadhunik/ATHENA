"""Simulation Engine package for ATHENA v2.

Provides Level 5 backtest simulator, market execution drag models, and SimulationResult containers.
"""

from athena.simulation.drag import AbstractDragModel, LinearSlippageModel, SquareRootSlippageModel
from athena.simulation.engine import Simulator
from athena.simulation.result import SimulationResult

# Convenient aliases for architectural backward compatibility
SimulationEngine = Simulator
LinearDragModel = LinearSlippageModel

__all__ = [
    "AbstractDragModel",
    "LinearDragModel",
    "LinearSlippageModel",
    "SimulationEngine",
    "SimulationResult",
    "Simulator",
    "SquareRootSlippageModel",
]
