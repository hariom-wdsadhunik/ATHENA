/**
 * ATHENA Interactive Research Workspace Application Bootstrapper (ENG-21).
 */

import { store } from './store.js';
import { wsClient } from './ws.js';
import { router } from './router.js';
import { shortcutManager } from './shortcuts.js';

import { renderDashboardView } from './components/dashboard.js';
import { renderDatasetsView } from './components/datasets.js?v=2.0.1';
import { renderResearchView } from './components/research.js';
import { renderTimelineView } from './components/timeline.js';
import { renderGraphView } from './components/graph.js';
import { renderScientistView } from './components/scientist.js';
import { renderDirectorView } from './components/director.js';
import { renderCampaignsView } from './components/campaigns.js?v=2.0.1';
import { renderEvidenceView } from './components/evidence.js';
import { renderContradictionsView } from './components/contradictions.js';
import { renderReportsView } from './components/reports.js';
import { renderComparisonView } from './components/comparison.js';
import { renderComputeView } from './components/compute.js';
import { renderRoadmapView } from './components/roadmap.js';
import { renderArtifactsView } from './components/artifacts.js';
import { renderProgressView } from './components/progress.js';
import { renderSearchView } from './components/search.js';
import { renderShortcutsView } from './components/shortcuts_modal.js';
import { renderExperimentsView } from './components/experiments.js';

class WorkspaceApp {
  constructor() {
    this.currentModule = null;
  }

  init() {
    wsClient.connect();
    shortcutManager.init();
    router.init();

    store.subscribe((state) => {
      if (state.activeModule !== this.currentModule) {
        this.renderModule(state.activeModule);
      }
    });
    this.renderModule(store.activeModule);
  }

  renderModule(moduleName) {
    const container = document.getElementById('app-content');
    if (!container) return;
    this.currentModule = moduleName;

    switch (moduleName) {
      case 'dashboard':
        renderDashboardView(container, store);
        break;
      case 'research':
        renderResearchView(container, store);
        break;
      case 'experiments':
        renderExperimentsView(container, store);
        break;
      case 'campaigns':
        renderCampaignsView(container, store);
        break;
      case 'datasets':
        renderDatasetsView(container, store);
        break;
      case 'timeline':
        renderTimelineView(container, store);
        break;
      case 'graph':
        renderGraphView(container, store);
        break;
      case 'scientist':
        renderScientistView(container, store);
        break;
      case 'director':
        renderDirectorView(container, store);
        break;
      case 'campaigns':
        renderCampaignsView(container, store);
        break;
      case 'evidence':
        renderEvidenceView(container, store);
        break;
      case 'contradictions':
        renderContradictionsView(container, store);
        break;
      case 'reports':
        renderReportsView(container, store);
        break;
      case 'comparison':
        renderComparisonView(container, store);
        break;
      case 'compute':
        renderComputeView(container, store);
        break;
      case 'roadmap':
        renderRoadmapView(container, store);
        break;
      case 'artifacts':
        renderArtifactsView(container, store);
        break;
      case 'progress':
        renderProgressView(container, store);
        break;
      case 'search':
        renderSearchView(container, store);
        break;
      case 'shortcuts':
        renderShortcutsView(container, store);
        break;
      default:
        renderDashboardView(container, store);
        break;
    }
  }
}

const app = new WorkspaceApp();
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => app.init());
} else {
  app.init();
}
