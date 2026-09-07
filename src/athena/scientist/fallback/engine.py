"""Deterministic AI Research Scientist Fallback Engine (ENG-23 / Task 21.5).

Provides a zero-LLM, 100% offline, evidence-grounded research reasoning engine
that analyzes bounded EvidenceBundle context to answer quantitative research queries.
All output responses pass strictly through CitationValidator for scientific-integrity validation.
"""

import hashlib

from athena.scientist.citation.validator import (
    CitationValidationResult,
    CitationValidationStatus,
    CitationValidator,
)
from athena.scientist.evidence.bundle import (
    EvidenceBundle,
    ExperimentEvidenceSummary,
)
from athena.scientist.llm.response import (
    ClaimType,
    MetricClaim,
    ModelUncertainty,
    ScientistClaim,
    ScientistLLMResponse,
    ScientistResponseStatus,
    UncertaintyLevel,
)


def _metric_score(e: ExperimentEvidenceSummary) -> float:
    """Helper to extract primary ranking metric (Sharpe ratio) safely."""
    val = e.metrics.get("sharpe_ratio")
    return float("-inf") if val is None else float(val)


class DeterministicScientist:
    """Deterministic, zero-LLM AI Research Scientist engine.

    Operates entirely on bounded EvidenceBundle inputs to answer quantitative research questions
    without third-party SDKs, network requests, or AI model hallucinated claims.
    All outputs pass through CitationValidator for scientific-integrity validation.
    """

    def __init__(self, validator: CitationValidator | None = None) -> None:
        self.validator = validator or CitationValidator()

    def generate_response(
        self,
        bundle: EvidenceBundle,
        question_override: str | None = None,
    ) -> ScientistLLMResponse:
        """Generate a deterministic, grounded ScientistLLMResponse from an EvidenceBundle.

        Args:
            bundle: Bounded EvidenceBundle containing authoritative empirical data.
            question_override: Optional query string overriding bundle.question.

        Returns:
            ScientistLLMResponse: Structured response validated by CitationValidator.
        """
        question = (question_override or bundle.question).strip()

        # Check for empty bundle
        if (
            not bundle.experiments
            and not bundle.findings
            and not bundle.contradictions
            and not bundle.strategies
            and not bundle.features
        ):
            resp = self._build_insufficient_evidence_response(
                bundle=bundle,
                question=question,
                reason="The supplied EvidenceBundle contains no research findings, experiments, contradictions, or registered component records.",
            )
            self._verify_or_raise(bundle, resp)
            return resp

        # Intent classification & response construction
        q_lower = question.lower()

        if self._is_question_out_of_scope(bundle, q_lower):
            resp = self._build_insufficient_evidence_response(
                bundle=bundle,
                question=question,
                reason="The requested query is outside the scope of historical empirical evidence provided in the EvidenceBundle.",
            )
        elif self._is_highest_sharpe_strategy_query(q_lower):
            resp = self._handle_highest_sharpe_strategy(bundle, question)
        elif self._is_highest_sharpe_experiment_query(q_lower):
            resp = self._handle_highest_sharpe_experiment(bundle, question)
        elif self._is_lowest_drawdown_query(q_lower):
            resp = self._handle_lowest_drawdown(bundle, question)
        elif self._is_contradiction_query(q_lower):
            resp = self._handle_contradictions(bundle, question)
        elif self._is_unavailable_metrics_query(q_lower):
            resp = self._handle_unavailable_metrics(bundle, question)
        elif self._is_general_findings_overview_query(q_lower):
            resp = self._handle_findings_overview(bundle, question)
        else:
            # Question is outside known/answerable historical scope
            resp = self._build_insufficient_evidence_response(
                bundle=bundle,
                question=question,
                reason="The requested query is outside the scope of historical empirical evidence provided in the EvidenceBundle.",
            )

        self._verify_or_raise(bundle, resp)
        return resp

    def analyze_and_validate(
        self,
        bundle: EvidenceBundle,
        question_override: str | None = None,
    ) -> tuple[ScientistLLMResponse, CitationValidationResult]:
        """Generate response and return both response and CitationValidationResult."""
        resp = self.generate_response(bundle, question_override=question_override)
        val_result = self.validator.validate(bundle, resp)
        return resp, val_result

    # ── Internal Intent Classifiers ───────────────────────────────────────────

    def _is_question_out_of_scope(self, bundle: EvidenceBundle, q: str) -> bool:
        future_keywords = ["tomorrow", "future", "predict", "next week", "forecast"]
        return any(kw in q for kw in future_keywords)

    def _is_highest_sharpe_strategy_query(self, q: str) -> bool:
        return "strategy" in q and (
            "sharpe" in q or "best" in q or "top" in q or "highest" in q or "performed" in q
        )

    def _is_highest_sharpe_experiment_query(self, q: str) -> bool:
        return "experiment" in q and (
            "sharpe" in q or "best" in q or "top" in q or "highest" in q
        )

    def _is_lowest_drawdown_query(self, q: str) -> bool:
        return "drawdown" in q and ("lowest" in q or "min" in q or "best" in q)

    def _is_contradiction_query(self, q: str) -> bool:
        return "contradict" in q or "divergen" in q or "conflict" in q or "disagree" in q

    def _is_unavailable_metrics_query(self, q: str) -> bool:
        return "unavailable" in q or "missing metric" in q or "uncalculated" in q

    def _is_general_findings_overview_query(self, q: str) -> bool:
        return (
            "finding" in q
            or "overview" in q
            or "summariz" in q
            or "what did" in q
            or "what are" in q
            or "evidence" in q
        )

    # ── Intent Handling Methods ──────────────────────────────────────────────

    def _handle_highest_sharpe_strategy(
        self, bundle: EvidenceBundle, question: str
    ) -> ScientistLLMResponse:
        valid_exps = [e for e in bundle.experiments if e.metrics.get("sharpe_ratio") is not None]
        if not valid_exps:
            return self._build_insufficient_evidence_response(
                bundle=bundle,
                question=question,
                reason="No experiments in the EvidenceBundle contain a valid calculated Sharpe ratio metric.",
            )

        strat_max_sharpe: dict[str, float] = {}
        strat_exps: dict[str, list[ExperimentEvidenceSummary]] = {}

        for e in valid_exps:
            val = float(e.metrics["sharpe_ratio"])  # type: ignore[arg-type]
            s = e.strategy_name
            if s not in strat_max_sharpe or val > strat_max_sharpe[s]:
                strat_max_sharpe[s] = val
            strat_exps.setdefault(s, []).append(e)

        max_sharpe = max(strat_max_sharpe.values())
        top_strats = sorted(
            [s for s, val in strat_max_sharpe.items() if abs(val - max_sharpe) < 1e-6]
        )

        all_top_exps: list[ExperimentEvidenceSummary] = []
        for s in top_strats:
            for e in strat_exps[s]:
                val = float(e.metrics["sharpe_ratio"])  # type: ignore[arg-type]
                if abs(val - max_sharpe) < 1e-6:
                    all_top_exps.append(e)

        all_top_exps.sort(key=lambda x: (-_metric_score(x), x.experiment_id))
        top_cits = sorted({e.citation_id for e in all_top_exps})

        if len(top_strats) == 1:
            best_strat = top_strats[0]
            summary = f"Strategy '{best_strat}' achieved the highest Sharpe ratio of {max_sharpe:.4f} across grounded experiments."
            claim_stmt = f"Strategy '{best_strat}' demonstrated top Sharpe ratio performance of {max_sharpe:.4f}."
        else:
            strat_str = ", ".join(f"'{s}'" for s in top_strats)
            summary = f"Strategies {strat_str} tied for the highest Sharpe ratio of {max_sharpe:.4f} across grounded experiments."
            claim_stmt = f"Strategies {strat_str} tied for maximum Sharpe ratio of {max_sharpe:.4f}."

        claims = [
            ScientistClaim(
                claim_id="CLM-FALLBACK-001",
                statement=claim_stmt,
                claim_type=ClaimType.OBSERVATION,
                citation_ids=top_cits,
                model_uncertainty=ModelUncertainty(
                    uncertainty_level=UncertaintyLevel.LOW,
                    qualitative_rationale="Deterministic strategy metric aggregation.",
                ),
            )
        ]

        metric_claims = [
            MetricClaim(
                metric_name="sharpe_ratio",
                claimed_value=e.metrics["sharpe_ratio"],
                citation_ids=[e.citation_id],
            )
            for e in all_top_exps
        ]

        contradicting_cits = sorted(
            {
                c.citation_id
                for c in bundle.contradictions
                if c.strategy_name in top_strats
            }
        )

        referenced_feats = sorted(
            {f.feature_name for f in bundle.features if f.is_registered}
        )

        return self._build_valid_response(
            bundle=bundle,
            question=question,
            summary_conclusion=summary,
            claims=claims,
            metric_claims=metric_claims,
            supporting_citation_ids=top_cits,
            contradicting_citation_ids=contradicting_cits,
            referenced_strategies=top_strats,
            referenced_features=referenced_feats,
        )

    def _handle_highest_sharpe_experiment(
        self, bundle: EvidenceBundle, question: str
    ) -> ScientistLLMResponse:
        valid_exps = [e for e in bundle.experiments if e.metrics.get("sharpe_ratio") is not None]
        if not valid_exps:
            return self._build_insufficient_evidence_response(
                bundle=bundle,
                question=question,
                reason="No experiments in the EvidenceBundle contain a valid calculated Sharpe ratio metric.",
            )

        max_sharpe = max(float(e.metrics["sharpe_ratio"]) for e in valid_exps)  # type: ignore[arg-type]
        top_exps = sorted(
            [
                e
                for e in valid_exps
                if abs(float(e.metrics["sharpe_ratio"]) - max_sharpe) < 1e-6  # type: ignore[arg-type]
            ],
            key=lambda x: x.experiment_id,
        )

        top_cits = sorted([e.citation_id for e in top_exps])

        if len(top_exps) == 1:
            e = top_exps[0]
            summary = f"Experiment {e.experiment_id} for strategy '{e.strategy_name}' achieved the highest Sharpe ratio of {max_sharpe:.4f}."
            claim_stmt = f"Experiment {e.experiment_id} achieved maximum Sharpe ratio of {max_sharpe:.4f}."
        else:
            exp_ids = ", ".join(e.experiment_id for e in top_exps)
            summary = f"Experiments {exp_ids} tied for the highest Sharpe ratio of {max_sharpe:.4f}."
            claim_stmt = f"Experiments {exp_ids} tied for maximum Sharpe ratio of {max_sharpe:.4f}."

        claims = [
            ScientistClaim(
                claim_id="CLM-FALLBACK-001",
                statement=claim_stmt,
                claim_type=ClaimType.OBSERVATION,
                citation_ids=top_cits,
                model_uncertainty=ModelUncertainty(
                    uncertainty_level=UncertaintyLevel.LOW,
                    qualitative_rationale="Deterministic experiment metric comparison.",
                ),
            )
        ]

        metric_claims = [
            MetricClaim(
                metric_name="sharpe_ratio",
                claimed_value=e.metrics["sharpe_ratio"],
                citation_ids=[e.citation_id],
            )
            for e in top_exps
        ]

        ref_strats = sorted({e.strategy_name for e in top_exps})

        return self._build_valid_response(
            bundle=bundle,
            question=question,
            summary_conclusion=summary,
            claims=claims,
            metric_claims=metric_claims,
            supporting_citation_ids=top_cits,
            referenced_strategies=ref_strats,
        )

    def _handle_lowest_drawdown(
        self, bundle: EvidenceBundle, question: str
    ) -> ScientistLLMResponse:
        valid_exps = [e for e in bundle.experiments if e.metrics.get("max_drawdown") is not None]
        if not valid_exps:
            return self._build_insufficient_evidence_response(
                bundle=bundle,
                question=question,
                reason="No experiments in the EvidenceBundle contain a valid calculated max_drawdown metric.",
            )

        best_dd = max(float(e.metrics["max_drawdown"]) for e in valid_exps)  # type: ignore[arg-type]
        top_exps = sorted(
            [
                e
                for e in valid_exps
                if abs(float(e.metrics["max_drawdown"]) - best_dd) < 1e-6  # type: ignore[arg-type]
            ],
            key=lambda x: x.experiment_id,
        )

        top_cits = sorted([e.citation_id for e in top_exps])

        if len(top_exps) == 1:
            e = top_exps[0]
            summary = f"Experiment {e.experiment_id} for strategy '{e.strategy_name}' achieved the lowest max drawdown of {best_dd:.4f}."
            claim_stmt = f"Experiment {e.experiment_id} achieved lowest max drawdown of {best_dd:.4f}."
        else:
            exp_ids = ", ".join(e.experiment_id for e in top_exps)
            summary = f"Experiments {exp_ids} tied for the lowest max drawdown of {best_dd:.4f}."
            claim_stmt = f"Experiments {exp_ids} tied for lowest max drawdown of {best_dd:.4f}."

        claims = [
            ScientistClaim(
                claim_id="CLM-FALLBACK-001",
                statement=claim_stmt,
                claim_type=ClaimType.OBSERVATION,
                citation_ids=top_cits,
                model_uncertainty=ModelUncertainty(
                    uncertainty_level=UncertaintyLevel.LOW,
                    qualitative_rationale="Deterministic drawdown metric comparison.",
                ),
            )
        ]

        metric_claims = [
            MetricClaim(
                metric_name="max_drawdown",
                claimed_value=e.metrics["max_drawdown"],
                citation_ids=[e.citation_id],
            )
            for e in top_exps
        ]

        ref_strats = sorted({e.strategy_name for e in top_exps})

        return self._build_valid_response(
            bundle=bundle,
            question=question,
            summary_conclusion=summary,
            claims=claims,
            metric_claims=metric_claims,
            supporting_citation_ids=top_cits,
            referenced_strategies=ref_strats,
        )

    def _handle_contradictions(
        self, bundle: EvidenceBundle, question: str
    ) -> ScientistLLMResponse:
        if not bundle.contradictions:
            summary = "Zero contradictory evidence records were detected in the supplied EvidenceBundle."
            claims = [
                ScientistClaim(
                    claim_id="CLM-FALLBACK-001",
                    statement="No contradictory evidence records exist in the EvidenceBundle.",
                    claim_type=ClaimType.OBSERVATION,
                    citation_ids=[],
                    model_uncertainty=ModelUncertainty(
                        uncertainty_level=UncertaintyLevel.LOW,
                        qualitative_rationale="Deterministic verification of contradiction records.",
                    ),
                )
            ]
            return self._build_valid_response(
                bundle=bundle,
                question=question,
                summary_conclusion=summary,
                claims=claims,
            )

        ctrs = sorted(bundle.contradictions, key=lambda c: c.contradiction_id)
        ctr_cits = sorted([c.citation_id for c in ctrs])

        ctr_claims: list[ScientistClaim] = []
        for idx, c in enumerate(ctrs, 1):
            claim_id = f"CLM-FALLBACK-CTR-{idx:03d}"
            sharpe_a_str = f"{c.sharpe_a:.2f}" if c.sharpe_a is not None else "UNAVAILABLE"
            sharpe_b_str = f"{c.sharpe_b:.2f}" if c.sharpe_b is not None else "UNAVAILABLE"
            stmt = (
                f"Contradiction {c.contradiction_id}: Strategy '{c.strategy_name}' exhibits Sharpe divergence "
                f"between {c.experiment_id_a} ({sharpe_a_str}) and {c.experiment_id_b} ({sharpe_b_str}). "
                f"Divergence cause: {c.divergence_cause}."
            )
            ctr_claims.append(
                ScientistClaim(
                    claim_id=claim_id,
                    statement=stmt,
                    claim_type=ClaimType.OBSERVATION,
                    citation_ids=[c.citation_id],
                    model_uncertainty=ModelUncertainty(
                        uncertainty_level=UncertaintyLevel.LOW,
                        qualitative_rationale="Deterministic contradiction extraction.",
                    ),
                )
            )

        summary = f"EvidenceBundle contains {len(ctrs)} contradiction record(s) demonstrating research divergence."
        ref_strats = sorted({c.strategy_name for c in ctrs})

        return self._build_valid_response(
            bundle=bundle,
            question=question,
            summary_conclusion=summary,
            claims=ctr_claims,
            contradicting_citation_ids=ctr_cits,
            referenced_strategies=ref_strats,
        )

    def _handle_unavailable_metrics(
        self, bundle: EvidenceBundle, question: str
    ) -> ScientistLLMResponse:
        unavail_exps: list[tuple[ExperimentEvidenceSummary, list[str]]] = []

        for e in sorted(bundle.experiments, key=lambda x: x.experiment_id):
            unavail_keys = sorted([k for k, v in e.metrics.items() if v is None])
            if unavail_keys:
                unavail_exps.append((e, unavail_keys))

        if not unavail_exps:
            summary = "All metrics across all experiments in the EvidenceBundle are calculated and available."
            claims = [
                ScientistClaim(
                    claim_id="CLM-FALLBACK-001",
                    statement="No metrics are set to None or unavailable in the EvidenceBundle.",
                    claim_type=ClaimType.OBSERVATION,
                    citation_ids=[],
                )
            ]
            return self._build_valid_response(
                bundle=bundle,
                question=question,
                summary_conclusion=summary,
                claims=claims,
            )

        claims = []
        metric_claims = []
        supporting_cits = []

        for idx, (e, keys) in enumerate(unavail_exps, 1):
            claim_id = f"CLM-FALLBACK-UNAVAIL-{idx:03d}"
            keys_str = ", ".join(keys)
            stmt = f"Experiment {e.experiment_id} for strategy '{e.strategy_name}' has unavailable (None) metrics: {keys_str}."
            claims.append(
                ScientistClaim(
                    claim_id=claim_id,
                    statement=stmt,
                    claim_type=ClaimType.OBSERVATION,
                    citation_ids=[e.citation_id],
                )
            )
            supporting_cits.append(e.citation_id)
            for k in keys:
                metric_claims.append(
                    MetricClaim(
                        metric_name=k,
                        claimed_value=None,
                        citation_ids=[e.citation_id],
                    )
                )

        summary = f"Identified {len(unavail_exps)} experiment(s) with unavailable (None) metric values in EvidenceBundle."
        ref_strats = sorted({e.strategy_name for e, _ in unavail_exps})

        return self._build_valid_response(
            bundle=bundle,
            question=question,
            summary_conclusion=summary,
            claims=claims,
            metric_claims=metric_claims,
            supporting_citation_ids=sorted(set(supporting_cits)),
            referenced_strategies=ref_strats,
        )

    def _handle_findings_overview(
        self, bundle: EvidenceBundle, question: str
    ) -> ScientistLLMResponse:
        sorted_fnds = sorted(bundle.findings, key=lambda f: (-f.confidence_score, f.finding_id))
        sorted_exps = sorted(bundle.experiments, key=lambda e: (-_metric_score(e), e.experiment_id))

        claims: list[ScientistClaim] = []
        supporting_cits: set[str] = set()
        metric_claims: list[MetricClaim] = []

        # Map findings to claims
        for idx, fnd in enumerate(sorted_fnds, 1):
            claim_id = f"CLM-FALLBACK-FND-{idx:03d}"
            stmt = f"Finding {fnd.finding_id} ({fnd.finding_type}): {fnd.claim} (confidence={fnd.confidence_score:.2f})."
            claims.append(
                ScientistClaim(
                    claim_id=claim_id,
                    statement=stmt,
                    claim_type=ClaimType.OBSERVATION,
                    citation_ids=[fnd.citation_id],
                )
            )
            supporting_cits.add(fnd.citation_id)

        # Map experiments to claims
        for idx, exp in enumerate(sorted_exps[:5], 1):
            claim_id = f"CLM-FALLBACK-EXP-{idx:03d}"
            sharpe_str = f"{exp.metrics['sharpe_ratio']:.2f}" if exp.metrics.get("sharpe_ratio") is not None else "UNAVAILABLE"
            stmt = f"Experiment {exp.experiment_id} ({exp.strategy_name} / {exp.symbol}): Sharpe={sharpe_str}, validation={exp.validation_method}."
            claims.append(
                ScientistClaim(
                    claim_id=claim_id,
                    statement=stmt,
                    claim_type=ClaimType.OBSERVATION,
                    citation_ids=[exp.citation_id],
                )
            )
            supporting_cits.add(exp.citation_id)
            if exp.metrics.get("sharpe_ratio") is not None:
                metric_claims.append(
                    MetricClaim(
                        metric_name="sharpe_ratio",
                        claimed_value=exp.metrics["sharpe_ratio"],
                        citation_ids=[exp.citation_id],
                    )
                )

        summary = f"EvidenceBundle contains {len(bundle.findings)} finding(s) and {len(bundle.experiments)} experiment record(s)."
        ref_strats = sorted({s.strategy_name for s in bundle.strategies if s.is_registered})
        ref_feats = sorted({f.feature_name for f in bundle.features if f.is_registered})

        return self._build_valid_response(
            bundle=bundle,
            question=question,
            summary_conclusion=summary,
            claims=claims,
            metric_claims=metric_claims,
            supporting_citation_ids=sorted(supporting_cits),
            referenced_strategies=ref_strats,
            referenced_features=ref_feats,
        )

    # ── Helper Response Builders ─────────────────────────────────────────────

    def _build_valid_response(
        self,
        bundle: EvidenceBundle,
        question: str,
        summary_conclusion: str,
        claims: list[ScientistClaim],
        metric_claims: list[MetricClaim] | None = None,
        supporting_citation_ids: list[str] | None = None,
        contradicting_citation_ids: list[str] | None = None,
        referenced_strategies: list[str] | None = None,
        referenced_features: list[str] | None = None,
    ) -> ScientistLLMResponse:
        digest = hashlib.sha256(f"{bundle.bundle_id}:{question}".encode()).hexdigest()[:12]

        return ScientistLLMResponse(
            schema_version="1.0.0",
            response_id=f"RESP_FALLBACK_{digest}",
            bundle_id=bundle.bundle_id,
            question=question,
            response_status=ScientistResponseStatus.VALID,
            summary_conclusion=summary_conclusion,
            claims=claims,
            metric_claims=metric_claims or [],
            supporting_citation_ids=supporting_citation_ids or [],
            contradicting_citation_ids=contradicting_citation_ids or [],
            referenced_strategies=referenced_strategies or [],
            referenced_features=referenced_features or [],
            proposed_experiment=None,
            overall_uncertainty=ModelUncertainty(
                uncertainty_level=UncertaintyLevel.LOW,
                qualitative_rationale="Deterministic analysis derived directly from authoritative EvidenceBundle.",
            ),
        )

    def _build_insufficient_evidence_response(
        self, bundle: EvidenceBundle, question: str, reason: str
    ) -> ScientistLLMResponse:
        digest = hashlib.sha256(f"{bundle.bundle_id}:{question}".encode()).hexdigest()[:12]

        return ScientistLLMResponse(
            schema_version="1.0.0",
            response_id=f"RESP_FALLBACK_{digest}",
            bundle_id=bundle.bundle_id,
            question=question,
            response_status=ScientistResponseStatus.INSUFFICIENT_EVIDENCE,
            summary_conclusion=reason,
            claims=[],
            metric_claims=[],
            supporting_citation_ids=[],
            contradicting_citation_ids=[],
            referenced_strategies=[],
            referenced_features=[],
            proposed_experiment=None,
            overall_uncertainty=ModelUncertainty(
                uncertainty_level=UncertaintyLevel.HIGH,
                qualitative_rationale="Insufficient or ungrounded evidence for requested query.",
            ),
        )

    def _verify_or_raise(self, bundle: EvidenceBundle, response: ScientistLLMResponse) -> None:
        val_result = self.validator.validate(bundle, response)
        if val_result.status == CitationValidationStatus.INVALID:
            raise ValueError(
                f"DeterministicScientist generated invalid citation response: {val_result.errors}"
            )
