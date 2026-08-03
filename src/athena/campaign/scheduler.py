"""DAG-based experiment trial scheduler for ATHENA Research Campaigns."""

from collections import deque
from typing import Any

from athena.campaign.models import Hypothesis, HypothesisStatus


class CampaignScheduler:
    """Manages topological DAG execution and dependency pruning for campaign hypotheses."""

    def __init__(self, hypotheses: list[Hypothesis]) -> None:
        self.hypotheses_map: dict[str, Hypothesis] = {h.hypothesis_id: h for h in hypotheses}
        self.in_degree: dict[str, int] = {h.hypothesis_id: 0 for h in hypotheses}
        self.adjacency: dict[str, list[str]] = {h.hypothesis_id: [] for h in hypotheses}
        self.pruned_hypotheses: set[str] = set()

        self._build_dag()

    def _build_dag(self) -> None:
        """Build DAG dependency graph."""
        for h in self.hypotheses_map.values():
            for child_id in h.dependent_hypothesis_ids:
                if child_id in self.hypotheses_map:
                    self.adjacency[h.hypothesis_id].append(child_id)
                    self.in_degree[child_id] += 1

    def get_topological_order(self) -> list[str]:
        """Compute topological sort of hypothesis IDs."""
        queue = deque([h_id for h_id, deg in self.in_degree.items() if deg == 0])
        order: list[str] = []

        in_degree_copy = self.in_degree.copy()
        while queue:
            node = queue.popleft()
            order.append(node)
            for neighbor in self.adjacency[node]:
                in_degree_copy[neighbor] -= 1
                if in_degree_copy[neighbor] == 0:
                    queue.append(neighbor)

        if len(order) != len(self.hypotheses_map):
            raise ValueError("Cycle detected in hypothesis dependency graph.")

        return order

    def update_hypothesis_state(self, hypothesis_id: str, new_status: HypothesisStatus) -> list[str]:
        """Update hypothesis status and prune child hypotheses if REJECTED.

        Returns list of pruned child hypothesis IDs.
        """
        if hypothesis_id not in self.hypotheses_map:
            return []

        h = self.hypotheses_map[hypothesis_id]
        updated_h = Hypothesis(
            hypothesis_id=h.hypothesis_id,
            parent_question_id=h.parent_question_id,
            description=h.description,
            prior_probability=h.prior_probability,
            current_posterior=h.current_posterior,
            bayes_factor_accumulated=h.bayes_factor_accumulated,
            status=new_status,
            experiment_config_templates=h.experiment_config_templates,
            dependent_hypothesis_ids=h.dependent_hypothesis_ids,
        )
        self.hypotheses_map[hypothesis_id] = updated_h

        newly_pruned: list[str] = []
        if new_status == HypothesisStatus.REJECTED:
            # Cascade pruning to all dependent descendants
            queue = deque(h.dependent_hypothesis_ids)
            while queue:
                child = queue.popleft()
                if child in self.hypotheses_map and child not in self.pruned_hypotheses:
                    self.pruned_hypotheses.add(child)
                    newly_pruned.append(child)
                    ch = self.hypotheses_map[child]
                    self.hypotheses_map[child] = Hypothesis(
                        hypothesis_id=ch.hypothesis_id,
                        parent_question_id=ch.parent_question_id,
                        description=ch.description,
                        prior_probability=ch.prior_probability,
                        current_posterior=ch.current_posterior,
                        bayes_factor_accumulated=ch.bayes_factor_accumulated,
                        status=HypothesisStatus.REJECTED,
                        experiment_config_templates=ch.experiment_config_templates,
                        dependent_hypothesis_ids=ch.dependent_hypothesis_ids,
                    )
                    queue.extend(ch.dependent_hypothesis_ids)

        return newly_pruned

    def get_ready_trial_configs(self) -> list[tuple[str, dict[str, Any]]]:
        """Get list of (hypothesis_id, config_template) ready for trial execution."""
        ready: list[tuple[str, dict[str, Any]]] = []
        for h_id in self.get_topological_order():
            if h_id in self.pruned_hypotheses:
                continue
            h = self.hypotheses_map[h_id]
            if h.status == HypothesisStatus.UNTESTED or h.status == HypothesisStatus.INCONCLUSIVE:
                for cfg in h.experiment_config_templates:
                    ready.append((h_id, cfg))
        return ready
