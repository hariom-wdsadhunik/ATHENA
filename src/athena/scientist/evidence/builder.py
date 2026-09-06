"""EvidenceBundleBuilder for AI Research Scientist (ENG-20 / Task 21.2).

Constructs bounded, immutable, grounded EvidenceBundle instances from ATHENA
research artifacts (ExperimentRecord, Finding, ContradictionRecord, Datasets, Registries).
"""

import hashlib
from datetime import UTC, datetime
from typing import Any

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.models import ExperimentRecord
from athena.features import FEATURE_TRANSFORMER_REGISTRY
from athena.knowledge.contradiction import ContradictionRecord
from athena.knowledge.engine import KnowledgeEngine
from athena.knowledge.models import Finding
from athena.scientist.evidence.bundle import (
    BundleBoundsMetadata,
    ContradictionEvidenceSummary,
    DatasetEvidenceSummary,
    EvidenceBundle,
    EvidenceBundleBounds,
    EvidenceProvenance,
    ExperimentEvidenceSummary,
    FeatureEvidenceSummary,
    FindingEvidenceSummary,
    StrategyEvidenceSummary,
)
from athena.scientist.evidence.retriever import EvidenceRetriever
from athena.scientist.models import ContradictionAnalysis
from athena.strategy import STRATEGY_REGISTRY


