"""Middleware package for ATHENA Interactive Research Workspace (ENG-32)."""

from athena.workspace.server.middleware.security import AthenaSecurityMiddleware

__all__ = ["AthenaSecurityMiddleware"]
