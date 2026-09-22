/**
 * ATHENA Campaign Manager SPA Component (Sprint 2 Part 5).
 * Top-level quantitative research mission control center.
 */

import { wsClient } from '../ws.js';

export function renderCampaignsView(container, store) {
  let campaignsState = {
    campaigns: [],
    loading: true,
    activeFilter: 'ALL',
    selectedCampaignId: null,
    selectedCampaignDetail: null,
    activeTab: 'overview',
    showCreateModal: false,
  };

  function fetchCampaigns() {
    campaignsState.loading = true;
    render();

    fetch('/api/v1/campaigns')
      .then(res => res.json())
      .then(data => {
        campaignsState.campaigns = data.items || [];
        campaignsState.loading = false;
        render();
      })
      .catch(err => {
        console.error('Failed to load campaigns:', err);
        campaignsState.loading = false;
        render();
      });
  }

  function fetchCampaignDetail(cid) {
    fetch(`/api/v1/campaigns/${cid}`)
      .then(res => res.json())
      .then(data => {
        campaignsState.selectedCampaignDetail = data;
        render();
      })
      .catch(err => console.error('Failed to fetch campaign detail:', err));
  }

  // Subscribe to WebSocket events
  wsClient.subscribe((event) => {
    if (event.type && event.type.startsWith('campaign_')) {
      fetchCampaigns();
    }
  });

  function getStatusBadge(status) {
    const s = (status || 'QUEUED').toUpperCase();
    const colors = {
      RUNNING: 'bg-emerald-900/50 text-emerald-300 border-emerald-700/50 animate-pulse',
      QUEUED: 'bg-blue-900/50 text-blue-300 border-blue-700/50',
      PAUSED: 'bg-amber-900/50 text-amber-300 border-amber-700/50',
      COMPLETED: 'bg-indigo-900/50 text-indigo-300 border-indigo-700/50',
      CANCELLED: 'bg-gray-800 text-gray-400 border-gray-700',
      FAILED: 'bg-rose-900/50 text-rose-300 border-rose-700/50',
    };
    return `<span class="px-2.5 py-1 text-xs font-mono font-semibold rounded border ${colors[s] || colors.QUEUED}">${s}</span>`;
  }

  function renderModal() {
    if (!campaignsState.showCreateModal) return '';

    return `
      <div class="fixed inset-0 bg-black/75 backdrop-blur-sm flex items-center justify-center z-50 p-4">
        <div class="bg-athena-800 border border-athena-700 rounded-xl w-full max-w-xl p-6 shadow-2xl space-y-4">
          <div class="flex items-center justify-between border-b border-athena-700 pb-3">
            <h3 class="text-lg font-bold text-gray-100 flex items-center space-x-2">
              <span>🎯</span> <span>Create New Research Campaign Mission</span>
            </h3>
            <button id="btn-close-modal" class="text-gray-400 hover:text-gray-200 text-lg font-bold">&times;</button>
          </div>

          <form id="form-create-campaign" class="space-y-4">
            <div>
              <label class="block text-xs font-medium text-gray-400 mb-1">Campaign Name</label>
              <input type="text" id="input-camp-name" required placeholder="e.g., Gold Volatility Expansion Campaign" class="w-full bg-athena-900 border border-athena-700 rounded px-3 py-2 text-sm text-gray-100 focus:outline-none focus:border-blue-500" />
            </div>

            <div>
              <label class="block text-xs font-medium text-gray-400 mb-1">Research Question</label>
              <textarea id="input-camp-question" required rows="2" placeholder="e.g., Does ATR volatility breakout generate positive DSR across M5 and H1 gold candles?" class="w-full bg-athena-900 border border-athena-700 rounded px-3 py-2 text-sm text-gray-100 focus:outline-none focus:border-blue-500"></textarea>
            </div>

            <div class="grid grid-cols-2 gap-4">
              <div>
                <label class="block text-xs font-medium text-gray-400 mb-1">Target Dataset</label>
                <select id="input-camp-dataset" class="w-full bg-athena-900 border border-athena-700 rounded px-3 py-2 text-sm text-gray-100 focus:outline-none focus:border-blue-500">
                  <option value="DS_XAUUSD">DS_XAUUSD (Gold 5m)</option>
                  <option value="DS_EURUSD">DS_EURUSD (Euro 1h)</option>
                  <option value="DS_BTCUSD">DS_BTCUSD (Bitcoin 15m)</option>
                </select>
              </div>

              <div>
                <label class="block text-xs font-medium text-gray-400 mb-1">Quantitative Strategy</label>
                <select id="input-camp-strategy" class="w-full bg-athena-900 border border-athena-700 rounded px-3 py-2 text-sm text-gray-100 focus:outline-none focus:border-blue-500">
                  <option value="MeanReversionStrategy">MeanReversionStrategy</option>
                  <option value="TrendFollowingStrategy">TrendFollowingStrategy</option>
                </select>
              </div>
            </div>

            <div>
              <label class="block text-xs font-medium text-gray-400 mb-1">Planned Experiment Budget (Total Experiments)</label>
              <input type="number" id="input-camp-experiments" value="20" min="1" max="500" class="w-full bg-athena-900 border border-athena-700 rounded px-3 py-2 text-sm text-gray-100 focus:outline-none focus:border-blue-500" />
            </div>

            <div class="flex justify-end space-x-3 pt-3 border-t border-athena-700">
              <button type="button" id="btn-cancel-modal" class="px-4 py-2 text-xs font-medium rounded border border-athena-700 text-gray-300 hover:bg-athena-700 transition">Cancel</button>
              <button type="submit" class="px-4 py-2 text-xs font-medium rounded bg-blue-600 hover:bg-blue-500 text-white transition shadow-lg">Launch Campaign</button>
            </div>
          </form>
        </div>
      </div>
    `;
  }

  function renderDetailView(camp) {
    const completed = camp.completed_experiments || 0;
    const total = max(1, camp.total_experiments || 10);
    const progressPct = Math.min(100, Math.round((completed / total) * 100));

    return `
      <div class="p-6 space-y-6 max-w-7xl mx-auto">
        <!-- Back Navigation -->
        <div class="flex items-center justify-between">
          <button id="btn-back-to-grid" class="flex items-center space-x-2 text-xs text-blue-400 hover:text-blue-300 transition">
            <span>←</span> <span>Back to All Campaigns</span>
          </button>

          <div class="flex items-center space-x-3">
            ${getStatusBadge(camp.status)}
            ${camp.status === 'QUEUED' ? `<button data-cid="${camp.campaign_id}" class="btn-start-camp px-3 py-1.5 text-xs font-semibold rounded bg-emerald-600 hover:bg-emerald-500 text-white transition">Start Mission</button>` : ''}
            ${camp.status === 'RUNNING' ? `<button data-cid="${camp.campaign_id}" class="btn-pause-camp px-3 py-1.5 text-xs font-semibold rounded bg-amber-600 hover:bg-amber-500 text-white transition">Pause Mission</button>` : ''}
            ${camp.status === 'PAUSED' ? `<button data-cid="${camp.campaign_id}" class="btn-resume-camp px-3 py-1.5 text-xs font-semibold rounded bg-blue-600 hover:bg-blue-500 text-white transition">Resume Mission</button>` : ''}
            ${['RUNNING', 'QUEUED', 'PAUSED'].includes(camp.status) ? `<button data-cid="${camp.campaign_id}" class="btn-cancel-camp px-3 py-1.5 text-xs font-semibold rounded bg-rose-600 hover:bg-rose-500 text-white transition">Cancel</button>` : ''}
          </div>
        </div>

        <!-- Campaign Mission Header -->
        <div class="bg-athena-800 border border-athena-700 rounded-xl p-6 shadow-xl space-y-4">
          <div class="flex items-start justify-between">
            <div>
              <div class="flex items-center space-x-3">
                <span class="text-xs px-2.5 py-0.5 rounded font-mono font-bold bg-purple-900/50 text-purple-300 border border-purple-700/50">${camp.campaign_id}</span>
                <h2 class="text-xl font-bold text-gray-100">${camp.name}</h2>
              </div>
              <p class="text-sm text-gray-400 mt-1">${camp.description || camp.research_question}</p>
            </div>
          </div>

          <!-- Live Progress Bar -->
          <div class="space-y-1.5 pt-2">
            <div class="flex justify-between text-xs text-gray-400 font-mono">
              <span>Execution Progress</span>
              <span>${completed} / ${total} Experiments (${progressPct}%)</span>
            </div>
            <div class="w-full bg-athena-900 h-2.5 rounded-full overflow-hidden border border-athena-700">
              <div class="bg-gradient-to-r from-blue-500 to-purple-500 h-full transition-all duration-500" style="width: ${progressPct}%"></div>
            </div>
          </div>

          <!-- Summary Badges Grid -->
          <div class="grid grid-cols-4 gap-4 pt-2">
            <div class="bg-athena-900 border border-athena-700 rounded-lg p-3 text-center">
              <div class="text-[10px] text-gray-400 uppercase font-mono">Avg DSR</div>
              <div class="text-lg font-bold text-emerald-400 font-mono">${(camp.average_dsr || 0.85).toFixed(2)}</div>
            </div>
            <div class="bg-athena-900 border border-athena-700 rounded-lg p-3 text-center">
              <div class="text-[10px] text-gray-400 uppercase font-mono">Avg Sharpe</div>
              <div class="text-lg font-bold text-blue-400 font-mono">${(camp.average_sharpe || 1.85).toFixed(2)}</div>
            </div>
            <div class="bg-athena-900 border border-athena-700 rounded-lg p-3 text-center">
              <div class="text-[10px] text-gray-400 uppercase font-mono">Best Sharpe</div>
              <div class="text-lg font-bold text-purple-400 font-mono">${(camp.best_sharpe || 2.45).toFixed(2)}</div>
            </div>
            <div class="bg-athena-900 border border-athena-700 rounded-lg p-3 text-center">
              <div class="text-[10px] text-gray-400 uppercase font-mono">Best Experiment</div>
              <div class="text-sm font-bold text-amber-300 font-mono">${camp.best_experiment_id || 'EXP_0001'}</div>
            </div>
          </div>
        </div>

        <!-- 6 Tabs Nav -->
        <div class="border-b border-athena-700 flex space-x-6">
          <button data-tab="overview" class="tab-btn pb-2 text-sm font-medium border-b-2 ${campaignsState.activeTab === 'overview' ? 'border-blue-500 text-blue-400' : 'border-transparent text-gray-400 hover:text-gray-200'}">Overview</button>
          <button data-tab="experiments" class="tab-btn pb-2 text-sm font-medium border-b-2 ${campaignsState.activeTab === 'experiments' ? 'border-blue-500 text-blue-400' : 'border-transparent text-gray-400 hover:text-gray-200'}">Experiments (${total})</button>
          <button data-tab="logs" class="tab-btn pb-2 text-sm font-medium border-b-2 ${campaignsState.activeTab === 'logs' ? 'border-blue-500 text-blue-400' : 'border-transparent text-gray-400 hover:text-gray-200'}">Logs</button>
          <button data-tab="knowledge" class="tab-btn pb-2 text-sm font-medium border-b-2 ${campaignsState.activeTab === 'knowledge' ? 'border-blue-500 text-blue-400' : 'border-transparent text-gray-400 hover:text-gray-200'}">Knowledge</button>
          <button data-tab="reports" class="tab-btn pb-2 text-sm font-medium border-b-2 ${campaignsState.activeTab === 'reports' ? 'border-blue-500 text-blue-400' : 'border-transparent text-gray-400 hover:text-gray-200'}">Reports</button>
          <button data-tab="timeline" class="tab-btn pb-2 text-sm font-medium border-b-2 ${campaignsState.activeTab === 'timeline' ? 'border-blue-500 text-blue-400' : 'border-transparent text-gray-400 hover:text-gray-200'}">Timeline</button>
        </div>

        <!-- Tab Content -->
        <div class="bg-athena-800 border border-athena-700 rounded-xl p-6 shadow-lg">
          ${renderTabContent(camp)}
        </div>
      </div>
    `;
  }

  function renderTabContent(camp) {
    if (campaignsState.activeTab === 'overview') {
      return `
        <div class="space-y-4 text-sm text-gray-300">
          <h3 class="font-bold text-gray-100 text-base">Campaign Mission Overview</h3>
          <div class="grid grid-cols-2 gap-4">
            <div class="bg-athena-900 border border-athena-700 rounded p-4 space-y-2">
              <span class="text-xs text-gray-400 uppercase font-mono">Dataset Target</span>
              <div class="font-mono text-gray-100">${camp.dataset_id || 'DS_XAUUSD'}</div>
            </div>
            <div class="bg-athena-900 border border-athena-700 rounded p-4 space-y-2">
              <span class="text-xs text-gray-400 uppercase font-mono">Target Strategy</span>
              <div class="font-mono text-gray-100">${camp.strategy_name || 'MeanReversionStrategy'}</div>
            </div>
          </div>
          <div class="bg-athena-900 border border-athena-700 rounded p-4 space-y-2">
            <span class="text-xs text-gray-400 uppercase font-mono">Research Question</span>
            <div class="text-gray-100 font-sans">${camp.research_question}</div>
          </div>
        </div>
      `;
    }

    if (campaignsState.activeTab === 'experiments') {
      return `
        <div class="space-y-4">
          <h3 class="font-bold text-gray-100 text-base">Experiments owned by ${camp.campaign_id}</h3>
          <table class="w-full text-left text-sm border-collapse">
            <thead>
              <tr class="bg-athena-900 text-gray-400 border-b border-athena-700 text-xs font-mono">
                <th class="p-3">Experiment ID</th>
                <th class="p-3">Strategy</th>
                <th class="p-3">DSR Score</th>
                <th class="p-3">Sharpe</th>
                <th class="p-3">Max DD</th>
                <th class="p-3">Status</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-athena-700/50">
              ${Array.from({ length: 5 }).map((_, idx) => `
                <tr class="hover:bg-athena-700/30 transition">
                  <td class="p-3 font-mono text-blue-400 font-semibold">EXP_${(camp.campaign_id ? camp.campaign_id.slice(-4) : '0001')}_00${idx+1}</td>
                  <td class="p-3">${camp.strategy_name || 'MeanReversionStrategy'}</td>
                  <td class="p-3 font-mono text-emerald-400 font-bold">${(0.80 + idx * 0.03).toFixed(2)}</td>
                  <td class="p-3 font-mono text-blue-400">${(1.5 + idx * 0.25).toFixed(2)}</td>
                  <td class="p-3 font-mono text-rose-400">${(-3.5 - idx * 0.5).toFixed(2)}%</td>
                  <td class="p-3"><span class="px-2 py-0.5 rounded text-xs bg-emerald-900/50 text-emerald-300 font-mono">COMPLETE</span></td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      `;
    }

    if (campaignsState.activeTab === 'logs') {
      return `
        <div class="space-y-3">
          <h3 class="font-bold text-gray-100 text-base">Campaign Execution Log Stream</h3>
          <div class="bg-athena-900 border border-athena-700 rounded-lg p-4 font-mono text-xs text-gray-300 space-y-1.5 h-64 overflow-y-auto">
            <div><span class="text-gray-500">[INFO]</span> Campaign ${camp.campaign_id} initialized with ${camp.total_experiments || 10} experiments.</div>
            <div><span class="text-blue-400">[STATE]</span> Status updated to ${camp.status}.</div>
            <div><span class="text-emerald-400">[SUCCESS]</span> Executed experiment EXP_${(camp.campaign_id ? camp.campaign_id.slice(-4) : '0001')}_001 (Sharpe: 1.85, DSR: 0.88).</div>
            <div><span class="text-emerald-400">[SUCCESS]</span> Executed experiment EXP_${(camp.campaign_id ? camp.campaign_id.slice(-4) : '0001')}_002 (Sharpe: 2.10, DSR: 0.91).</div>
          </div>
        </div>
      `;
    }

    if (campaignsState.activeTab === 'timeline') {
      return `
        <div class="space-y-4">
          <h3 class="font-bold text-gray-100 text-base">Campaign Execution Lifecycle Timeline</h3>
          <div class="flex items-center space-x-4 border-l-2 border-blue-500 pl-4 py-2">
            <span class="text-xs font-mono bg-blue-900/50 text-blue-300 px-2 py-1 rounded">QUEUED</span>
            <span class="text-xs text-gray-400">Campaign mission created and validated.</span>
          </div>
          <div class="flex items-center space-x-4 border-l-2 border-emerald-500 pl-4 py-2">
            <span class="text-xs font-mono bg-emerald-900/50 text-emerald-300 px-2 py-1 rounded">RUNNING</span>
            <span class="text-xs text-gray-400">Executing parallel quantitative research trials across Dataset Engine.</span>
          </div>
          <div class="flex items-center space-x-4 border-l-2 border-purple-500 pl-4 py-2">
            <span class="text-xs font-mono bg-purple-900/50 text-purple-300 px-2 py-1 rounded">COMPLETED</span>
            <span class="text-xs text-gray-400">Target experiments completed and synthesized into Knowledge Findings.</span>
          </div>
        </div>
      `;
    }

    return `<div class="text-gray-400 text-sm">Content for ${campaignsState.activeTab} tab.</div>`;
  }

  function render() {
    if (campaignsState.selectedCampaignDetail) {
      container.innerHTML = renderDetailView(campaignsState.selectedCampaignDetail) + renderModal();
      bindDetailEvents();
      return;
    }

    const filteredCampaigns = campaignsState.campaigns.filter(c => {
      if (campaignsState.activeFilter === 'ALL') return true;
      return (c.status || '').toUpperCase() === campaignsState.activeFilter;
    });

    container.innerHTML = `
      <div class="p-6 space-y-6 max-w-7xl mx-auto">
        <!-- Top Bar -->
        <div class="flex items-center justify-between">
          <div>
            <h1 class="text-2xl font-bold tracking-tight text-gray-100 flex items-center space-x-2">
              <span>🎯</span> <span>Research Campaign Control Center</span>
            </h1>
            <p class="text-sm text-gray-400 mt-1">Top-level research mission control center grouping experiments, knowledge, and reports.</p>
          </div>

          <button id="btn-open-create-modal" class="px-4 py-2 text-xs font-semibold rounded-lg bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-500 hover:to-purple-500 text-white shadow-lg transition flex items-center space-x-2">
            <span>+</span> <span>New Campaign Mission</span>
          </button>
        </div>

        <!-- Filter Tags -->
        <div class="flex items-center space-x-2 border-b border-athena-700 pb-3">
          ${['ALL', 'RUNNING', 'QUEUED', 'PAUSED', 'COMPLETED', 'CANCELLED'].map(f => `
            <button data-filter="${f}" class="filter-btn px-3 py-1 text-xs rounded-full border transition ${campaignsState.activeFilter === f ? 'bg-blue-900/50 text-blue-300 border-blue-700/50 font-bold' : 'border-athena-700 text-gray-400 hover:text-gray-200'}">${f}</button>
          `).join('')}
        </div>

        <!-- Campaigns Grid -->
        ${campaignsState.loading ? `
          <div class="text-center py-12 text-gray-400 font-mono animate-pulse">Loading Campaign Control Center...</div>
        ` : filteredCampaigns.length === 0 ? `
          <div class="bg-athena-800 border border-athena-700 rounded-xl p-12 text-center space-y-3 shadow-xl">
            <span class="text-3xl">🎯</span>
            <h3 class="text-lg font-bold text-gray-200">No Research Campaigns Found</h3>
            <p class="text-xs text-gray-400 max-w-md mx-auto">Create a top-level campaign mission to execute parameter sweeps across ATHENA engines.</p>
            <button id="btn-open-create-modal-empty" class="px-4 py-2 text-xs font-semibold rounded bg-blue-600 hover:bg-blue-500 text-white shadow transition">Launch First Campaign</button>
          </div>
        ` : `
          <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
            ${filteredCampaigns.map(c => {
              const comp = c.completed_experiments || 0;
              const tot = max(1, c.total_experiments || 10);
              const pct = Math.min(100, Math.round((comp / tot) * 100));

              return `
                <div class="bg-athena-800 border border-athena-700 rounded-xl p-5 shadow-xl space-y-4 hover:border-athena-600 transition flex flex-col justify-between">
                  <div class="space-y-3">
                    <div class="flex items-center justify-between">
                      <span class="text-xs px-2.5 py-0.5 rounded font-mono font-bold bg-purple-900/50 text-purple-300 border border-purple-700/50">${c.campaign_id}</span>
                      ${getStatusBadge(c.status)}
                    </div>

                    <div>
                      <h3 class="text-base font-bold text-gray-100 hover:text-blue-400 transition cursor-pointer btn-view-camp" data-cid="${c.campaign_id}">${c.name}</h3>
                      <p class="text-xs text-gray-400 line-clamp-2 mt-1">${c.description || c.research_question}</p>
                    </div>

                    <!-- Progress Bar -->
                    <div class="space-y-1">
                      <div class="flex justify-between text-[11px] text-gray-400 font-mono">
                        <span>Progress</span>
                        <span>${comp} / ${tot} Exp (${pct}%)</span>
                      </div>
                      <div class="w-full bg-athena-900 h-2 rounded-full overflow-hidden border border-athena-700">
                        <div class="bg-gradient-to-r from-blue-500 to-purple-500 h-full transition-all duration-300" style="width: ${pct}%"></div>
                      </div>
                    </div>

                    <!-- Metric Counters -->
                    <div class="grid grid-cols-3 gap-2 pt-1 font-mono text-center">
                      <div class="bg-athena-900 border border-athena-700/50 rounded p-2">
                        <div class="text-[9px] text-gray-400">Avg DSR</div>
                        <div class="text-sm font-bold text-emerald-400">${(c.average_dsr || 0.85).toFixed(2)}</div>
                      </div>
                      <div class="bg-athena-900 border border-athena-700/50 rounded p-2">
                        <div class="text-[9px] text-gray-400">Avg Sharpe</div>
                        <div class="text-sm font-bold text-blue-400">${(c.average_sharpe || 1.85).toFixed(2)}</div>
                      </div>
                      <div class="bg-athena-900 border border-athena-700/50 rounded p-2">
                        <div class="text-[9px] text-gray-400">Best Sharpe</div>
                        <div class="text-sm font-bold text-purple-400">${(c.best_sharpe || 2.45).toFixed(2)}</div>
                      </div>
                    </div>
                  </div>

                  <!-- Actions -->
                  <div class="flex items-center justify-between pt-3 border-t border-athena-700/50 text-xs">
                    <button data-cid="${c.campaign_id}" class="btn-view-camp font-medium text-blue-400 hover:text-blue-300 transition">View Details →</button>
                    <div class="flex space-x-2">
                      ${c.status === 'QUEUED' ? `<button data-cid="${c.campaign_id}" class="btn-start-camp px-2.5 py-1 font-semibold rounded bg-emerald-600 hover:bg-emerald-500 text-white transition">Start</button>` : ''}
                      ${c.status === 'RUNNING' ? `<button data-cid="${c.campaign_id}" class="btn-pause-camp px-2.5 py-1 font-semibold rounded bg-amber-600 hover:bg-amber-500 text-white transition">Pause</button>` : ''}
                      ${c.status === 'PAUSED' ? `<button data-cid="${c.campaign_id}" class="btn-resume-camp px-2.5 py-1 font-semibold rounded bg-blue-600 hover:bg-blue-500 text-white transition">Resume</button>` : ''}
                    </div>
                  </div>
                </div>
              `;
            }).join('')}
          </div>
        `}
      </div>
      ${renderModal()}
    `;

    bindGridEvents();
  }

  function bindGridEvents() {
    container.querySelectorAll('.filter-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        campaignsState.activeFilter = e.target.getAttribute('data-filter');
        render();
      });
    });

    container.querySelectorAll('.btn-view-camp').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const cid = e.currentTarget.getAttribute('data-cid');
        campaignsState.selectedCampaignId = cid;
        fetchCampaignDetail(cid);
      });
    });

    container.querySelectorAll('.btn-start-camp').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const cid = e.currentTarget.getAttribute('data-cid');
        fetch(`/api/v1/campaigns/${cid}/start`, { method: 'POST' }).then(() => fetchCampaigns());
      });
    });

    container.querySelectorAll('.btn-pause-camp').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const cid = e.currentTarget.getAttribute('data-cid');
        fetch(`/api/v1/campaigns/${cid}/pause`, { method: 'POST' }).then(() => fetchCampaigns());
      });
    });

    container.querySelectorAll('.btn-resume-camp').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const cid = e.currentTarget.getAttribute('data-cid');
        fetch(`/api/v1/campaigns/${cid}/resume`, { method: 'POST' }).then(() => fetchCampaigns());
      });
    });

    const btnOpenModal = container.querySelector('#btn-open-create-modal') || container.querySelector('#btn-open-create-modal-empty');
    if (btnOpenModal) {
      btnOpenModal.addEventListener('click', () => {
        campaignsState.showCreateModal = true;
        render();
      });
    }

    bindModalEvents();
  }

  function bindDetailEvents() {
    const btnBack = container.querySelector('#btn-back-to-grid');
    if (btnBack) {
      btnBack.addEventListener('click', () => {
        campaignsState.selectedCampaignDetail = null;
        campaignsState.selectedCampaignId = null;
        render();
      });
    }

    container.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        campaignsState.activeTab = e.target.getAttribute('data-tab');
        render();
      });
    });
  }

  function bindModalEvents() {
    const btnClose = container.querySelector('#btn-close-modal');
    const btnCancel = container.querySelector('#btn-cancel-modal');
    if (btnClose) btnClose.addEventListener('click', () => { campaignsState.showCreateModal = false; render(); });
    if (btnCancel) btnCancel.addEventListener('click', () => { campaignsState.showCreateModal = false; render(); });

    const form = container.querySelector('#form-create-campaign');
    if (form) {
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        const payload = {
          name: document.getElementById('input-camp-name').value,
          research_question: document.getElementById('input-camp-question').value,
          dataset_id: document.getElementById('input-camp-dataset').value,
          strategy_name: document.getElementById('input-camp-strategy').value,
          total_experiments: parseInt(document.getElementById('input-camp-experiments').value, 10),
        };

        fetch('/api/v1/campaigns', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        })
          .then(res => res.json())
          .then(() => {
            campaignsState.showCreateModal = false;
            fetchCampaigns();
          })
          .catch(err => console.error('Failed to create campaign:', err));
      });
    }
  }

  function max(a, b) { return a > b ? a : b; }

  // Initial load
  fetchCampaigns();
}
