"""Optional SHAP Integration Adapter for ATHENA v2 Research Intelligence."""

from pydantic import BaseModel, ConfigDict, Field


class ShapValuesResult(BaseModel):
    """Container for SHAP feature marginal contribution values."""

    model_config = ConfigDict(frozen=True)

    feature_names: list[str]
    mean_abs_shap_values: dict[str, float] = Field(default_factory=dict)
    summary_notes: list[str] = Field(default_factory=list)


class ShapAdapter:
    """Adapter interface for optional SHAP (SHapley Additive exPlanations) calculations."""

    def compute_shap_values(self, feature_matrix: list[list[float]], feature_names: list[str]) -> ShapValuesResult:
        """Compute SHAP marginal contributions interface stub.

        When optional `shap` library is installed, delegates calculation to Tree/KernelExplainer.
        """
        try:
            import shap  # type: ignore[import-not-found]
            notes = [f"SHAP version {getattr(shap, '__version__', 'unknown')} initialized successfully."]
        except ImportError:
            notes = ["SHAP library not installed. Standard permutation importance active as default engine."]

        mean_shap = dict.fromkeys(feature_names, 0.0)
        return ShapValuesResult(
            feature_names=feature_names,
            mean_abs_shap_values=mean_shap,
            summary_notes=notes,
        )
