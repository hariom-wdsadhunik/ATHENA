"""Abstract Feature Importance Protocol for ATHENA v2 Research Intelligence."""

from abc import ABC, abstractmethod

import pyarrow as pa

from athena.config import ExperimentConfig
from athena.intelligence.models import FeatureImportanceResult
from athena.orchestrator import ExperimentOrchestrator


class AbstractFeatureImportance(ABC):
    """Abstract base class for all feature importance calculators."""

    @abstractmethod
    def compute_importance(
        self,
        orchestrator: ExperimentOrchestrator,
        config: ExperimentConfig,
        data_table: pa.Table,
    ) -> FeatureImportanceResult:
        """Calculate feature importance for an experiment configuration and market dataset."""
        pass
