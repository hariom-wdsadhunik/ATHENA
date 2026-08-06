# Chapter 18: Interactive Workspace SPA UI Architecture

## 1. Purpose

### Problem Solved
Heavy JavaScript single-page application frameworks (React, Angular, Vue) introduce complex build steps, node_modules dependencies, and bundle compilation delays.

The **ATHENA Interactive Workspace SPA** (`src/athena/workspace/static/`) is implemented strictly as a **Vanilla ES Module** application using standard browser APIs, responsive CSS glassmorphism, hash routing, and an observable state store.

---

## 2. Architecture & File Structure

```
src/athena/workspace/static/
├── index.html                           # Single Page Application HTML shell
├── css/
│   └── workspace.css                    # Custom CSS design system & glassmorphism
└── js/
    ├── app.js                           # WorkspaceApp bootstrapper & module router
    ├── store.js                         # WorkspaceStore single source of truth
    ├── router.js                        # URL hash router (#/timeline, #/datasets)
    ├── api_client.js                    # REST API client wrapper
    ├── ws.js                            # WebSocket event listener client
    ├── shortcuts.js                     # Command palette (Ctrl+K) & hotkey manager (g a, g e)
    └── components/                      # 16 modular UI components
        ├── datasets.js                  # Interactive Dataset Management Workspace
        ├── timeline.js                  # Experiment Timeline
        ├── graph.js                     # Knowledge Graph Visualizer
        ├── scientist.js                 # AI Scientist Chat & EVOI Planner
        ├── director.js                  # Director FSM Dashboard
        ├── campaigns.js                 # Campaign Manager
        ├── evidence.js                  # Evidence Browser
        ├── contradictions.js            # Contradiction Explorer
        ├── reports.py                   # Report Viewer
        ├── comparison.js                # Experiment Comparison Matrix
        ├── compute.js                   # Compute Usage Dashboard
        ├── roadmap.js                   # Research Roadmap
        ├── artifacts.js                 # Artifact Inspector
        ├── progress.js                  # Live Progress Monitoring
        ├── search.js                    # Global Search View
        └── shortcuts_modal.js           # Keyboard Shortcuts Help View
```

---

## 3. Observable State Store Pattern (`src/athena/workspace/static/js/store.js`)

```javascript
export class WorkspaceStore {
  constructor() {
    this.activeModule = 'datasets';
    this.activeDatasetId = localStorage.getItem('athena_active_dataset_id') || null;
    this.datasetsList = [];
    this.records = [];
    this.directorStatus = { state: 'IDLE', pending_approvals_count: 0 };
    this.listeners = new Set();
  }

  setActiveDataset(datasetId) {
    this.activeDatasetId = datasetId;
    if (datasetId) localStorage.setItem('athena_active_dataset_id', datasetId);
    else localStorage.removeItem('athena_active_dataset_id');
    this.notify();
  }

  setState(partialState) {
    Object.assign(this, partialState);
    this.notify();
  }

  subscribe(callback) {
    this.listeners.add(callback);
    return () => this.listeners.delete(callback);
  }

  notify() {
    for (const listener of this.listeners) listener(this);
  }
}

export const store = new WorkspaceStore();
```

---

## 4. URL Hash Router (`src/athena/workspace/static/js/router.js`)

Maps URL hash `#/datasets` or `#/timeline` to `store.activeModule`:
```javascript
export class WorkspaceRouter {
  init() {
    window.addEventListener('hashchange', () => this.handleRoute());
    this.handleRoute();
  }

  handleRoute() {
    const hash = window.location.hash || '#/datasets';
    const moduleName = hash.replace('#/', '').split('?')[0];

    document.querySelectorAll('.nav-item').forEach(item => {
      if (item.getAttribute('data-module') === moduleName) item.classList.add('active');
      else item.classList.remove('active');
    });

    store.setState({ activeModule: moduleName });
  }

  navigate(moduleName) {
    window.location.hash = `#/${moduleName}`;
  }
}
```

---

## 5. Keyboard Shortcuts & Command Palette (`src/athena/workspace/static/js/shortcuts.js`)

- **`Ctrl+K`**: Opens global search command palette modal.
- **`ESC`**: Closes all active modals.
- **`g a`**: Navigates to Dataset Management Workspace (`#/datasets`).
- **`g e`**: Navigates to Experiment Timeline (`#/timeline`).
- **`g d`**: Navigates to Director Dashboard (`#/director`).
- **`?`**: Opens Keyboard Shortcuts help modal.

---

## 6. Sequence Diagram: SPA Route & View Render Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant User as Researcher
    participant Router as WorkspaceRouter (router.js)
    participant Store as WorkspaceStore (store.js)
    participant App as WorkspaceApp (app.js)
    participant Comp as DatasetsComponent (datasets.js)
    participant API as FastAPI REST Server

    User->>Router: Click Nav Link (#/datasets) or Press "g a"
    Router->>Store: setState({ activeModule: "datasets" })
    Store->>App: notify(state)
    App->>Comp: renderDatasetsView(container, store)
    Comp->>API: GET /api/v1/datasets & GET /api/v1/datasets/health
    API-->>Comp: Datasets JSON & Health Summary JSON
    Comp->>Comp: Render Cards, Filter Controls, Inspector Panel
```

---

## 7. Knowledge Check (10 Questions)

1. Why does ATHENA build its SPA UI using Vanilla ES Modules instead of React or Vue?
2. What pattern does `WorkspaceStore` use to notify components of state changes?
3. How is the active route mapped from the URL bar?
4. What key combination opens the Command Palette?
5. How is the active dataset selection persisted across page refreshes?
6. Which file contains the main SPA HTML shell?
7. Name 5 interactive UI components in `static/js/components/`.
8. What keyboard sequence navigates to the Dataset Workspace?
9. How are dark theme glassmorphism cards styled?
10. Which static file bootstraps the JavaScript application?

---

## 8. Practical Exercises

### Exercise 18.1: Test UI Static Asset Routes
Run `python -m pytest tests/unit/test_workspace_ui.py` to verify all static assets (`index.html`, `app.js`, `store.js`, `shortcuts.js`, `datasets.js`) serve correctly.
