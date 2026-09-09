"""R001 — Market Session Structure Research Program Package.

Provides isolated domain models, dataset input contracts, UTC session builders,
and trading-day block representations for R001.
"""

from athena.research.r001.hypotheses import (
    H1Engine,
    H1Result,
    H2Engine,
    H2Result,
    H3Engine,
    H3Result,
    H4Engine,
    H4Result,
    PairwiseResult,
    R001CategoricalMCValidator,
    R001PreflightAuditor,
    StatisticalResultStatus,
)
from athena.research.r001.models import (
    DatasetReference,
    R001CategoricalMCResult,
    R001DataValidationError,
    R001Error,
    R001SessionBuilderError,
    SessionObservation,
    SessionState,
    SessionType,
    SessionWindow,
    TradingDayBlock,
    get_expected_session_bars,
)
from athena.research.r001.session_builder import SessionBuilder
from athena.research.r001.stats import (
    CochranQResult,
    FriedmanResult,
    McNemarResult,
    WilcoxonResult,
    cochran_q_test,
    friedman_test,
    holm_bonferroni_adjust,
    kendalls_w,
    mcnemar_test,
    paired_wilcoxon_test,
)

R001Exception = R001Error

__all__ = [
    "CochranQResult",
    "DatasetReference",
    "FriedmanResult",
    "H1Engine",
    "H1Result",
    "H2Engine",
    "H2Result",
    "H3Engine",
    "H3Result",
    "H4Engine",
    "H4Result",
    "McNemarResult",
    "PairwiseResult",
    "R001CategoricalMCResult",
    "R001CategoricalMCValidator",
    "R001DataContract",
    "R001DataValidationError",
    "R001Error",
    "R001Exception",
    "R001PreflightAuditor",
    "R001SessionBuilderError",
    "SessionBuilder",
    "SessionObservation",
    "SessionState",
    "SessionType",
    "SessionWindow",
    "StatisticalResultStatus",
    "TradingDayBlock",
    "WilcoxonResult",
    "cochran_q_test",
    "friedman_test",
    "get_expected_session_bars",
    "holm_bonferroni_adjust",
    "kendalls_w",
    "mcnemar_test",
    "paired_wilcoxon_test",
]
