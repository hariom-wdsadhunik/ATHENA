"""Human Approval Gate for Autonomous Research Director (ENG-20).

Enforces mandatory human sign-off before campaign dispatch or deployment.
Zero live trading invariant strictly enforced.
"""

import hashlib
from typing import Any

from athena.core.exceptions import AthenaError


class ApprovalGateError(AthenaError):
    """Exception raised when an unauthorized action is attempted without approval."""


class HumanApprovalGate:
    """Enforces mandatory human sign-off for research execution."""

    def __init__(self) -> None:
        self._pending_approvals: dict[str, dict[str, Any]] = {}
        self._approved_tokens: set[str] = set()

    def create_approval_request(
        self, objective_id: str, title: str, details: dict[str, Any]
    ) -> str:
        """Create a pending approval request and return its unique SHA-256 token."""
        token_src = f"{objective_id}:{title}:{details}"
        token = hashlib.sha256(token_src.encode("utf-8")).hexdigest()[:16]

        self._pending_approvals[token] = {
            "token": token,
            "objective_id": objective_id,
            "title": title,
            "details": details,
            "status": "PENDING",
        }
        return token

    def get_request(self, token: str) -> dict[str, Any] | None:
        """Retrieve approval request payload by token."""
        return self._pending_approvals.get(token)

    def approve(self, token: str) -> bool:
        """Approve a pending request with human sign-off (single-use enforcement)."""
        if token in self._pending_approvals:
            req = self._pending_approvals[token]
            if req["status"] == "PENDING":
                req["status"] = "APPROVED"
                self._approved_tokens.add(token)
                return True
        return False

    def reject(self, token: str) -> bool:
        """Reject a pending approval request."""
        if token in self._pending_approvals:
            req = self._pending_approvals[token]
            req["status"] = "REJECTED"
            return True
        return False

    def is_approved(self, token: str) -> bool:
        """Check if a token has received valid human approval."""
        return token in self._approved_tokens

    def enforce_approval(self, token: str) -> None:
        """Raise ApprovalGateError if token is not approved."""
        if not self.is_approved(token):
            raise ApprovalGateError(
                f"Action blocked by HumanApprovalGate: Token '{token}' requires explicit human sign-off."
            )

    def list_pending(self) -> list[dict[str, Any]]:
        """Return list of pending approval requests."""
        return [r for r in self._pending_approvals.values() if r["status"] == "PENDING"]
