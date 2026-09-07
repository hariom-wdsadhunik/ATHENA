"""CitationValidator for AI Research Scientist (ENG-22 / Task 21.4).

Provides a 100% deterministic, offline scientific-integrity gate verifying
that structured LLM Scientist responses are grounded in authoritative EvidenceBundle artifacts.
"""

import math
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from athena.features import FEATURE_TRANSFORMER_REGISTRY
from athena.scientist.evidence.bundle import EvidenceBundle
from athena.scientist.llm.response import (
    ClaimType,
    ScientistLLMResponse,
    ScientistResponseStatus,
)
from athena.strategy import STRATEGY_REGISTRY


class CitationValidationStatus(StrEnum):
    """Overall status of citation and claim validation."""

    VALID = "VALID"
    INVALID = "INVALID"
    PARTIAL = "PARTIAL"


class ClaimValidationDetail(BaseModel):
    """Detailed verification record for a single ScientistClaim."""

    model_config = ConfigDict(frozen=True)

    claim_id: str = Field(description="Target claim ID")
    statement: str = Field(description="Assertion statement text")
    claim_type: ClaimType = Field(description="Semantic claim type")
    is_valid: bool = Field(description="True if claim citations are valid and grounded")
    verification_status: Literal["VERIFIED", "UNSUPPORTED", "UNVERIFIABLE", "CONTRADICTED"] = Field(
        description="Deterministic verification classification"
    )
    citation_ids: list[str] = Field(default_factory=list, description="Citations attached to claim")
    missing_citation_ids: list[str] = Field(
        default_factory=list, description="Citations missing from EvidenceBundle"
    )
    reason: str = Field(default="", description="Verification explanation")


class MetricClaimValidationDetail(BaseModel):
    """Detailed verification record for a single MetricClaim."""

    model_config = ConfigDict(frozen=True)

    metric_name: str = Field(description="Target metric name")
    claimed_value: float | None = Field(description="Value claimed by LLM")
    authoritative_value: float | None = Field(description="Authoritative metric value from EvidenceBundle")
    is_valid: bool = Field(description="True if claimed value strictly matches authoritative value")
    citation_ids: list[str] = Field(default_factory=list, description="Citations attached to metric claim")
    reason: str = Field(default="", description="Verification explanation")


class CitationValidationResult(BaseModel):
    """Immutable machine-readable outcome of CitationValidator execution."""

    model_config = ConfigDict(frozen=True)

    status: CitationValidationStatus = Field(description="Overall validation status (VALID, INVALID, PARTIAL)")
    bundle_id: str = Field(description="Target EvidenceBundle bundle_id")
    response_id: str = Field(description="Target ScientistLLMResponse response_id")
    validated_citation_ids: list[str] = Field(
        default_factory=list, description="Citations successfully resolved"
    )
    invalid_citation_ids: list[str] = Field(
        default_factory=list, description="Citations failing resolution"
    )
    claim_details: list[ClaimValidationDetail] = Field(
        default_factory=list, description="Per-claim verification details"
    )
    metric_claim_details: list[MetricClaimValidationDetail] = Field(
        default_factory=list, description="Per-metric-claim verification details"
    )
    validated_strategies: list[str] = Field(
        default_factory=list, description="Strategies confirmed in STRATEGY_REGISTRY"
    )
    invalid_strategies: list[str] = Field(
        default_factory=list, description="Strategies missing from STRATEGY_REGISTRY"
    )
    validated_features: list[str] = Field(
        default_factory=list, description="Features confirmed in FEATURE_TRANSFORMER_REGISTRY"
    )
    invalid_features: list[str] = Field(
        default_factory=list, description="Features missing from FEATURE_TRANSFORMER_REGISTRY"
    )
    proposal_is_valid: bool | None = Field(
        default=None, description="Validation status of proposed experiment if present"
    )
    proposal_errors: list[str] = Field(default_factory=list, description="Proposal errors if invalid")
    errors: list[str] = Field(default_factory=list, description="Fatal validation errors")
    warnings: list[str] = Field(default_factory=list, description="Non-fatal warnings")
    validated_at_utc: str = Field(description="ISO UTC timestamp of validation")

    @property
    def is_valid(self) -> bool:
        """Return True if overall validation status is strictly VALID."""
        return self.status == CitationValidationStatus.VALID


