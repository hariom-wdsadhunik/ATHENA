"""FastAPI application factory for ATHENA Interactive Research Workspace (ENG-16)."""

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from athena.workspace.server.config import get_allowed_origins
from athena.workspace.server.dependencies import get_workspace_context
from athena.workspace.server.middleware.security import AthenaSecurityMiddleware
from athena.workspace.server.routes.campaigns import router as campaigns_router
from athena.workspace.server.routes.catalog import router as catalog_router
from athena.workspace.server.routes.dashboard import router as dashboard_router
from athena.workspace.server.routes.datasets import router as datasets_router
from athena.workspace.server.routes.director import router as director_router
from athena.workspace.server.routes.experiments import router as experiments_router
from athena.workspace.server.routes.intelligence import router as intelligence_router
from athena.workspace.server.routes.knowledge import router as knowledge_router
from athena.workspace.server.routes.reports import router as reports_router
from athena.workspace.server.routes.research import router as research_router
from athena.workspace.server.routes.scientist import router as scientist_router
from athena.workspace.server.routes.storage import router as storage_router
from athena.workspace.server.routes.websocket import router as ws_router


def create_workspace_app(
    root_dir: Path | str = ".",
    limiter: Any | None = None,
    custom_tunnel_secret: str | None = None,
) -> FastAPI:
    """Create and configure FastAPI Workspace Server application instance."""
    root_path = Path(root_dir).resolve()
    get_workspace_context(root_dir=root_path)

    app = FastAPI(
        title="ATHENA Interactive Research Workspace",
        description="Desktop-first quantitative research explorer, diff viewer, and intelligence dashboard.",
        version="2.0.0",
    )

    # Register Athena Ingress Security & Rate Limiting Middleware (ENG-32)
    app.add_middleware(
        AthenaSecurityMiddleware,
        limiter=limiter,
        custom_tunnel_secret=custom_tunnel_secret,
    )

    # Configure restricted CORS origins (ENG-32)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_allowed_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # Include REST and WebSocket routers
    app.include_router(dashboard_router)
    app.include_router(experiments_router)
    app.include_router(catalog_router)
    app.include_router(intelligence_router)
    app.include_router(reports_router)
    app.include_router(research_router)
    app.include_router(storage_router)
    app.include_router(campaigns_router)
    app.include_router(knowledge_router)
    app.include_router(scientist_router)
    app.include_router(director_router)
    app.include_router(datasets_router)
    app.include_router(ws_router)

    # System health check endpoint for deployment monitoring
    @app.get("/api/v1/health", tags=["health"])
    def get_health_check() -> dict[str, Any]:
        """System health and readiness check for ATHENA deployment monitoring."""
        ctx = get_workspace_context()
        return {
            "status": "healthy",
            "version": "2.0.0",
            "environment": "production",
            "experiments_count": len(ctx.catalog.registry.list_records()),
        }

    # Mount static assets if static directory exists
    static_dir = Path(__file__).parent.parent / "static"
    if static_dir.exists():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    return app
