/**
 * REST API Client for ATHENA Interactive Research Workspace (ENG-16 / ENG-29 / Task 21.8)
 */
class AthenaApiClient {
    constructor(baseUrl = '') {
        this.baseUrl = baseUrl;
    }

    async getCatalogRecords(params = {}) {
        const query = new URLSearchParams(params).toString();
        const res = await fetch(`${this.baseUrl}/api/v1/catalog/records?${query}`);
        if (!res.ok) throw new Error(`Catalog request failed: ${res.statusText}`);
        return await res.json();
    }

    async getExperimentRecord(id) {
        const res = await fetch(`${this.baseUrl}/api/v1/catalog/records/${encodeURIComponent(id)}`);
        if (!res.ok) throw new Error(`Experiment ${id} not found.`);
        return await res.json();
    }

    async compareExperiments(ids) {
        const res = await fetch(`${this.baseUrl}/api/v1/catalog/compare`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ experiment_ids: ids }),
        });
        if (!res.ok) throw new Error(`Comparison request failed.`);
        return await res.json();
    }

    async getParetoFrontier(metricX = 'max_drawdown', metricY = 'sharpe_ratio') {
        const res = await fetch(`${this.baseUrl}/api/v1/catalog/pareto?metric_x=${metricX}&metric_y=${metricY}`);
        if (!res.ok) throw new Error(`Pareto request failed.`);
        return await res.json();
    }

    async getDuplicates() {
        const res = await fetch(`${this.baseUrl}/api/v1/catalog/duplicates`);
        if (!res.ok) throw new Error(`Duplicates request failed.`);
        return await res.json();
    }

    async getTimeline() {
        const res = await fetch(`${this.baseUrl}/api/v1/catalog/timeline`);
        if (!res.ok) throw new Error(`Timeline request failed.`);
        return await res.json();
    }

    async getLeaderboard(limit = 50) {
        const res = await fetch(`${this.baseUrl}/api/v1/intelligence/leaderboard?limit=${limit}`);
        if (!res.ok) throw new Error(`Leaderboard request failed.`);
        return await res.json();
    }

    async getHypotheses() {
        const res = await fetch(`${this.baseUrl}/api/v1/intelligence/hypotheses`);
        if (!res.ok) throw new Error(`Hypotheses request failed.`);
        return await res.json();
    }

    async getFeatureImportance(id) {
        const res = await fetch(`${this.baseUrl}/api/v1/intelligence/importance/${encodeURIComponent(id)}`);
        if (!res.ok) throw new Error(`Feature importance request failed.`);
        return await res.json();
    }

    async getSensitivity(id) {
        const res = await fetch(`${this.baseUrl}/api/v1/intelligence/sensitivity/${encodeURIComponent(id)}`);
        if (!res.ok) throw new Error(`Sensitivity request failed.`);
        return await res.json();
    }

    async getRobustness(id) {
        const res = await fetch(`${this.baseUrl}/api/v1/intelligence/robustness/${encodeURIComponent(id)}`);
        if (!res.ok) throw new Error(`Robustness request failed.`);
        return await res.json();
    }

    async getArtifacts(id) {
        const res = await fetch(`${this.baseUrl}/api/v1/storage/artifacts/${encodeURIComponent(id)}`);
        if (!res.ok) throw new Error(`Artifacts request failed.`);
        return await res.json();
    }

    async verifyReproducibility(id) {
        const res = await fetch(`${this.baseUrl}/api/v1/storage/verify/${encodeURIComponent(id)}`, { method: 'POST' });
        if (!res.ok) throw new Error(`Verification failed.`);
        return await res.json();
    }

    /* ── Task 21.8 Scientist Workspace API Methods ────────────────── */

    async getScientistSettings() {
        const res = await fetch(`${this.baseUrl}/api/v1/scientist/settings`);
        if (!res.ok) throw new Error(`Failed to fetch Scientist settings.`);
        return await res.json();
    }

    async getScientistEvidence(payload) {
        const res = await fetch(`${this.baseUrl}/api/v1/scientist/evidence`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        if (!res.ok) throw new Error(`Failed to build evidence bundle.`);
        return await res.json();
    }

    async executeScientistReasoning(payload) {
        const res = await fetch(`${this.baseUrl}/api/v1/scientist/reason`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        if (!res.ok) throw new Error(`Failed to execute scientist reasoning.`);
        return await res.json();
    }

    async getPendingProposals() {
        const res = await fetch(`${this.baseUrl}/api/v1/director/proposals/pending`);
        if (!res.ok) throw new Error(`Failed to list pending proposals.`);
        return await res.json();
    }

    async approveProposal(proposalId, approverId = null) {
        const res = await fetch(`${this.baseUrl}/api/v1/director/proposals/approve`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ proposal_id: proposalId, approver_id: approverId }),
        });
        if (!res.ok) throw new Error(`Failed to approve proposal.`);
        return await res.json();
    }

    async rejectProposal(proposalId, reason, approverId = null) {
        const res = await fetch(`${this.baseUrl}/api/v1/director/proposals/reject`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ proposal_id: proposalId, reason: reason, approver_id: approverId }),
        });
        if (!res.ok) throw new Error(`Failed to reject proposal.`);
        return await res.json();
    }

    async cancelProposal(proposalId, reason = 'Cancelled via Workspace') {
        const res = await fetch(`${this.baseUrl}/api/v1/director/proposals/cancel`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ proposal_id: proposalId, reason: reason }),
        });
        if (!res.ok) throw new Error(`Failed to cancel proposal.`);
        return await res.json();
    }

    async dispatchProposal(proposalId) {
        const res = await fetch(`${this.baseUrl}/api/v1/director/proposals/dispatch`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ proposal_id: proposalId }),
        });
        if (!res.ok) throw new Error(`Failed to dispatch proposal.`);
        return await res.json();
    }
}

export const apiClient = new AthenaApiClient();
if (typeof window !== 'undefined') {
    window.apiClient = apiClient;
}

export const api = {
    get: async (url) => {
        const res = await fetch(url);
        if (!res.ok) {
            const err = new Error(`HTTP ${res.status}: ${res.statusText}`);
            try {
                err.data = await res.json();
            } catch (_) {}
            throw err;
        }
        return await res.json();
    },
    post: async (url, body) => {
        const res = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
        if (!res.ok) {
            const err = new Error(`HTTP ${res.status}: ${res.statusText}`);
            try {
                err.data = await res.json();
            } catch (_) {}
            throw err;
        }
        return await res.json();
    },
};

export { AthenaApiClient };
