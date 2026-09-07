"""Application service layer orchestrating Scientist Workspace operations (ENG-29 / Task 21.8).

Binds evidence retrieval, provider selection, LLM reasoning, citation validation,
proposal building, and human approval queue management for Workspace clients.
"""

import os
from typing import Any

from athena.catalog.catalog import ExperimentCatalog
from athena.datasets.service import DatasetService
from athena.director.approval.human_gate import HumanApprovalGate
from athena.director.approval.models import ProposalApprovalRequest
from athena.scientist.citation.validator import CitationValidationResult, CitationValidator
from athena.scientist.evidence.builder import EvidenceBundleBuilder
from athena.scientist.evidence.bundle import EvidenceBundle
from athena.scientist.evidence.retriever import EvidenceRetriever
from athena.scientist.fallback.engine import DeterministicScientist
from athena.scientist.llm.models import LLMProviderRequest, LLMProviderResponse
from athena.scientist.llm.nvidia import NVIDIAProvider
from athena.scientist.llm.provider import AbstractLLMProvider
from athena.scientist.llm.response import ProposedLLMExperiment, ScientistLLMResponse
from athena.scientist.proposal.builder import ScientistProposalBuilder
from athena.scientist.proposal.models import ProposalBuildResult, ValidatedResearchProposal


