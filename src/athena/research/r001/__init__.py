"""R001 — Market Session Structure Research Program Package.

Provides isolated domain models, dataset input contracts, UTC session builders,
and trading-day block representations for R001.
"""

from athena.research.r001.data_contract import R001DataContract
from athena.research.r001.models import (
    DatasetReference,
    R001DataValidationError,
    R001Error,
    R001SessionBuilderError,
    SessionObservation,
    SessionType,
    SessionWindow,
    TradingDayBlock,
    get_expected_session_bars,
    get_min_required_session_bars,
)
from athena.research.r001.session_builder import SessionBuilder

R001Exception = R001Error

__all__ = [
    "DatasetReference",
    "R001DataContract",
    "R001DataValidationError",
    "R001Error",
    "R001Exception",
    "R001SessionBuilderError",
    "SessionBuilder",
    "SessionObservation",
    "SessionType",
    "SessionWindow",
    "TradingDayBlock",
    "get_expected_session_bars",
    "get_min_required_session_bars",
]