class CitationValidator:
    """100% deterministic, offline verification gate for ScientistLLMResponse objects."""

    def __init__(self, float_tolerance: float = 1e-5, strict_mode: bool = True) -> None:
        self.float_tolerance = float_tolerance
        self.strict_mode = strict_mode

    def validate(
        self, bundle: EvidenceBundle, response: ScientistLLMResponse
    ) -> CitationValidationResult:
        """Validate a ScientistLLMResponse against an authoritative EvidenceBundle.

        Args:
            bundle: Authoritative EvidenceBundle instance.
            response: Untrusted ScientistLLMResponse instance.

        Returns:
            CitationValidationResult: Immutable, machine-readable validation result.
        """
        timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

        errors: list[str] = []
        warnings: list[str] = []

        # 1. Response Status Gate
        if response.response_status not in (
            ScientistResponseStatus.VALID,
            ScientistResponseStatus.INSUFFICIENT_EVIDENCE,
        ):
            errors.append(
                f"LLM response status is '{response.response_status}', expected 'VALID' or 'INSUFFICIENT_EVIDENCE'."
            )
            return CitationValidationResult(
                status=CitationValidationStatus.INVALID,
                bundle_id=bundle.bundle_id,
                response_id=response.response_id,
                errors=errors,
                validated_at_utc=timestamp,
            )

        # 2. Bundle ID Verification
        if response.bundle_id != bundle.bundle_id:
            errors.append(
                f"Bundle ID mismatch: response references '{response.bundle_id}', but bundle is '{bundle.bundle_id}'."
            )

        # Build bundle lookup indexes
        bundle_citations = set(bundle.list_citations())
        exp_by_citation: dict[str, Any] = {
            e.citation_id: e for e in bundle.experiments
        }
        ctr_by_citation: dict[str, Any] = {
            c.citation_id: c for c in bundle.contradictions
        }

        # 3. Citation Existence Verification
        all_referenced_citations = response.list_all_citations()
        validated_cits: set[str] = set()
        invalid_cits: set[str] = set()

        for cid in all_referenced_citations:
            if cid in bundle_citations:
                validated_cits.add(cid)
            else:
                invalid_cits.add(cid)
                errors.append(f"Unknown citation ID '{cid}' not present in EvidenceBundle '{bundle.bundle_id}'.")

        # 4. Strategy & Feature Registry Validation
        validated_strats: list[str] = []
        invalid_strats: list[str] = []
        for s_name in response.referenced_strategies:
            if STRATEGY_REGISTRY.contains(s_name):
                validated_strats.append(s_name)
            else:
                invalid_strats.append(s_name)
                errors.append(f"Referenced strategy '{s_name}' is not registered in core STRATEGY_REGISTRY.")

        validated_feats: list[str] = []
        invalid_feats: list[str] = []
        for f_name in response.referenced_features:
            if FEATURE_TRANSFORMER_REGISTRY.contains(f_name):
                validated_feats.append(f_name)
            else:
                invalid_feats.append(f_name)
                errors.append(f"Referenced feature '{f_name}' is not registered in FEATURE_TRANSFORMER_REGISTRY.")

        # 5. Metric Claim Verification
        metric_details: list[MetricClaimValidationDetail] = []
        for mc in response.metric_claims:
            m_valid = True
            m_reason = "Metric value matches authoritative evidence"
            auth_val: float | None = None

            # Numeric Safety Check (NaN / Inf)
            if mc.claimed_value is not None and (
                math.isnan(mc.claimed_value) or math.isinf(mc.claimed_value)
            ):
                m_valid = False
                m_reason = f"Non-numeric or non-finite claimed value '{mc.claimed_value}'"
                errors.append(f"MetricClaim '{mc.metric_name}' contains non-finite float value.")

            elif not mc.citation_ids:
                m_valid = False
                m_reason = f"MetricClaim '{mc.metric_name}' has no citation IDs"
                errors.append(f"MetricClaim '{mc.metric_name}' lacks supporting citation IDs.")
            else:
                # Find matching experiment summary
                found_exp = False
                for cid in mc.citation_ids:
                    if cid in exp_by_citation:
                        exp = exp_by_citation[cid]
                        found_exp = True
                        if mc.metric_name in exp.metrics:
                            auth_val = exp.metrics[mc.metric_name]
                            break

                if not found_exp:
                    m_valid = False
                    m_reason = f"Citations {mc.citation_ids} do not resolve to an experiment summary in bundle"
                    errors.append(f"MetricClaim '{mc.metric_name}' citations do not resolve to experiment records.")
                elif auth_val is None and mc.claimed_value is not None:
                    # Authoritative is None (unavailable), but LLM claims a float value!
                    m_valid = False
                    m_reason = f"Authoritative metric '{mc.metric_name}' is None (unavailable), but claimed as {mc.claimed_value}"
                    errors.append(
                        f"MetricClaim '{mc.metric_name}' fabricated value {mc.claimed_value} for unavailable metric."
                    )
                elif auth_val is not None and mc.claimed_value is None:
                    m_valid = False
                    m_reason = f"Authoritative metric '{mc.metric_name}' is {auth_val}, but claimed as None"
                    errors.append(f"MetricClaim '{mc.metric_name}' claimed None for calculated metric {auth_val}.")
                elif auth_val is not None and mc.claimed_value is not None:
                    # Compare numeric values with tolerance
                    if not math.isclose(
                        auth_val,
                        mc.claimed_value,
                        rel_tol=self.float_tolerance,
                        abs_tol=self.float_tolerance,
                    ):
                        m_valid = False
                        m_reason = f"Value mismatch for '{mc.metric_name}': claimed {mc.claimed_value}, authoritative is {auth_val}"
                        errors.append(
                            f"MetricClaim '{mc.metric_name}' value mismatch: claimed {mc.claimed_value} vs authoritative {auth_val}."
                        )

            metric_details.append(
                MetricClaimValidationDetail(
                    metric_name=mc.metric_name,
                    claimed_value=mc.claimed_value,
                    authoritative_value=auth_val,
                    is_valid=m_valid,
                    citation_ids=list(mc.citation_ids),
                    reason=m_reason,
                )
            )

        # 6. Scientist Claim Verification
        claim_details: list[ClaimValidationDetail] = []
        for claim in response.claims:
            c_valid = True
            missing_cits: list[str] = []
            reason = "Claim citations verified in EvidenceBundle"
            verif_status: Literal["VERIFIED", "UNSUPPORTED", "UNVERIFIABLE", "CONTRADICTED"] = "VERIFIED"

            if not claim.citation_ids:
                c_valid = False
                verif_status = "UNSUPPORTED"
                reason = "Claim lacks explicit citation IDs"
                warnings.append(f"ScientistClaim '{claim.claim_id}' has no citation IDs.")
            else:
                for cid in claim.citation_ids:
                    if cid not in bundle_citations:
                        c_valid = False
                        missing_cits.append(cid)

                if missing_cits:
                    verif_status = "UNSUPPORTED"
                    reason = f"Claim references unknown citations: {missing_cits}"
                    errors.append(f"ScientistClaim '{claim.claim_id}' references unknown citations: {missing_cits}.")
                else:
                    # Check if claim citations include known contradiction records
                    if any(cid in ctr_by_citation for cid in claim.citation_ids):
                        verif_status = "CONTRADICTED"
                        reason = "Claim references known contradictory evidence record"
                    elif claim.claim_type in (
                        ClaimType.INTERPRETATION,
                        ClaimType.HYPOTHESIS,
                        ClaimType.RECOMMENDATION,
                    ):
                        verif_status = "UNVERIFIABLE"
                        reason = f"Citations verified; natural language {claim.claim_type} cannot be machine-proven"

            claim_details.append(
                ClaimValidationDetail(
                    claim_id=claim.claim_id,
                    statement=claim.statement,
                    claim_type=claim.claim_type,
                    is_valid=c_valid,
                    verification_status=verif_status,
                    citation_ids=list(claim.citation_ids),
                    missing_citation_ids=missing_cits,
                    reason=reason,
                )
            )

        # 7. Proposed Experiment Validation
        prop_valid: bool | None = None
        prop_errors: list[str] = []

        if response.proposed_experiment is not None:
            prop = response.proposed_experiment
            prop_valid = True

            if not STRATEGY_REGISTRY.contains(prop.target_strategy):
                prop_valid = False
                err_msg = f"Proposed experiment strategy '{prop.target_strategy}' is not registered."
                prop_errors.append(err_msg)
                errors.append(err_msg)

            for feat in prop.target_features:
                if not FEATURE_TRANSFORMER_REGISTRY.contains(feat):
                    prop_valid = False
                    err_msg = f"Proposed experiment feature '{feat}' is not registered."
                    prop_errors.append(err_msg)
                    errors.append(err_msg)

            for cid in prop.citation_ids:
                if cid not in bundle_citations:
                    prop_valid = False
                    err_msg = f"Proposed experiment references unknown citation '{cid}'."
                    prop_errors.append(err_msg)
                    errors.append(err_msg)

        # 8. Contradiction Integrity Check
        if bundle.contradictions and not response.contradicting_citation_ids:
            warnings.append(
                "EvidenceBundle contains contradiction records, but response provided zero contradicting_citation_ids."
            )

        # 9. Determine Final Validation Status
        status = CitationValidationStatus.VALID
        if errors:
            status = CitationValidationStatus.INVALID
        elif warnings and not self.strict_mode:
            status = CitationValidationStatus.PARTIAL

        return CitationValidationResult(
            status=status,
            bundle_id=bundle.bundle_id,
            response_id=response.response_id,
            validated_citation_ids=sorted(validated_cits),
            invalid_citation_ids=sorted(invalid_cits),
            claim_details=claim_details,
            metric_claim_details=metric_details,
            validated_strategies=validated_strats,
            invalid_strategies=invalid_strats,
            validated_features=validated_feats,
            invalid_features=invalid_feats,
            proposal_is_valid=prop_valid,
            proposal_errors=prop_errors,
            errors=errors,
            warnings=warnings,
            validated_at_utc=timestamp,
        )
