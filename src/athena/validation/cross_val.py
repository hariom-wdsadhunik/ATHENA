"""Combinatorial Purged Cross-Validation (CPCV) for ATHENA v2.

Implements temporal cross-validation with purging (removing overlapping bars)
and embargoing (inserting isolation buffers) to eliminate serial correlation leakage.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CVSplit:
    """Immutable cross-validation split container holding train and test index arrays."""

    train_indices: np.ndarray
    test_indices: np.ndarray


class CombinatorialPurgedCV:
    """Combinatorial Purged Cross-Validation (CPCV) generator with purging and embargoing."""

    def __init__(self, n_splits: int = 5, purge_window: int = 5, embargo_window: int = 5) -> None:
        if n_splits < 2:
            raise ValueError("n_splits must be >= 2.")
        self.n_splits = n_splits
        self.purge_window = purge_window
        self.embargo_window = embargo_window

    def split(self, num_samples: int) -> list[CVSplit]:
        """Generate purged and embargoed train/test index splits across num_samples.

        Args:
            num_samples: Total number of temporal rows in dataset.

        Returns:
            List of CVSplit objects.
        """
        if num_samples < self.n_splits * 2:
            raise ValueError(f"num_samples ({num_samples}) too small for {self.n_splits} splits.")

        fold_size = num_samples // self.n_splits
        splits: list[CVSplit] = []

        for i in range(self.n_splits):
            test_start = i * fold_size
            test_end = (i + 1) * fold_size if i < self.n_splits - 1 else num_samples
            test_indices = np.arange(test_start, test_end)

            # Purging: purge range before test_start and after test_end
            purge_start = max(0, test_start - self.purge_window)
            # Embargoing: embargo range immediately following test_end
            embargo_end = min(num_samples, test_end + self.embargo_window)

            all_indices = np.arange(num_samples)
            # Mask out test set + purge zone + embargo zone
            excluded_mask = (all_indices >= purge_start) & (all_indices < embargo_end)
            train_indices = all_indices[~excluded_mask]

            splits.append(CVSplit(train_indices=train_indices, test_indices=test_indices))

        return splits
