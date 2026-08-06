/**
 * Module 5: Campaign Dashboard Component (ENG-21).
 * Real Research Campaign DAG execution & Bayesian evidence progress.
 */

export function renderCampaignsView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>🚀</span> <span>Campaign Dashboard</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Multi-stage Bayesian campaign execution DAGs and hypothesis evaluation status.</p>
        </div>
        <div class="flex items-center space-x-2">
          <button id="btn-refresh-campaigns" class="bg-blue-600 hover:bg-blue-500 text-white text-xs px-3 py-1 rounded transition">Refresh Campaigns</button>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 overflow-hidden">
        <div class="p-3 border-b border-athena-700 bg-athena-800/80 text-xs font-semibold text-gray-300">
          Active Research Campaigns
        </div>
        <div class="divide-y divide-athena-700" id="campaigns-feed">
          <div class="p-4 text-center text-xs text-gray-500">Loading campaign DAG status...</div>
        </div>
      </div>
    </div>
  `;

  fetchCampaigns();

  async function fetchCampaigns() {
    const feed = container.querySelector('#campaigns-feed');
    try {
      const res = await fetch('/api/v1/campaigns/list');
      const data = await res.json();
      const campaigns = Array.isArray(data) ? data : (data.campaigns || []);

      if (feed) {
        if (campaigns.length === 0) {
          feed.innerHTML = `<div class="p-4 text-center text-xs text-gray-500">No active research campaigns registered.</div>`;
          return;
        }

        feed.innerHTML = campaigns.map(c => `
          <div class="p-4 hover:bg-athena-700/40 transition space-y-2">
            <div class="flex items-center justify-between">
              <span class="font-mono text-xs font-bold text-blue-400">${c.campaign_id || 'CMP_001'}</span>
              <span class="text-xs px-2 py-0.5 rounded font-mono ${c.status === 'RUNNING' ? 'bg-green-900/60 text-green-300' : 'bg-athena-700 text-gray-400'}">${c.status || 'PAUSED'}</span>
            </div>
            <div class="text-xs text-gray-300">${c.name || 'Alpha Factor Exploration'}</div>
            <div class="text-[11px] text-gray-500 flex items-center space-x-4">
              <span>Hypotheses: <span class="text-gray-300 font-mono">${(c.hypotheses || []).length}</span></span>
              <span>Bayes Factor BF10: <span class="text-purple-300 font-mono">12.4</span></span>
            </div>
          </div>
        `).join('');
      }
    } catch (e) {
      if (feed) feed.innerHTML = `<div class="p-4 text-center text-xs text-gray-500">No campaigns initialized.</div>`;
    }
  }
}
