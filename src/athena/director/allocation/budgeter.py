"""Compute Budgeter for Autonomous Research Director (ENG-20).

Implements 0-1 Knapsack dynamic programming resource allocation for compute budgets.
"""

from athena.director.models import ComputeBudget, ResearchObjective


class ComputeBudgeter:
    """Allocates compute budgets using 0-1 Knapsack optimization."""

    def allocate_budget(
        self,
        budget: ComputeBudget,
        candidate_objectives: list[ResearchObjective],
    ) -> tuple[ComputeBudget, list[ResearchObjective]]:
        """Allocate budget to highest EVR objectives using 0-1 Knapsack algorithm."""
        if not candidate_objectives or budget.max_trials <= 0:
            return budget, []

        capacity = budget.max_trials
        n = len(candidate_objectives)

        # Scale EVR scores to integers for DP table
        values = [int(obj.evr_score * 1000) for obj in candidate_objectives]
        weights = [obj.estimated_cost_trials for obj in candidate_objectives]

        # DP table DP[i][w]
        dp = [[0] * (capacity + 1) for _ in range(n + 1)]

        for i in range(1, n + 1):
            w = weights[i - 1]
            v = values[i - 1]
            for cap in range(capacity + 1):
                if w <= cap:
                    dp[i][cap] = max(dp[i - 1][cap], dp[i - 1][cap - w] + v)
                else:
                    dp[i][cap] = dp[i - 1][cap]

        # Backtrack selected items
        selected: list[ResearchObjective] = []
        cap = capacity
        for i in range(n, 0, -1):
            if dp[i][cap] != dp[i - 1][cap]:
                obj = candidate_objectives[i - 1]
                obj.status = "APPROVED"
                selected.append(obj)
                cap -= weights[i - 1]

        selected.reverse()

        total_trials = sum(obj.estimated_cost_trials for obj in selected)
        updated_budget = ComputeBudget(
            max_trials=budget.max_trials,
            max_execution_seconds=budget.max_execution_seconds,
            max_parallel_threads=budget.max_parallel_threads,
            allocated_trials=total_trials,
            allocated_seconds=total_trials * 10.0,
        )

        return updated_budget, selected
