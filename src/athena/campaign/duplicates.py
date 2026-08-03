"""Duplicate experiment prevention engine for ATHENA Research Campaigns."""

import hashlib
import json
from typing import Any

from athena.catalog.catalog import ExperimentCatalog


class DuplicateExperimentDetector:
    """Detects duplicate or highly similar experiment configurations against catalog records."""

    def __init__(self, catalog: ExperimentCatalog) -> None:
        self.catalog = catalog

    def compute_config_hash(self, config: dict[str, Any]) -> str:
        """Compute deterministic SHA256 hash of configuration dictionary."""
        serialized = json.dumps(config, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def check_duplicate(
        self, candidate_config: dict[str, Any], similarity_threshold: float = 0.98
    ) -> tuple[bool, str | None, float]:
        """Check if candidate configuration matches or is highly similar to an existing catalog record.

        Returns (is_duplicate, matching_experiment_id, similarity_score).
        """
        candidate_hash = self.compute_config_hash(candidate_config)
        all_records = self.catalog.search("")

        for rec in all_records:
            if rec.config_sha256 == candidate_hash:
                return True, rec.experiment_id, 1.0

        # Parameter key-value Jaccard similarity check
        cand_items = set(self._flatten_config(candidate_config))
        if not cand_items:
            return False, None, 0.0

        for rec in all_records:
            rec_items = set(self._flatten_config(rec.strategy_params))
            if not rec_items:
                continue
            intersection = len(cand_items.intersection(rec_items))
            union = len(cand_items.union(rec_items))
            similarity = intersection / float(union) if union > 0 else 0.0

            if similarity >= similarity_threshold:
                return True, rec.experiment_id, float(similarity)

        return False, None, 0.0

    def _flatten_config(self, d: dict[str, Any], prefix: str = "") -> list[str]:
        """Flatten nested configuration dictionary into key=value string tuples."""
        items: list[str] = []
        for k, v in d.items():
            key = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                items.extend(self._flatten_config(v, key))
            else:
                items.append(f"{key}={v}")
        return items