class ScientistWorkspaceService:
    """Orchestrator for AI Research Scientist capabilities in ATHENA Workspace."""

    def __init__(
        self,
        catalog: ExperimentCatalog,
        dataset_service: DatasetService | None = None,
        approval_gate: HumanApprovalGate | None = None,
        provider: AbstractLLMProvider | None = None,
    ) -> None:
        self.catalog = catalog
        self.dataset_service = dataset_service or DatasetService()
        self.approval_gate = approval_gate or HumanApprovalGate()
        self.provider = provider or NVIDIAProvider()
        self.fallback = DeterministicScientist()
        self.retriever = EvidenceRetriever(catalog=catalog)
        self.evidence_builder = EvidenceBundleBuilder(catalog=self.catalog, retriever=self.retriever)
        self.citation_validator = CitationValidator()
        self.proposal_builder = ScientistProposalBuilder(dataset_service=self.dataset_service)

    def get_settings(self) -> dict[str, Any]:
        """Fetch safe provider and operational settings metadata.

        SECURITY GUARANTEE:
        API keys (e.g. NVIDIA_API_KEY) are NEVER returned or exposed.
        """
        api_key = os.getenv("NVIDIA_API_KEY") or getattr(self.provider, "_api_key", None)
        api_key_configured = bool(api_key and str(api_key).strip())

        return {
            "provider_name": self.provider.provider_name,
            "default_model": self.provider.default_model_name,
            "timeout_seconds": getattr(self.provider, "timeout_seconds", 30.0),
            "fallback_enabled": True,
            "api_key_configured": api_key_configured,
        }

    def build_evidence(
        self,
        question: str,
        strategy_names: list[str] | None = None,
        feature_names: list[str] | None = None,
        symbol: str | None = None,
        timeframe: str | None = None,
    ) -> EvidenceBundle:
        """Build bounded evidence grounding bundle for a research query."""
        strategy_name = strategy_names[0] if strategy_names else None
        return self.evidence_builder.build_bundle(
            question=question,
            strategy_name=strategy_name,
            strategy_names=strategy_names,
            feature_names=feature_names,
            symbol=symbol,
            timeframe=timeframe,
        )

    def execute_reasoning(
        self,
        bundle: EvidenceBundle,
        question_override: str | None = None,
    ) -> tuple[ScientistLLMResponse, str]:
        """Execute reasoning over an EvidenceBundle using Provider or Deterministic Fallback.

        Returns:
            tuple[ScientistLLMResponse, str]: (ScientistLLMResponse, reasoning_source)
                reasoning_source is 'nvidia' (or provider_name) or 'deterministic_fallback'.
        """
        settings = self.get_settings()
        if settings["api_key_configured"]:
            req = LLMProviderRequest(
                prompt=f"Research question: {question_override or bundle.question}\nEvidence Bundle ID: {bundle.bundle_id}",
                system_instruction="You are ATHENA's AI Research Scientist. Analyze empirical evidence and provide grounded quantitative reasoning.",
                context_data=bundle.model_dump(),
                model_name=self.provider.default_model_name,
            )
            provider_resp: LLMProviderResponse = self.provider.generate(req)
            if provider_resp.is_success and provider_resp.structured_payload:
                try:
                    response = ScientistLLMResponse.model_validate(provider_resp.structured_payload)
                    return response, self.provider.provider_name
                except Exception:
                    pass  # Fall through to deterministic fallback if parsing fails

        # Fallback to deterministic scientist
        fallback_resp = self.fallback.generate_response(bundle, question_override=question_override)
        return fallback_resp, "deterministic_fallback"

    def validate_citations(
        self,
        response: ScientistLLMResponse,
        bundle: EvidenceBundle,
    ) -> CitationValidationResult:
        """Validate response claims against EvidenceBundle using deterministic CitationValidator."""
        return self.citation_validator.validate(bundle=bundle, response=response)

    def build_proposal(
        self,
        response: ScientistLLMResponse,
        bundle: EvidenceBundle,
    ) -> ProposalBuildResult:
        """Build structured ValidatedResearchProposal from validated response and evidence bundle."""
        target_resp = response
        if target_resp.proposed_experiment is None:
            # Construct a grounded proposed experiment if LLM/fallback did not populate it
            strat_name = bundle.strategies[0].strategy_name if bundle.strategies else "MeanReversionStrategy"
            feat_names = [f.feature_name for f in bundle.features] if bundle.features else ["RollingZScoreTransformer"]
            proposed = ProposedLLMExperiment(
                proposal_title=f"Experiment Proposal: {bundle.question}",
                rationale=f"Grounded research proposal for {strat_name}",
                target_strategy=strat_name,
                target_features=feat_names,
                suggested_parameters={"total_experiments": 5},
                target_symbol="EURUSD",
                target_timeframe="m15",
                citation_ids=[s.citation_id for s in bundle.strategies if s.citation_id],
            )
            target_resp = target_resp.model_copy(update={"proposed_experiment": proposed})

        return self.proposal_builder.build_proposal(response=target_resp, bundle=bundle)

    def submit_proposal_for_approval(
        self,
        proposal: ValidatedResearchProposal,
        submitter_id: str | None = None,
    ) -> ProposalApprovalRequest:
        """Submit a ValidatedResearchProposal to HumanApprovalGate."""
        return self.approval_gate.submit_proposal_for_approval(proposal=proposal)

    def execute_full_pipeline(
        self,
        question: str,
        strategy_names: list[str] | None = None,
        feature_names: list[str] | None = None,
        symbol: str | None = None,
        timeframe: str | None = None,
        submit_for_approval: bool = True,
        submitter_id: str | None = None,
    ) -> dict[str, Any]:
        """Execute end-to-end Scientist pipeline for Workspace clients."""
        bundle = self.build_evidence(
            question=question,
            strategy_names=strategy_names,
            feature_names=feature_names,
            symbol=symbol,
            timeframe=timeframe,
        )
        response, reasoning_source = self.execute_reasoning(bundle=bundle, question_override=question)
        validation_res = self.validate_citations(response=response, bundle=bundle)

        proposal_res = self.build_proposal(response=response, bundle=bundle)
        approval_req: ProposalApprovalRequest | None = None

        if proposal_res.is_success and proposal_res.proposal is not None and submit_for_approval:
            approval_req = self.submit_proposal_for_approval(
                proposal=proposal_res.proposal,
                submitter_id=submitter_id,
            )

        return {
            "evidence_bundle": bundle.model_dump(),
            "scientist_response": response.model_dump(),
            "reasoning_source": reasoning_source,
            "citation_validation": validation_res.model_dump(),
            "proposal_build": proposal_res.model_dump(),
            "approval_request": approval_req.model_dump() if approval_req else None,
        }
