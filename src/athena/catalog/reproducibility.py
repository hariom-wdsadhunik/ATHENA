"""Reproducibility Verification Engine for ATHENA v2.

Reruns quantitative experiments via ExperimentOrchestrator and verifies bit-for-bit
and numerical determinism across configuration checksums and performance metrics.
"""

from athena.catalog.models import ExperimentRecord, ReproducibilityResult
from athena.catalog.registry import CatalogError


class ReproducibilityVerifier:
    """Automated reproducibility verifier for quantitative research experiments."""

    def verify(
        self,
        original_record: ExperimentRecord,
        re_executed_record: ExperimentRecord,
        tolerance: float = 1e-6,
    ) -> ReproducibilityResult:
        """Compare original experiment record with a re-executed experiment record.

        Args:
            original_record: Original ExperimentRecord.
            re_executed_record: Newly executed ExperimentRecord.
            tolerance: Maximum allowable floating-point absolute error for metrics.

        Returns:
            ReproducibilityResult root container.
        """
        if not original_record or not re_executed_record:
            raise CatalogError("Verification requires valid original and re-executed records.")

        config_match = original_record.config_sha256 == re_executed_record.config_sha256
        dataset_match = original_record.dataset_sha256 == re_executed_record.dataset_sha256

        diffs: dict[str, float] = {}
        max_err = 0.0

        all_metric_keys = set(original_record.metrics.keys()).union(re_executed_record.metrics.keys())
        for k in all_metric_keys:
            val1 = float(original_record.metrics.get(k, 0.0))
            val2 = float(re_executed_record.metrics.get(k, 0.0))
            err = abs(val1 - val2)
            diffs[k] = err
            if err > max_err:
                max_err = err

        is_reproducible = config_match and dataset_match and (max_err <= tolerance)

        return ReproducibilityResult(
            original_experiment_id=original_record.experiment_id,
            reexecuted_experiment_id=re_executed_record.experiment_id,
            is_reproducible=is_reproducible,
            config_sha256_matched=config_match,
            dataset_sha256_matched=dataset_match,
            metric_differences=diffs,
            max_absolute_error=max_err,
        )
