"""Exceptions for Multi-Experiment Sweep Orchestrator in ATHENA (ENG-11)."""

from athena.core.exceptions import AthenaError


class OrchestrationError(AthenaError):
    """Base exception for all multi-experiment orchestration errors."""


class SweepGuardrailError(OrchestrationError):
    """Raised when a sweep configuration violates resource limits or safety guardrails."""


class SweepResumeError(OrchestrationError):
    """Raised when a sweep resume operation fails integrity or configuration validation."""


class SweepCircuitBreakerError(OrchestrationError):
    """Raised when execution halts due to exceeding error thresholds or consecutive failures."""


class SweepTimeoutError(OrchestrationError):
    """Raised when sweep or trial execution exceeds allocated timeout bounds."""
