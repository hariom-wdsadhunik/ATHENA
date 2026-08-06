/**
 * Client Workspace State Store (ENG-21).
 * Single source of truth for UI state, catalog data, director state, and live events.
 */

export class WorkspaceStore {
  constructor() {
    this.activeModule = 'timeline';
    this.records = [];
    this.findings = [];
    this.contradictions = [];
    this.roadmap = null;
    this.directorStatus = { state: 'IDLE', pending_approvals_count: 0 };
    this.activeDatasetId = localStorage.getItem('athena_active_dataset_id') || null;
    this.datasetsList = [];
    this.listeners = new Set();
  }

  setActiveDataset(datasetId) {
    this.activeDatasetId = datasetId;
    if (datasetId) {
      localStorage.setItem('athena_active_dataset_id', datasetId);
    } else {
      localStorage.removeItem('athena_active_dataset_id');
    }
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
    for (const listener of this.listeners) {
      listener(this);
    }
  }
}

export const store = new WorkspaceStore();
