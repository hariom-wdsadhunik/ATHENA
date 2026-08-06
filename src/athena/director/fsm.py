"""Finite State Machine for Autonomous Research Director (ENG-20).

Manages valid state transitions across the 8-state director lifecycle.
"""

from enum import StrEnum

from athena.core.exceptions import AthenaError


class StateMachineError(AthenaError):
    """Exception raised when an invalid state transition is attempted."""


class DirectorState(StrEnum):
    """Execution state of Autonomous Research Director."""

    IDLE = "IDLE"
    MONITORING = "MONITORING"
    EVALUATING_GAPS = "EVALUATING_GAPS"
    ALLOCATING_COMPUTE = "ALLOCATING_COMPUTE"
    PLANNING_ROADMAP = "PLANNING_ROADMAP"
    AWAITING_HUMAN_APPROVAL = "AWAITING_HUMAN_APPROVAL"
    DISPATCHING_CAMPAIGNS = "DISPATCHING_CAMPAIGNS"
    SUPERVISING_EXECUTION = "SUPERVISING_EXECUTION"
    AUDITING_PAUSED = "AUDITING_PAUSED"


class DirectorStateMachine:
    """Manages deterministic lifecycle state transitions."""

    # Valid state transition matrix
    VALID_TRANSITIONS: dict[DirectorState, set[DirectorState]] = {
        DirectorState.IDLE: {DirectorState.MONITORING},
        DirectorState.MONITORING: {DirectorState.EVALUATING_GAPS, DirectorState.IDLE},
        DirectorState.EVALUATING_GAPS: {DirectorState.ALLOCATING_COMPUTE, DirectorState.IDLE},
        DirectorState.ALLOCATING_COMPUTE: {DirectorState.PLANNING_ROADMAP},
        DirectorState.PLANNING_ROADMAP: {DirectorState.AWAITING_HUMAN_APPROVAL},
        DirectorState.AWAITING_HUMAN_APPROVAL: {
            DirectorState.DISPATCHING_CAMPAIGNS,
            DirectorState.IDLE,
        },
        DirectorState.DISPATCHING_CAMPAIGNS: {DirectorState.SUPERVISING_EXECUTION},
        DirectorState.SUPERVISING_EXECUTION: {DirectorState.AUDITING_PAUSED},
        DirectorState.AUDITING_PAUSED: {DirectorState.MONITORING, DirectorState.IDLE},
    }

    def __init__(self, initial_state: DirectorState = DirectorState.IDLE) -> None:
        self._state = initial_state

    @property
    def current_state(self) -> DirectorState:
        return self._state

    def transition_to(self, target_state: DirectorState) -> DirectorState:
        """Attempt to transition state machine to target_state."""
        allowed = self.VALID_TRANSITIONS.get(self._state, set())
        if target_state not in allowed:
            raise StateMachineError(
                f"Invalid Director transition: '{self._state}' -> '{target_state}'. "
                f"Allowed transitions from '{self._state}': {[s.value for s in allowed]}"
            )
        self._state = target_state
        return self._state

    def reset(self) -> None:
        """Reset state machine to IDLE."""
        self._state = DirectorState.IDLE
