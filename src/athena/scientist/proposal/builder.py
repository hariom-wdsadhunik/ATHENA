"""Scientist Proposal Builder for ATHENA v3 (ENG-25 / Task 21.7.1).

Converts a validated ScientistLLMResponse and its grounded EvidenceBundle into
a strongly typed ValidatedResearchProposal object for human approval workflows.
"""

import hashlib
from typing import Any

from athena.datasets.service import DatasetService
from athena.features import FEATURE_TRANSFORMER_REGISTRY
from athena.scientist.citation.validator import (
    CitationValidationResult,
    CitationValidationStatus,
    CitationValidator,
)
from athena.scientist.evidence.bundle import EvidenceBundle
from athena.scientist.llm.response import (
    ScientistLLMResponse,
    ScientistResponseStatus,
)
from athena.scientist.models import ExperimentProposal
from athena.scientist.proposal.models import (
    ProposalBuildResult,
    ProposalBuildStatus,
    ValidatedResearchProposal,
)
from athena.strategy import STRATEGY_REGISTRY


class ScientistProposalBuilder:
    """Deterministic, fail-closed proposal builder bridging Scientist reasoning to human approval."""

    def __init__(
        self,
        dataset_service: DatasetService | None = None,
        validator: CitationValidator | None = None,
    ) -> None:
        self.dataset_service = dataset_service or DatasetService()
        self.validator = validator or CitationValidator()

    def build_proposal(
        self,
        response: ScientistLLMResponse,
        bundle: EvidenceBundle,
        validation_result: CitationValidationResult | None = None,
    ) -> ProposalBuildResult:
        """Convert a validated ScientistLLMResponse into a ValidatedResearchProposal.

        Args:
            response: Structured LLM reasoning response.
            bundle: Authoritative EvidenceBundle grounding the response.
            validation_result: Optional pre-computed CitationValidationResult.

        Returns:
            ProposalBuildResult containing status, success flag, errors, and proposal object.
        """
        # 1. Check Response Status Gate
        if response.response_status != ScientistResponseStatus.VALID:
            return ProposalBuildResult(
                status=ProposalBuildStatus.REJECTED_INVALID_RESPONSE,
                is_success=False,
                proposal=None,
                errors=[f"Response status '{response.response_status.value}' is not VALID."],
            )

        # 2. Check Bundle Identity Alignment
        if response.bundle_id != bundle.bundle_id:
            return ProposalBuildResult(
                status=ProposalBuildStatus.REJECTED_CITATION_VALIDATION_FAILED,
                is_success=False,
                proposal=None,
                errors=[
                    f"Response bundle_id '{response.bundle_id}' does not match EvidenceBundle bundle_id '{bundle.bundle_id}'."
                ],
            )

        # 3. Check Proposed Experiment Presence
        proposed = response.proposed_experiment
        if proposed is None:
            return ProposalBuildResult(
                status=ProposalBuildStatus.REJECTED_NO_PROPOSED_EXPERIMENT,
                is_success=False,
                proposal=None,
                errors=["ScientistLLMResponse does not contain a proposed_experiment."],
            )

        # 4. Check Strategy Registry Membership
        if not STRATEGY_REGISTRY.contains(proposed.target_strategy):
            return ProposalBuildResult(
                status=ProposalBuildStatus.REJECTED_INVALID_STRATEGY,
                is_success=False,
                proposal=None,
                errors=[f"Target strategy '{proposed.target_strategy}' is not registered in STRATEGY_REGISTRY."],
            )

        # 5. Check Feature Registry Membership
        for feat in proposed.target_features:
            if not FEATURE_TRANSFORMER_REGISTRY.contains(feat):
                return ProposalBuildResult(
                    status=ProposalBuildStatus.REJECTED_INVALID_FEATURE,
                    is_success=False,
                    proposal=None,
                    errors=[f"Target feature '{feat}' is not registered in FEATURE_TRANSFORMER_REGISTRY."],
                )

        # 6. Validate Suggested Parameters Type
        raw_params: object = proposed.suggested_parameters
        if not isinstance(raw_params, dict):
            return ProposalBuildResult(
                status=ProposalBuildStatus.REJECTED_MALFORMED_PARAMETERS,
                is_success=False,
                proposal=None,
                errors=["Suggested parameters must be a valid dictionary."],
            )

        # 7. Citation Validator Gate
        val_res = validation_result or self.validator.validate(bundle=bundle, response=response)
        if val_res.status == CitationValidationStatus.INVALID or val_res.proposal_is_valid is False or len(val_res.errors) > 0:
            err_msg = val_res.proposal_errors or val_res.errors or ["Citation validation gate failed for response."]
            return ProposalBuildResult(
                status=ProposalBuildStatus.REJECTED_CITATION_VALIDATION_FAILED,
                is_success=False,
                proposal=None,
                errors=list(err_msg),
            )

        if val_res.bundle_id != bundle.bundle_id:
            return ProposalBuildResult(
                status=ProposalBuildStatus.REJECTED_CITATION_VALIDATION_FAILED,
                is_success=False,
                proposal=None,
                errors=[
                    f"Validation result bundle_id '{val_res.bundle_id}' does not match EvidenceBundle bundle_id '{bundle.bundle_id}'."
                ],
            )

        # 8. Dataset Resolution via DatasetService (Strict: No DS_000001 fallback, No guessing)
        sym_clean = proposed.target_symbol.strip().upper()
        tf_clean = proposed.target_timeframe.strip().lower()

        matched_datasets = [
            ds
            for ds in self.dataset_service.list_datasets(symbol=sym_clean)
            if ds.symbol.upper() == sym_clean and ds.timeframe.lower() == tf_clean
        ]

        if len(matched_datasets) == 0:
            return ProposalBuildResult(
                status=ProposalBuildStatus.REJECTED_DATASET_UNRESOLVED,
                is_success=False,
                proposal=None,
                errors=[f"No registered dataset found for symbol '{sym_clean}' and timeframe '{tf_clean}'."],
            )

        if len(matched_datasets) > 1:
            return ProposalBuildResult(
                status=ProposalBuildStatus.REJECTED_DATASET_UNRESOLVED,
                is_success=False,
                proposal=None,
                errors=[
                    f"Ambiguous dataset resolution: {len(matched_datasets)} registered datasets match symbol '{sym_clean}' and timeframe '{tf_clean}'."
                ],
            )

        target_dataset_metadata = matched_datasets[0]
        dataset_id = target_dataset_metadata.dataset_id

        # 9. Deterministic Proposal ID & Payload Construction
        token_src = f"{response.response_id}:{bundle.bundle_id}:{proposed.proposal_title}:{sym_clean}:{tf_clean}"
        proposal_id = f"PROP_{hashlib.sha256(token_src.encode('utf-8')).hexdigest()[:12]}"

        total_experiments_val = proposed.suggested_parameters.get("total_experiments")
        total_experiments = int(total_experiments_val) if isinstance(total_experiments_val, (int, float)) and total_experiments_val > 0 else 10

        suggested_config: dict[str, Any] = {
            "strategy_name": proposed.target_strategy,
            "feature_transformers": list(proposed.target_features),
            "symbol": sym_clean,
            "timeframe": tf_clean,
            "dataset_id": dataset_id,
            "parameter_options": proposed.suggested_parameters,
            "total_experiments": total_experiments,
        }

        canonical_exp_proposal = ExperimentProposal(
            proposal_id=proposal_id,
            title=proposed.proposal_title,
            rationale=proposed.rationale,
            suggested_config=suggested_config,
            expected_information_gain=0.5,
            composite_utility_score=0.8,
            citations=[],
        )

        validated_proposal = ValidatedResearchProposal(
            proposal_id=proposal_id,
            source_response_id=response.response_id,
            source_bundle_id=bundle.bundle_id,
            question=response.question,
            title=proposed.proposal_title,
            rationale=proposed.rationale,
            target_strategy=proposed.target_strategy,
            target_features=list(proposed.target_features),
            suggested_parameters=dict(proposed.suggested_parameters),
            target_symbol=sym_clean,
            target_timeframe=tf_clean,
            target_dataset_id=dataset_id,
            supporting_citation_ids=list(response.supporting_citation_ids),
            contradicting_citation_ids=list(response.contradicting_citation_ids),
            overall_uncertainty=response.overall_uncertainty,
            citation_validation_status=val_res.status,
            experiment_proposal=canonical_exp_proposal,
        )

        return ProposalBuildResult(
            status=ProposalBuildStatus.SUCCESS,
            is_success=True,
            proposal=validated_proposal,
            errors=[],
            warnings=[],
        )
