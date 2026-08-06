# Chapter 4: FastAPI Workspace Server Architecture

## 1. Purpose

### Problem Solved
Quantitative researchers need a responsive interactive desktop interface to explore experiment timelines, view knowledge graphs, inspect dataset health, and chat with AI agents without complex deployment overhead or heavy JavaScript frameworks.

The **FastAPI Workspace Server** (`src/athena/workspace/server/`) provides a lightweight, local-first REST and WebSocket server hosting the Vanilla ES Module Single Page Application (SPA).

---

## 2. Architecture & File Structure

```
src/athena/workspace/
├── server/
│   ├── app.py                      # FastAPI application factory & router mounts
│   ├── dependencies.py             # Dependency injection context (WorkspaceContext)
│   ├── websocket.py                # WebSocket connection manager & event bus
│   └── routes/
│       ├── catalog.py              # Experiment catalog REST endpoints
│       ├── intelligence.py        # Feature importance, SHAP, regime robustness routes
│       ├── reports.py             # TearSheet HTML & Markdown report endpoints
│       ├── storage.py             # Artifact inspector endpoints
│       ├── campaigns.py           # Campaign management REST routes
│       ├── knowledge.py           # Knowledge graph REST routes
│       ├── scientist.py           # AI Scientist chat & EVOI planning routes
│       ├── director.py            # Autonomous Director FSM status & approval routes
│       └── datasets.py            # v3 Dataset Management Platform REST API
└── static/                        # Single Page Application (SPA) static files
    ├── index.html                  # Main UI shell
    ├── css/workspace.css           # Vanilla CSS design tokens & glassmorphism rules
    └── js/                         # Vanilla ES Module scripts
        ├── app.js                  # SPA bootstrapper
        ├── store.js                # State store
        ├── router.js               # Hash router
        ├── ws.js                   # WebSocket client
        ├── shortcuts.js            # Command palette & hotkey manager
        └── components/             # 16 interactive UI module components
```

---

## 3. Dependency Injection & Context Pattern (`src/athena/workspace/server/dependencies.py`)

```python
class WorkspaceContext:
    """Singleton container providing shared services to all FastAPI REST routes."""
    
    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.catalog = ExperimentCatalog(root_dir / "artifacts" / "catalog")
        self.dataset_service = DatasetService(root_dir / "datasets")
        self.knowledge_engine = KnowledgeEngine(self.catalog)
        self.director_fsm = DirectorStateMachine()

_context_instance: WorkspaceContext | None = None

def get_workspace_context(root_dir: Path | None = None) -> WorkspaceContext:
    global _context_instance
    if _context_instance is None:
        if root_dir is None:
            root_dir = Path(".").resolve()
        _context_instance = WorkspaceContext(root_dir)
    return _context_instance
```

---

## 4. Application Factory (`src/athena/workspace/server/app.py`)

```python
def create_workspace_app(root_dir: Path | str = ".") -> FastAPI:
    """Create and configure FastAPI Workspace Server application instance."""
    root_path = Path(root_dir).resolve()
    get_workspace_context(root_dir=root_path)

    app = FastAPI(
        title="ATHENA Interactive Research Workspace",
        description="Desktop-first quantitative research explorer and intelligence dashboard.",
        version="2.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # Mount REST & WebSocket Routers
    app.include_router(catalog_router)
    app.include_router(intelligence_router)
    app.include_router(reports_router)
    app.include_router(storage_router)
    app.include_router(campaigns_router)
    app.include_router(knowledge_router)
    app.include_router(scientist_router)
    app.include_router(director_router)
    app.include_router(datasets_router)
    app.include_router(ws_router)

    # Mount Static SPA Files
    static_dir = Path(__file__).parent.parent / "static"
    if static_dir.exists():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    return app
```

---

## 5. Sequence Diagram: Server Request Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant Browser as Web Browser (SPA)
    participant App as FastAPI App (app.py)
    participant Route as datasets_router (routes/datasets.py)
    participant Service as DatasetService (datasets/service.py)
    participant FS as Physical File System

    Browser->>App: GET /api/v1/datasets/DS_000001
    App->>Route: Match route handler
    Route->>Service: get_dataset("DS_000001")
    Service->>FS: Read registry.json & metadata JSON
    FS-->>Service: Metadata Dict
    Service-->>Route: DatasetMetadata object
    Route-->>App: JSON Response (Status 200 OK)
    App-->>Browser: HTTP 200 (DatasetMetadata JSON)
```

---

## 6. How to Run the Workspace Server

Launch via Python CLI:
```bash
python -m uvicorn athena.workspace.server.app:create_workspace_app --factory --host 127.0.0.1 --port 8000
```
Open browser at `http://127.0.0.1:8000`.

---

## 7. Knowledge Check (10 Questions)

1. What file contains the FastAPI application factory function?
2. How is dependency injection handled across Workspace REST routes?
3. Where are static SPA assets stored on disk?
4. Name five REST routers mounted in `app.py`.
5. How does `CORSMiddleware` protect local UI access?
6. Which singleton context manages shared catalog and service instances?
7. What route prefix is used by dataset management endpoints?
8. How are static SPA files served by FastAPI?
9. Which module handles WebSocket connections for live notifications?
10. What port does the uvicorn server run on by default?

---

## 8. Practical Exercises

### Exercise 4.1: Inspect Workspace Routes
Open `src/athena/workspace/server/app.py` and trace router mounts. Run unit tests `python -m pytest tests/unit/test_workspace.py`.
