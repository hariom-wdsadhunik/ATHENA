"""Feature Pipeline for ATHENA v2.

Orchestrates sequential feature transformation execution with automated zero look-ahead bias audit checks.
"""

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from athena.core.exceptions import FeatureCalculationError, LookAheadLeakageError
from athena.data.schemas import OHLCV_PYARROW_SCHEMA, validate_pyarrow_schema
from athena.features.base import AbstractFeatureTransformer, FeatureMatrix


class FeaturePipeline:
    """Orchestrates quantitative feature transformers and verifies zero temporal leakage."""

    def __init__(self, audit_leakage: bool = True) -> None:
        self.audit_leakage = audit_leakage

    def transform(
        self,
        table: pa.Table,
        transformers: list[AbstractFeatureTransformer],
    ) -> FeatureMatrix:
        """Transform market data table into an immutable FeatureMatrix.

        Args:
            table: Input PyArrow table matching OHLCV schema.
            transformers: Sequence of feature transformers to execute.

        Returns:
            FeatureMatrix wrapping combined table with original metadata and feature columns.

        Raises:
            LookAheadLeakageError: If zero-leakage audit fails (feature value at t changes when modifying future prices t + k).
            FeatureCalculationError: If calculation raises exception or encounters illegal state.
        """

        validate_pyarrow_schema(table, OHLCV_PYARROW_SCHEMA)

        if not transformers:
            raise FeatureCalculationError("Feature pipeline requires at least one transformer.")

        new_columns = list(table.columns)
        new_schema_fields = list(table.schema)

        for transformer in transformers:
            try:
                feature_col = transformer.transform(table)
            except Exception as err:
                raise FeatureCalculationError(f"Transformer '{transformer.name}' failed: {err}") from err

            # Zero Look-Ahead Audit Verification
            if self.audit_leakage:
                self._verify_zero_leakage(table, transformer, feature_col)

            field = pa.field(transformer.name, pa.float64())
            new_columns.append(feature_col)
            new_schema_fields.append(field)

        feature_table = pa.Table.from_arrays(new_columns, schema=pa.schema(new_schema_fields))
        return FeatureMatrix(feature_table)

    def _verify_zero_leakage(
        self,
        table: pa.Table,
        transformer: AbstractFeatureTransformer,
        baseline_col: pa.Array | pa.ChunkedArray,
    ) -> None:
        """Verify zero look-ahead data leakage by perturbing future prices at t > T.

        If feature value at t changes when prices at t + k are perturbed, look-ahead bias is detected.
        """
        n = table.num_rows
        if n < 5:
            return

        # Pick cutoff T at 50% of series
        cutoff_t = n // 2

        # Perturb close prices strictly AFTER cutoff_t
        close_np = table["close"].to_numpy().copy()
        close_np[cutoff_t + 1 :] += 1000.0  # Massive future price perturbation

        # Re-create perturbed table
        cols = []
        for name in table.column_names:
            if name == "close":
                cols.append(pa.array(close_np, type=pa.float64()))
            else:
                cols.append(table[name])

        perturbed_table = pa.Table.from_arrays(cols, schema=table.schema)

        try:
            perturbed_col = transformer.transform(perturbed_table)
        except Exception as err:
            raise FeatureCalculationError(
                f"Zero-leakage audit failed for transformer '{transformer.name}': "
                f"Transformation on perturbed synthetic data raised an exception: {err}"
            ) from err

        # Extract values up to cutoff_t (t <= T)
        base_arr = baseline_col.to_numpy()[: cutoff_t + 1]
        pert_arr = perturbed_col.to_numpy()[: cutoff_t + 1]

        # Ignore NaNs during initial lookback
        valid_mask = ~np.isnan(base_arr) & ~np.isnan(pert_arr)

        if np.any(valid_mask):
            diff = np.abs(base_arr[valid_mask] - pert_arr[valid_mask])
            if np.max(diff) > 1e-8:
                raise LookAheadLeakageError(
                    f"Look-ahead data leakage detected in transformer '{transformer.name}': "
                    f"Feature values at t <= {cutoff_t} changed when future prices t > {cutoff_t} were perturbed.",
                    context={"transformer": transformer.name, "max_diff": float(np.max(diff))},
                )
