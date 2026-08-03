"""Duplicate Detection Engine for ATHENA v2.

Identifies exact duplicate experiments (matching SHA256 checksums) and calculates
configuration similarity scores across experiment records.
"""

from collections.abc import Sequence
from typing import Any

from athena.catalog.models import DuplicateMatch, ExperimentRecord


class DuplicateDetectionEngine:
    """Detects exact duplicate and near-duplicate experiments in the catalog."""

    def find_duplicates(
        self,
        experiments: Sequence[ExperimentRecord],
        similarity_threshold: float = 0.80,
    ) -> list[DuplicateMatch]:
        """Identify duplicate or near-duplicate experiments across a sequence of records.

        Args:
            experiments: Sequence of ExperimentRecord objects.
            similarity_threshold: Threshold ratio (0.0 to 1.0) to flag config similarity.

        Returns:
            List of DuplicateMatch records.
        """
        matches: list[DuplicateMatch] = []
        n = len(experiments)

        for i in range(n):
            for j in range(i + 1, n):
                exp1, exp2 = experiments[i], experiments[j]

                # 1. Exact SHA256 Match
                if exp1.config_sha256 and exp1.config_sha256 == exp2.config_sha256:
                    matches.append(
                        DuplicateMatch(
                            experiment_id=exp1.experiment_id,
                            matched_experiment_id=exp2.experiment_id,
                            match_type="exact_sha256",
                            similarity_score=1.0,
                            differing_keys=[],
                        )
                    )
                    continue

                # 2. Config Parameter Similarity Match
                sim_score, diff_keys = self.compute_config_similarity(
                    exp1.strategy_params, exp2.strategy_params
                )
                if sim_score >= similarity_threshold:
                    matches.append(
                        DuplicateMatch(
                            experiment_id=exp1.experiment_id,
                            matched_experiment_id=exp2.experiment_id,
                            match_type="config_similarity",
                            similarity_score=sim_score,
                            differing_keys=diff_keys,
                        )
                    )

        return matches

    def compute_config_similarity(
        self,
        params1: dict[str, Any],
        params2: dict[str, Any],
    ) -> tuple[float, list[str]]:
        """Compute Jaccard parameter similarity score and identify differing keys.

        Returns:
            Tuple of (similarity_score, list_of_differing_keys).
        """
        keys1, keys2 = set(params1.keys()), set(params2.keys())
        all_keys = keys1.union(keys2)

        if not all_keys:
            return 1.0, []

        matching_count = 0
        differing_keys: list[str] = []

        for k in all_keys:
            if k in params1 and k in params2:
                if params1[k] == params2[k]:
                    matching_count += 1
                else:
                    differing_keys.append(k)
            else:
                differing_keys.append(k)

        similarity = float(matching_count / len(all_keys))
        return similarity, differing_keys
