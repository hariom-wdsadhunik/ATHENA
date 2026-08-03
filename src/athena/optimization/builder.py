"""Search Space and Parameter Distribution Builders for ATHENA v2."""

import itertools
from typing import Any

import numpy as np

from athena.core.exceptions import AthenaOptimizationError


class SearchSpace:
    """Helper class for defining and expanding hyperparameter search spaces."""

    def __init__(self, space_map: dict[str, Any]) -> None:
        """Initialize SearchSpace from a parameter dictionary.

        Args:
            space_map: Dictionary mapping parameter paths to lists of candidate values
                       or distribution specification dicts.
        """
        if not space_map:
            raise AthenaOptimizationError("Search space dictionary cannot be empty.")
        self.space_map = space_map
        self._parsed_grid = self._parse_space(space_map)

    def _parse_space(self, space_map: dict[str, Any]) -> dict[str, list[Any]]:
        """Parse raw space_map into concrete candidate list arrays per parameter."""
        parsed: dict[str, list[Any]] = {}
        for param, spec in space_map.items():
            if isinstance(spec, list):
                if not spec:
                    raise AthenaOptimizationError(f"Parameter '{param}' candidate list cannot be empty.")
                parsed[param] = list(spec)
            elif isinstance(spec, dict):
                spec_type = str(spec.get("type", "grid")).lower()
                if spec_type in ("grid", "categorical"):
                    vals = spec.get("values", [])
                    if not vals:
                        raise AthenaOptimizationError(f"Parameter '{param}' grid values cannot be empty.")
                    parsed[param] = list(vals)
                elif spec_type in ("int", "int_range"):
                    low_i = int(spec["low"])
                    high_i = int(spec["high"])
                    step_i = int(spec.get("step", 1))
                    parsed[param] = list(range(low_i, high_i + 1, step_i))
                elif spec_type in ("float", "uniform"):
                    low_f = float(spec["low"])
                    high_f = float(spec["high"])
                    num_i = int(spec.get("num", 10))
                    parsed[param] = [float(x) for x in np.linspace(low_f, high_f, num_i)]
                else:
                    raise AthenaOptimizationError(f"Unsupported distribution spec type '{spec_type}' for param '{param}'.")
            else:
                # Single fixed scalar parameter
                parsed[param] = [spec]
        return parsed

    @property
    def grid_map(self) -> dict[str, list[Any]]:
        """Dictionary mapping parameter names to lists of candidate values."""
        return self._parsed_grid

    def calculate_total_combinations(self) -> int:
        """Calculate total Cartesian product size of search space."""
        total = 1
        for vals in self._parsed_grid.values():
            total *= len(vals)
        return total

    def generate_grid_combinations(self) -> list[dict[str, Any]]:
        """Generate full Cartesian product list of candidate parameter dicts."""
        keys = list(self._parsed_grid.keys())
        value_lists = [self._parsed_grid[k] for k in keys]
        combinations = []
        for combo in itertools.product(*value_lists):
            combinations.append(dict(zip(keys, combo, strict=True)))
        return combinations

    def sample_random_combinations(self, n_iter: int, rng: np.random.Generator) -> list[dict[str, Any]]:
        """Sample n_iter unique/random candidate parameter dicts using RNG.

        Args:
            n_iter: Total samples to draw.
            rng: Initialized NumPy random Generator.

        Returns:
            List of sampled parameter dictionaries.
        """
        all_combos = self.generate_grid_combinations()
        total = len(all_combos)
        if n_iter >= total:
            return all_combos

        indices = rng.choice(total, size=n_iter, replace=False)
        return [all_combos[int(idx)] for idx in indices]