class EvidenceBundleBuilder:
    """Builder for constructing bounded, deterministic EvidenceBundle views."""

    def __init__(
        self,
        catalog: ExperimentCatalog | None = None,
        knowledge_engine: KnowledgeEngine | None = None,
        retriever: EvidenceRetriever | None = None,
        default_bounds: EvidenceBundleBounds | None = None,
        git_commit_hash: str = "c3ca8a9",
    ) -> None:
        self.catalog = catalog
        self.knowledge_engine = knowledge_engine
        self.retriever = retriever or (EvidenceRetriever(catalog) if catalog else None)
        self.default_bounds = default_bounds or EvidenceBundleBounds()
        self.git_commit_hash = git_commit_hash

    def build_bundle(
        self,
        question: str,
        symbol: str | None = None,
        strategy_name: str | None = None,
        timeframe: str | None = None,
        findings: list[Finding] | None = None,
        experiments: list[ExperimentRecord] | None = None,
        contradictions: list[ContradictionRecord | ContradictionAnalysis] | None = None,
        datasets: list[Any] | None = None,
        strategy_names: list[str] | None = None,
        feature_names: list[str] | None = None,
        bounds_override: EvidenceBundleBounds | None = None,
    ) -> EvidenceBundle:
        """Construct an EvidenceBundle from available or provided research evidence.

        Args:
            question: Prompt question or query string.
            symbol: Optional symbol filter.
            strategy_name: Optional strategy filter.
            timeframe: Optional timeframe filter.
            findings: Explicit list of Finding objects (or pulled from knowledge_engine).
            experiments: Explicit list of ExperimentRecord objects (or pulled from catalog).
            contradictions: Explicit list of ContradictionRecord/Analysis objects (or pulled from knowledge_engine).
            datasets: Explicit list of Dataset objects/summaries.
            strategy_names: Explicit strategy identifiers.
            feature_names: Explicit feature identifiers.
            bounds_override: Optional custom bounds config for this bundle.

        Returns:
            EvidenceBundle: Immutable, grounded, bounded research evidence bundle.
        """
        bounds = bounds_override or self.default_bounds
        timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

        # Sanitize question text
        clean_question = question.strip()

        # 1. Resolve raw evidence inputs
        raw_findings = list(findings) if findings is not None else []
        if findings is None and self.knowledge_engine is not None:
            raw_findings = self.knowledge_engine.get_findings()

        raw_experiments = list(experiments) if experiments is not None else []
        if experiments is None and self.catalog is not None:
            raw_experiments = self.catalog.registry.list_records()

        raw_contradictions = list(contradictions) if contradictions is not None else []
        if contradictions is None and self.knowledge_engine is not None:
            raw_contradictions = list(self.knowledge_engine.get_contradictions())

        raw_datasets = list(datasets) if datasets is not None else []
        raw_strategies = list(strategy_names) if strategy_names is not None else []
        raw_features = list(feature_names) if feature_names is not None else []

        # Autodiscover strategies/features from experiments if not provided
        if not raw_strategies and raw_experiments:
            discovered_strats = {e.strategy_name for e in raw_experiments if e.strategy_name}
            raw_strategies = sorted(discovered_strats)

        # 2. Filter evidence by criteria
        filtered_findings = self._filter_findings(raw_findings, symbol, timeframe)
        filtered_experiments = self._filter_experiments(
            raw_experiments, symbol, strategy_name, timeframe
        )
        filtered_contradictions = self._filter_contradictions(
            raw_contradictions, symbol, strategy_name, timeframe
        )

        # 3. Sort deterministically
        def _metric_score(e: ExperimentRecord) -> float:
            dsr = e.metrics.get("deflated_sharpe_ratio")
            if dsr is not None:
                return float(dsr)
            sharpe = e.metrics.get("sharpe_ratio")
            if sharpe is not None:
                return float(sharpe)
            return -999.0

        sorted_findings = sorted(filtered_findings, key=lambda f: (-f.confidence_score, f.finding_id))
        sorted_experiments = sorted(
            filtered_experiments,
            key=lambda e: (-_metric_score(e), e.experiment_id),
        )
        sorted_contradictions = sorted(
            filtered_contradictions,
            key=lambda c: getattr(
                c,
                "contradiction_id",
                f"{getattr(c, 'experiment_a_id', '')}_{getattr(c, 'experiment_b_id', '')}",
            ),
        )
        sorted_strategies = sorted(raw_strategies)
        sorted_features = sorted(raw_features)

        # 4. Map to Summary Models
        ds_summaries = [self._map_dataset(d) for d in raw_datasets]
        fnd_summaries = [self._map_finding(f) for f in sorted_findings]
        exp_summaries = [self._map_experiment(e) for e in sorted_experiments]
        ctr_summaries = [self._map_contradiction(c) for c in sorted_contradictions]
        strat_summaries = [self._map_strategy(s) for s in sorted_strategies]
        feat_summaries = [self._map_feature(f) for f in sorted_features]

        # 5. Apply Item Count Bounds
        omitted_fnd = max(0, len(fnd_summaries) - bounds.max_findings)
        omitted_exp = max(0, len(exp_summaries) - bounds.max_experiments)
        omitted_ctr = max(0, len(ctr_summaries) - bounds.max_contradictions)
        omitted_strat = max(0, len(strat_summaries) - bounds.max_strategies)
        omitted_feat = max(0, len(feat_summaries) - bounds.max_features)

        bounded_fnd = fnd_summaries[: bounds.max_findings]
        bounded_exp = exp_summaries[: bounds.max_experiments]
        bounded_ctr = ctr_summaries[: bounds.max_contradictions]
        bounded_strat = strat_summaries[: bounds.max_strategies]
        bounded_feat = feat_summaries[: bounds.max_features]

        is_truncated = (
            omitted_fnd > 0
            or omitted_exp > 0
            or omitted_ctr > 0
            or omitted_strat > 0
            or omitted_feat > 0
        )
        trunc_reason = "Evidence item count exceeded bounds limit" if is_truncated else None

        # 6. Gather Provenance Metadata
        dataset_hashes = sorted({ds.dataset_sha256 for ds in ds_summaries if ds.dataset_sha256} | {exp.dataset_sha256 for exp in bounded_exp if exp.dataset_sha256})
        config_hashes = sorted({exp.config_sha256 for exp in bounded_exp if exp.config_sha256})
        total_citations = (
            len(ds_summaries)
            + len(bounded_fnd)
            + len(bounded_exp)
            + len(bounded_ctr)
            + len(bounded_strat)
            + len(bounded_feat)
        )

        provenance = EvidenceProvenance(
            source_system="ATHENA_RESEARCH_PLATFORM",
            retrieval_timestamp_utc=timestamp,
            dataset_sha256_hashes=dataset_hashes,
            experiment_config_hashes=config_hashes,
            git_commit_hash=self.git_commit_hash,
            total_citations_count=total_citations,
        )

        bundle_id = self._generate_bundle_id(clean_question, timestamp)

        # 7. Construct Initial Bundle
        bounds_meta = BundleBoundsMetadata(
            configured_bounds=bounds,
            is_truncated=is_truncated,
            omitted_findings_count=omitted_fnd,
            omitted_experiments_count=omitted_exp,
            omitted_contradictions_count=omitted_ctr,
            omitted_strategies_count=omitted_strat,
            omitted_features_count=omitted_feat,
            truncation_reason=trunc_reason,
            serialized_bytes=0,
        )

        bundle = EvidenceBundle(
            bundle_id=bundle_id,
            question=clean_question,
            created_at_utc=timestamp,
            datasets=ds_summaries,
            findings=bounded_fnd,
            experiments=bounded_exp,
            contradictions=bounded_ctr,
            strategies=bounded_strat,
            features=bounded_feat,
            provenance=provenance,
            bounds_metadata=bounds_meta,
        )

        # 8. Check Serialized Byte Limit
        serialized_json = bundle.to_json()
        byte_len = len(serialized_json.encode("utf-8"))

        if byte_len > bounds.max_serialized_bytes:
            bundle = self._truncate_to_byte_limit(bundle, bounds, byte_len)
        else:
            # Update byte size in metadata
            final_meta = bundle.bounds_metadata.model_copy(update={"serialized_bytes": byte_len})
            bundle = bundle.model_copy(update={"bounds_metadata": final_meta})

        return bundle

    # ── Internal Mapping Helpers ──────────────────────────────────────────────

    def _map_finding(self, finding: Finding) -> FindingEvidenceSummary:
        citation_id = f"CIT-FND-{finding.finding_id}"
        sha = hashlib.sha256(
            f"{finding.finding_id}:{finding.claim}:{finding.confidence_score}".encode()
        ).hexdigest()
        return FindingEvidenceSummary(
            citation_id=citation_id,
            finding_id=finding.finding_id,
            finding_type=str(finding.finding_type),
            claim=finding.claim,
            symbol=finding.symbol,
            timeframe=finding.timeframe,
            confidence_score=finding.confidence_score,
            source_experiment_ids=list(finding.source_experiment_ids),
            contradicting_experiment_ids=list(finding.contradicting_experiment_ids),
            sha256_hash=sha,
        )

    def _map_experiment(self, record: ExperimentRecord) -> ExperimentEvidenceSummary:
        citation_id = f"CIT-EXP-{record.experiment_id}"
        # Preserve exact float | None metrics without converting None -> 0.0
        clean_metrics: dict[str, float | None] = {}
        for k, v in record.metrics.items():
            val: object = v
            if val is None:
                clean_metrics[k] = None
            else:
                clean_metrics[k] = float(val)  # type: ignore[arg-type]

        return ExperimentEvidenceSummary(
            citation_id=citation_id,
            experiment_id=record.experiment_id,
            strategy_name=record.strategy_name,
            symbol=record.symbol,
            timeframe=record.timeframe,
            validation_method=record.validation_method,
            git_commit_hash=record.git_commit_hash,
            dataset_sha256=record.dataset_sha256,
            config_sha256=record.config_sha256,
            metrics=clean_metrics,
            strategy_params=dict(record.strategy_params),
            tags=list(record.tags),
        )

    def _map_contradiction(
        self, contradiction: ContradictionRecord | ContradictionAnalysis
    ) -> ContradictionEvidenceSummary:
        if isinstance(contradiction, ContradictionRecord):
            cid = f"CTR_{contradiction.experiment_a_id}_{contradiction.experiment_b_id}"
            citation_id = f"CIT-CTR-{cid}"
            return ContradictionEvidenceSummary(
                citation_id=citation_id,
                contradiction_id=cid,
                strategy_name=contradiction.strategy_name,
                symbol=contradiction.symbol,
                timeframe=contradiction.timeframe,
                experiment_id_a=contradiction.experiment_a_id,
                experiment_id_b=contradiction.experiment_b_id,
                divergence_cause="statistical_significance_divergence",
                explanation=f"DSR/Sharpe divergence between {contradiction.experiment_a_id} and {contradiction.experiment_b_id}",
                sharpe_a=contradiction.sharpe_a,
                sharpe_b=contradiction.sharpe_b,
                dsr_a=contradiction.dsr_a,
                dsr_b=contradiction.dsr_b,
            )
        else:
            citation_id = f"CIT-CTR-{contradiction.contradiction_id}"
            return ContradictionEvidenceSummary(
                citation_id=citation_id,
                contradiction_id=contradiction.contradiction_id,
                strategy_name=contradiction.strategy_name,
                symbol="BTCUSDT",
                timeframe="1m",
                experiment_id_a=contradiction.experiment_a.citation_id,
                experiment_id_b=contradiction.experiment_b.citation_id,
                divergence_cause=str(contradiction.primary_divergence_cause),
                explanation=contradiction.detailed_explanation,
                sharpe_a=contradiction.experiment_a.metrics_snapshot.get("sharpe_ratio"),
                sharpe_b=contradiction.experiment_b.metrics_snapshot.get("sharpe_ratio"),
                dsr_a=contradiction.dsr_delta,
                dsr_b=None,
            )

    def _map_strategy(self, name: str) -> StrategyEvidenceSummary:
        citation_id = f"CIT-STRAT-{name}"
        is_reg = STRATEGY_REGISTRY.contains(name)
        return StrategyEvidenceSummary(
            citation_id=citation_id,
            strategy_name=name,
            is_registered=is_reg,
            description=f"Strategy '{name}' (registered={is_reg})",
        )

    def _map_feature(self, name: str) -> FeatureEvidenceSummary:
        citation_id = f"CIT-FEAT-{name}"
        is_reg = FEATURE_TRANSFORMER_REGISTRY.contains(name)
        return FeatureEvidenceSummary(
            citation_id=citation_id,
            feature_name=name,
            is_registered=is_reg,
            description=f"Feature transformer '{name}' (registered={is_reg})",
        )

    def _map_dataset(self, ds: Any) -> DatasetEvidenceSummary:
        ds_id = getattr(ds, "dataset_id", "DS_UNKNOWN")
        citation_id = f"CIT-DS-{ds_id}"
        return DatasetEvidenceSummary(
            citation_id=citation_id,
            dataset_id=ds_id,
            symbol=getattr(ds, "symbol", "UNKNOWN"),
            timeframe=getattr(ds, "timeframe", "1m"),
            dataset_sha256=getattr(ds, "dataset_sha256", getattr(ds, "sha256_hash", "0" * 64)),
            record_count=getattr(ds, "record_count", None),
            start_date=getattr(ds, "start_date", None),
            end_date=getattr(ds, "end_date", None),
        )

    # ── Filtering Helpers ─────────────────────────────────────────────────────

    def _filter_findings(
        self, findings: list[Finding], symbol: str | None, timeframe: str | None
    ) -> list[Finding]:
        res: list[Finding] = []
        for f in findings:
            if symbol and f.symbol != symbol:
                continue
            if timeframe and f.timeframe != timeframe:
                continue
            res.append(f)
        return res

    def _filter_experiments(
        self,
        experiments: list[ExperimentRecord],
        symbol: str | None,
        strategy_name: str | None,
        timeframe: str | None,
    ) -> list[ExperimentRecord]:
        res: list[ExperimentRecord] = []
        for e in experiments:
            if symbol and e.symbol != symbol:
                continue
            if strategy_name and e.strategy_name != strategy_name:
                continue
            if timeframe and e.timeframe != timeframe:
                continue
            res.append(e)
        return res

    def _filter_contradictions(
        self,
        contradictions: list[ContradictionRecord | ContradictionAnalysis],
        symbol: str | None,
        strategy_name: str | None,
        timeframe: str | None,
    ) -> list[ContradictionRecord | ContradictionAnalysis]:
        res: list[ContradictionRecord | ContradictionAnalysis] = []
        for c in contradictions:
            c_strat = getattr(c, "strategy_name", None)
            c_sym = getattr(c, "symbol", None)
            c_tf = getattr(c, "timeframe", None)

            if strategy_name and c_strat and c_strat != strategy_name:
                continue
            if symbol and c_sym and c_sym != symbol:
                continue
            if timeframe and c_tf and c_tf != timeframe:
                continue
            res.append(c)
        return res

    def _generate_bundle_id(self, question: str, timestamp: str) -> str:
        digest = hashlib.sha256(f"{question}:{timestamp}".encode()).hexdigest()[:12]
        dt_stamp = timestamp.replace("-", "").replace(":", "").replace("T", "_").replace("Z", "")
        return f"BND_{dt_stamp}_{digest}"

    def _truncate_to_byte_limit(
        self, bundle: EvidenceBundle, bounds: EvidenceBundleBounds, current_bytes: int
    ) -> EvidenceBundle:
        """Iteratively remove low-priority evidence items until bundle fits max_serialized_bytes."""
        exps = list(bundle.experiments)
        fnds = list(bundle.findings)
        ctrs = list(bundle.contradictions)

        omitted_exp = bundle.bounds_metadata.omitted_experiments_count
        omitted_fnd = bundle.bounds_metadata.omitted_findings_count
        omitted_ctr = bundle.bounds_metadata.omitted_contradictions_count

        while current_bytes > bounds.max_serialized_bytes and (exps or fnds or ctrs):
            if len(exps) > 1:
                exps.pop()
                omitted_exp += 1
            elif len(fnds) > 1:
                fnds.pop()
                omitted_fnd += 1
            elif len(ctrs) > 0:
                ctrs.pop()
                omitted_ctr += 1
            elif len(exps) == 1:
                exps.pop()
                omitted_exp += 1
            elif len(fnds) == 1:
                fnds.pop()
                omitted_fnd += 1

            meta = BundleBoundsMetadata(
                configured_bounds=bounds,
                is_truncated=True,
                omitted_findings_count=omitted_fnd,
                omitted_experiments_count=omitted_exp,
                omitted_contradictions_count=omitted_ctr,
                omitted_strategies_count=bundle.bounds_metadata.omitted_strategies_count,
                omitted_features_count=bundle.bounds_metadata.omitted_features_count,
                truncation_reason=f"Serialized byte size ({current_bytes} B) exceeded limit ({bounds.max_serialized_bytes} B)",
                serialized_bytes=0,
            )

            bundle = bundle.model_copy(
                update={
                    "experiments": exps,
                    "findings": fnds,
                    "contradictions": ctrs,
                    "bounds_metadata": meta,
                }
            )

            json_str = bundle.to_json()
            current_bytes = len(json_str.encode("utf-8"))

        final_meta = bundle.bounds_metadata.model_copy(update={"serialized_bytes": current_bytes})
        return bundle.model_copy(update={"bounds_metadata": final_meta})
