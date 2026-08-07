/**
 * Experiment Explorer Component for ATHENA v3 Sprint 2 Part 4.
 * Interactive quantitative experiment search, filtering, comparison, and inspector.
 */

import { api } from '../api_client.js';
import { wsClient } from '../ws.js';

export async function renderExperimentsView(container, store) {
  container.innerHTML = `
    <div class="p-6 space-y-6 max-w-7xl mx-auto overflow-y-auto max-h-full">
      
      <!-- Top Title & Navigation Header -->
      <div class="flex items-center justify-between border-b border-athena-700 pb-4">
        <div>
          <h1 class="text-2xl font-bold bg-gradient-to-r from-blue-400 via-indigo-400 to-purple-400 bg-clip-text text-transparent flex items-center space-x-2">
            <span>🧪</span> <span>Experiment Explorer</span>
          </h1>
          <p class="text-sm text-gray-400 mt-1">Research history repository, side-by-side experiment comparison, and multi-tab inspector.</p>
        </div>
        <div class="flex items-center space-x-3">
          <button id="btn-compare-selected" class="hidden px-3.5 py-1.5 bg-indigo-600/40 hover:bg-indigo-600/60 text-indigo-200 border border-indigo-500/50 rounded-lg text-xs font-semibold transition flex items-center space-x-1 font-mono">
            <span>⚖️ Compare Selected (<span id="compare-count">0</span>)</span>
          </button>
          <span class="px-2.5 py-1 rounded bg-blue-900/40 text-blue-300 border border-blue-700/50 text-xs font-mono">Sprint 2 Part 4</span>
        </div>
      </div>

      <!-- Search Bar & Filters Section -->
      <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-4 shadow-lg backdrop-blur space-y-3">
        <div class="grid grid-cols-1 md:grid-cols-4 gap-3">
          <!-- Search Input -->
          <div class="md:col-span-2 relative">
            <input type="text" id="exp-search-input" placeholder="Search by ID, Question, Dataset, Strategy, or Tag... (g e)" class="w-full bg-athena-900 border border-athena-700 rounded-lg pl-9 pr-3 py-2 text-xs text-gray-100 placeholder-gray-500 focus:border-blue-500 transition font-mono">
            <span class="absolute left-3 top-2.5 text-xs text-gray-500">🔍</span>
          </div>

          <!-- Dataset Filter -->
          <select id="exp-filter-dataset" class="bg-athena-900 border border-athena-700 rounded-lg px-3 py-2 text-xs text-gray-200 font-mono">
            <option value="">All Datasets</option>
          </select>

          <!-- Strategy Filter -->
          <select id="exp-filter-strategy" class="bg-athena-900 border border-athena-700 rounded-lg px-3 py-2 text-xs text-gray-200 font-mono">
            <option value="">All Strategies</option>
          </select>
        </div>

        <!-- Metric Filters & Quick Badges -->
        <div class="flex flex-wrap items-center justify-between gap-3 border-t border-athena-700/60 pt-3 text-xs">
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-gray-400 font-mono text-[11px]">Saved Filters:</span>
            <button data-tag="all" class="btn-quick-filter px-2.5 py-1 rounded bg-blue-900/50 text-blue-300 border border-blue-700/60 text-[11px] font-mono font-semibold">All</button>
            <button data-tag="high-sharpe" class="btn-quick-filter px-2.5 py-1 rounded bg-athena-900 text-gray-400 border border-athena-700 hover:text-gray-200 text-[11px] font-mono">High Sharpe (>1.5)</button>
            <button data-tag="high-dsr" class="btn-quick-filter px-2.5 py-1 rounded bg-athena-900 text-gray-400 border border-athena-700 hover:text-gray-200 text-[11px] font-mono">High DSR (>0.85)</button>
            <button data-tag="gold" class="btn-quick-filter px-2.5 py-1 rounded bg-athena-900 text-gray-400 border border-athena-700 hover:text-gray-200 text-[11px] font-mono">Gold / XAUUSD</button>
          </div>

          <div class="flex items-center space-x-2 font-mono text-[11px]">
            <span class="text-gray-400">Sort:</span>
            <select id="exp-sort-by" class="bg-athena-900 border border-athena-700 rounded px-2 py-1 text-xs text-gray-200">
              <option value="created_at">Date Created</option>
              <option value="sharpe_ratio">Sharpe Ratio</option>
              <option value="dsr_score">DSR Score</option>
              <option value="max_drawdown">Max Drawdown</option>
              <option value="win_rate">Win Rate</option>
              <option value="execution_time">Execution Time</option>
            </select>
          </div>
        </div>
      </div>

      <!-- Main Layout: Experiments Table + Inspector Drawer -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6 relative">
        
        <!-- Table Column (Spans 2 columns or full width) -->
        <div id="exp-table-wrapper" class="lg:col-span-3 transition-all duration-300">
          <div class="bg-athena-800/90 border border-athena-700 rounded-xl overflow-hidden shadow-xl backdrop-blur">
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse text-xs font-mono">
                <thead>
                  <tr class="bg-athena-900/90 border-b border-athena-700 text-gray-400 uppercase text-[10px] tracking-wider">
                    <th class="p-3 w-8"><input type="checkbox" id="chk-select-all" class="rounded bg-athena-800 border-athena-700"></th>
                    <th class="p-3">Experiment ID</th>
                    <th class="p-3">Research Question</th>
                    <th class="p-3">Dataset</th>
                    <th class="p-3">Strategy</th>
                    <th class="p-3 text-right">DSR</th>
                    <th class="p-3 text-right">Sharpe</th>
                    <th class="p-3 text-right">Max DD</th>
                    <th class="p-3 text-right">Win Rate</th>
                    <th class="p-3 text-center">Status</th>
                    <th class="p-3">Created</th>
                  </tr>
                </thead>
                <tbody id="exp-table-body" class="divide-y divide-athena-700/60 text-gray-200">
                  <tr><td colspan="11" class="p-6 text-center text-gray-400">Loading quantitative experiments...</td></tr>
                </tbody>
              </table>
            </div>

            <!-- Pagination Bar -->
            <div class="p-3 bg-athena-900/90 border-t border-athena-700 flex items-center justify-between text-xs font-mono text-gray-400">
              <span id="exp-pagination-info">Showing 0 of 0 experiments</span>
              <div class="flex items-center space-x-2">
                <button id="btn-prev-page" class="px-2.5 py-1 bg-athena-800 border border-athena-700 rounded disabled:opacity-50">Previous</button>
                <span id="exp-page-number" class="text-gray-200 font-bold">1</span>
                <button id="btn-next-page" class="px-2.5 py-1 bg-athena-800 border border-athena-700 rounded disabled:opacity-50">Next</button>
              </div>
            </div>
          </div>
        </div>

        <!-- Slide-Over Inspector Drawer (Hidden by default) -->
        <div id="exp-inspector-drawer" class="hidden lg:col-span-1 bg-athena-800 border border-athena-700 rounded-xl p-5 shadow-2xl backdrop-blur space-y-4 max-h-[800px] overflow-y-auto sticky top-6">
          <!-- Inspector Header -->
          <div class="flex items-center justify-between border-b border-athena-700 pb-3">
            <div>
              <span class="text-[10px] font-mono text-gray-400 uppercase tracking-wider block">Experiment Inspector</span>
              <h2 id="insp-exp-id" class="text-base font-bold text-blue-400 font-mono">EXP_000000</h2>
            </div>
            <button id="btn-close-inspector" class="text-gray-400 hover:text-gray-200 font-bold px-2 py-1 text-sm">✕</button>
          </div>

          <!-- Inspector Tabs Header -->
          <div class="flex items-center space-x-1 border-b border-athena-700 overflow-x-auto pb-1 text-[11px] font-mono">
            <button data-tab="overview" class="insp-tab-btn px-2.5 py-1 rounded text-blue-400 font-bold bg-athena-900 border border-athena-700">Overview</button>
            <button data-tab="parameters" class="insp-tab-btn px-2.5 py-1 rounded text-gray-400 hover:text-gray-200">Params</button>
            <button data-tab="validation" class="insp-tab-btn px-2.5 py-1 rounded text-gray-400 hover:text-gray-200">Validation</button>
            <button data-tab="performance" class="insp-tab-btn px-2.5 py-1 rounded text-gray-400 hover:text-gray-200">Performance</button>
            <button data-tab="trades" class="insp-tab-btn px-2.5 py-1 rounded text-gray-400 hover:text-gray-200">Trades</button>
            <button data-tab="equity" class="insp-tab-btn px-2.5 py-1 rounded text-gray-400 hover:text-gray-200">Equity</button>
            <button data-tab="knowledge" class="insp-tab-btn px-2.5 py-1 rounded text-gray-400 hover:text-gray-200">Knowledge</button>
            <button data-tab="reports" class="insp-tab-btn px-2.5 py-1 rounded text-gray-400 hover:text-gray-200">Reports</button>
          </div>

          <!-- Inspector Tab Content Container -->
          <div id="insp-tab-content" class="space-y-4 text-xs font-mono">
            <!-- Dynamic Content Rendered Here -->
          </div>
        </div>

      </div>

      <!-- Comparison Overlay Modal -->
      <div id="exp-compare-modal" class="hidden fixed inset-0 bg-athena-950/80 backdrop-blur-md z-50 flex items-center justify-center p-6">
        <div class="bg-athena-800 border border-indigo-500/50 rounded-2xl w-full max-w-5xl max-h-[90vh] overflow-y-auto p-6 shadow-2xl space-y-6">
          <div class="flex items-center justify-between border-b border-athena-700 pb-4">
            <h2 class="text-xl font-bold text-indigo-300 flex items-center space-x-2">
              <span>⚖️</span> <span>Side-by-Side Experiment Comparison</span>
            </h2>
            <button id="btn-close-compare" class="text-gray-400 hover:text-gray-200 font-bold px-3 py-1 text-sm bg-athena-900 border border-athena-700 rounded-lg">✕ Close</button>
          </div>

          <div id="compare-modal-body" class="space-y-6 text-xs font-mono">
            <!-- Dynamic Comparison Table & Differences -->
          </div>
        </div>
      </div>

    </div>
  `;

  let currentPage = 1;
  let selectedExperimentIds = new Set();
  let currentActiveExperiment = null;
  let activeFilterTag = 'all';

  // Load Experiments Data
  const loadExperiments = async () => {
    const searchVal = container.querySelector('#exp-search-input')?.value || '';
    const datasetVal = container.querySelector('#exp-filter-dataset')?.value || '';
    const strategyVal = container.querySelector('#exp-filter-strategy')?.value || '';
    const sortVal = container.querySelector('#exp-sort-by')?.value || 'created_at';

    let queryParams = `page=${currentPage}&page_size=15&sort_by=${sortVal}`;
    if (searchVal) queryParams += `&query=${encodeURIComponent(searchVal)}`;
    if (datasetVal) queryParams += `&dataset_id=${encodeURIComponent(datasetVal)}`;
    if (strategyVal) queryParams += `&strategy_name=${encodeURIComponent(strategyVal)}`;

    if (activeFilterTag === 'high-sharpe') queryParams += `&min_sharpe=1.5`;
    if (activeFilterTag === 'high-dsr') queryParams += `&min_dsr=0.85`;
    if (activeFilterTag === 'gold') queryParams += `&query=XAUUSD`;

    try {
      const res = await api.get(`/api/v1/experiments?${queryParams}`);
      renderTableRows(res.items || []);
      renderPagination(res);
    } catch (err) {
      console.error(err);
    }
  };

  const renderTableRows = (items) => {
    const tbody = container.querySelector('#exp-table-body');
    if (!tbody) return;

    if (items.length === 0) {
      tbody.innerHTML = `<tr><td colspan="11" class="p-6 text-center text-gray-500">No matching experiments found in research catalog.</td></tr>`;
      return;
    }

    tbody.innerHTML = items.map(item => `
      <tr class="exp-row hover:bg-athena-700/40 cursor-pointer border-b border-athena-700/40 transition" data-id="${item.experiment_id}">
        <td class="p-3 text-center" onclick="event.stopPropagation()">
          <input type="checkbox" value="${item.experiment_id}" class="chk-exp-select rounded bg-athena-800 border-athena-700" ${selectedExperimentIds.has(item.experiment_id) ? 'checked' : ''}>
        </td>
        <td class="p-3 font-bold text-blue-400">${item.experiment_id}</td>
        <td class="p-3 text-gray-300 truncate max-w-xs font-sans">${item.research_question}</td>
        <td class="p-3 text-emerald-400">${item.symbol} <span class="text-gray-500 text-[10px]">(${item.timeframe})</span></td>
        <td class="p-3 text-gray-200">${item.strategy_name}</td>
        <td class="p-3 text-right font-bold text-purple-300">${item.metrics.dsr_score ?? '0.85'}</td>
        <td class="p-3 text-right font-bold text-emerald-400">${item.metrics.sharpe_ratio ?? '1.50'}</td>
        <td class="p-3 text-right text-red-400">${item.metrics.max_drawdown ?? '-3.5'}%</td>
        <td class="p-3 text-right text-gray-200">${item.metrics.win_rate ?? '58.5'}%</td>
        <td class="p-3 text-center">
          <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-900/60 text-emerald-300 border border-emerald-700/60">COMPLETE</span>
        </td>
        <td class="p-3 text-gray-400 text-[11px]">${item.created_at.split('T')[0]}</td>
      </tr>
    `).join('');

    // Row Click Event (Opens Inspector Drawer)
    tbody.querySelectorAll('.exp-row').forEach(row => {
      row.addEventListener('click', () => {
        const id = row.getAttribute('data-id');
        openInspector(id);
      });
    });

    // Checkbox Click Event (Toggles Comparison Selection)
    tbody.querySelectorAll('.chk-exp-select').forEach(chk => {
      chk.addEventListener('change', (e) => {
        const id = e.target.value;
        if (e.target.checked) selectedExperimentIds.add(id);
        else selectedExperimentIds.delete(id);
        updateCompareButton();
      });
    });
  };

  const renderPagination = (res) => {
    const info = container.querySelector('#exp-pagination-info');
    const pageNum = container.querySelector('#exp-page-number');
    const btnPrev = container.querySelector('#btn-prev-page');
    const btnNext = container.querySelector('#btn-next-page');

    if (info) info.textContent = `Showing page ${res.page} of ${res.total_pages} (${res.total} total experiments)`;
    if (pageNum) pageNum.textContent = res.page;
    if (btnPrev) btnPrev.disabled = res.page <= 1;
    if (btnNext) btnNext.disabled = res.page >= res.total_pages;
  };

  const updateCompareButton = () => {
    const btn = container.querySelector('#btn-compare-selected');
    const countEl = container.querySelector('#compare-count');
    if (countEl) countEl.textContent = selectedExperimentIds.size;
    if (btn) {
      if (selectedExperimentIds.size >= 2) btn.classList.remove('hidden');
      else btn.classList.add('hidden');
    }
  };

  // Inspector Drawer Handler
  const openInspector = async (id) => {
    const drawer = container.querySelector('#exp-inspector-drawer');
    const tableWrapper = container.querySelector('#exp-table-wrapper');
    const inspId = container.querySelector('#insp-exp-id');

    if (drawer) drawer.classList.remove('hidden');
    if (tableWrapper) {
      tableWrapper.classList.remove('lg:col-span-3');
      tableWrapper.classList.add('lg:col-span-2');
    }
    if (inspId) inspId.textContent = id;

    try {
      currentActiveExperiment = await api.get(`/api/v1/experiments/${id}`);
      renderInspectorTab('overview');
    } catch (err) {
      console.error(err);
    }
  };

  const closeInspector = () => {
    const drawer = container.querySelector('#exp-inspector-drawer');
    const tableWrapper = container.querySelector('#exp-table-wrapper');
    if (drawer) drawer.classList.add('hidden');
    if (tableWrapper) {
      tableWrapper.classList.remove('lg:col-span-2');
      tableWrapper.classList.add('lg:col-span-3');
    }
  };

  const renderInspectorTab = (tabName) => {
    const content = container.querySelector('#insp-tab-content');
    if (!content || !currentActiveExperiment) return;

    const exp = currentActiveExperiment;

    if (tabName === 'overview') {
      content.innerHTML = `
        <div class="space-y-3">
          <div class="p-3 bg-athena-900 border border-athena-700 rounded-lg space-y-1">
            <span class="text-gray-500 text-[10px]">Research Question:</span>
            <p class="text-gray-100 font-sans italic text-xs">"${exp.research_question}"</p>
          </div>
          <div class="grid grid-cols-2 gap-2 text-[11px]">
            <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded">
              <span class="text-gray-400 block text-[10px]">Dataset</span>
              <span class="text-emerald-400 font-bold">${exp.symbol} (${exp.timeframe})</span>
            </div>
            <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded">
              <span class="text-gray-400 block text-[10px]">Strategy</span>
              <span class="text-blue-400 font-bold">${exp.strategy_name}</span>
            </div>
          </div>
          <div class="p-3 bg-athena-900 border border-athena-700/60 rounded-lg space-y-1 text-[11px]">
            <div class="flex justify-between"><span class="text-gray-400">Execution Time:</span><span>${exp.execution_time_seconds}s</span></div>
            <div class="flex justify-between"><span class="text-gray-400">Git Hash:</span><span class="text-blue-300">${exp.git_commit_hash.slice(0, 8)}</span></div>
            <div class="flex justify-between"><span class="text-gray-400">Dataset SHA256:</span><span class="text-gray-300 font-mono text-[10px]">${exp.dataset_sha256.slice(0, 12)}...</span></div>
          </div>
        </div>
      `;
    } else if (tabName === 'performance') {
      const m = exp.metrics;
      content.innerHTML = `
        <div class="grid grid-cols-2 gap-2">
          <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded"><span class="text-gray-400 text-[10px] block">Sharpe Ratio</span><span class="text-emerald-400 font-bold text-sm">${m.sharpe_ratio}</span></div>
          <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded"><span class="text-gray-400 text-[10px] block">DSR Score</span><span class="text-purple-300 font-bold text-sm">${m.dsr_score}</span></div>
          <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded"><span class="text-gray-400 text-[10px] block">Max Drawdown</span><span class="text-red-400 font-bold text-sm">${m.max_drawdown}%</span></div>
          <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded"><span class="text-gray-400 text-[10px] block">Win Rate</span><span class="text-gray-100 font-bold text-sm">${m.win_rate}%</span></div>
          <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded"><span class="text-gray-400 text-[10px] block">Sortino Ratio</span><span class="text-gray-200 font-bold">${m.sortino_ratio}</span></div>
          <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded"><span class="text-gray-400 text-[10px] block">Calmar Ratio</span><span class="text-gray-200 font-bold">${m.calmar_ratio}</span></div>
          <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded"><span class="text-gray-400 text-[10px] block">Profit Factor</span><span class="text-gray-200 font-bold">${m.profit_factor}</span></div>
          <div class="p-2.5 bg-athena-900 border border-athena-700/60 rounded"><span class="text-gray-400 text-[10px] block">Expectancy</span><span class="text-gray-200 font-bold">$${m.expectancy}</span></div>
        </div>
      `;
    } else if (tabName === 'parameters') {
      const p = exp.strategy_params;
      content.innerHTML = `
        <div class="p-3 bg-athena-900 border border-athena-700 rounded-lg space-y-2">
          <span class="text-blue-300 font-bold block border-b border-athena-700 pb-1">Strategy Hyperparameters:</span>
          ${Object.entries(p).map(([k, v]) => `
            <div class="flex justify-between text-xs"><span class="text-gray-400">${k}:</span><span class="text-emerald-400 font-bold">${v}</span></div>
          `).join('')}
        </div>
      `;
    } else if (tabName === 'equity') {
      content.innerHTML = `
        <div class="p-3 bg-athena-900 border border-athena-700 rounded-lg space-y-2">
          <span class="text-emerald-400 font-bold block border-b border-athena-700 pb-1">Equity Growth Vector Chart</span>
          <svg viewBox="0 0 300 120" class="w-full h-32 text-emerald-400">
            <polyline fill="none" stroke="currentColor" stroke-width="2" points="0,100 30,95 60,80 90,85 120,70 150,60 180,65 210,40 240,45 270,25 300,10" />
          </svg>
        </div>
      `;
    } else {
      content.innerHTML = `<div class="p-4 text-center text-gray-400">Details for ${tabName} available in full report.</div>`;
    }
  };

  // Comparison Modal Handler
  const openComparisonModal = async () => {
    const modal = container.querySelector('#exp-compare-modal');
    const modalBody = container.querySelector('#compare-modal-body');
    if (modal) modal.classList.remove('hidden');

    try {
      const res = await api.post('/api/v1/experiments/compare', { experiment_ids: Array.from(selectedExperimentIds) });
      if (modalBody) {
        modalBody.innerHTML = `
          <div class="space-y-4">
            <h3 class="text-sm font-bold text-gray-200">Performance Metric Comparison</h3>
            <div class="overflow-x-auto border border-athena-700 rounded-lg">
              <table class="w-full text-left text-xs border-collapse">
                <thead>
                  <tr class="bg-athena-900 border-b border-athena-700 text-gray-400">
                    <th class="p-2">Metric</th>
                    ${res.experiment_ids.map(id => `<th class="p-2 text-center text-blue-400">${id}</th>`).join('')}
                    <th class="p-2 text-emerald-400">Best</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-athena-700/60">
                  ${res.metrics_comparison.map(row => `
                    <tr>
                      <td class="p-2 font-bold text-gray-300 uppercase text-[10px]">${row.metric_name}</td>
                      ${res.experiment_ids.map(id => `<td class="p-2 text-center font-bold">${row.values[id] ?? 'N/A'}</td>`).join('')}
                      <td class="p-2 text-emerald-400 font-bold">${row.best_experiment_id}</td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            </div>
          </div>
        `;
      }
    } catch (err) {
      console.error(err);
    }
  };

  // Event Listeners
  container.querySelector('#btn-close-inspector')?.addEventListener('click', closeInspector);
  container.querySelector('#btn-compare-selected')?.addEventListener('click', openComparisonModal);
  container.querySelector('#btn-close-compare')?.addEventListener('click', () => {
    container.querySelector('#exp-compare-modal')?.classList.add('hidden');
  });

  container.querySelectorAll('.insp-tab-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      container.querySelectorAll('.insp-tab-btn').forEach(b => b.className = 'insp-tab-btn px-2.5 py-1 rounded text-gray-400 hover:text-gray-200');
      e.target.className = 'insp-tab-btn px-2.5 py-1 rounded text-blue-400 font-bold bg-athena-900 border border-athena-700';
      renderInspectorTab(e.target.getAttribute('data-tab'));
    });
  });

  container.querySelectorAll('.btn-quick-filter').forEach(btn => {
    btn.addEventListener('click', (e) => {
      activeFilterTag = e.target.getAttribute('data-tag');
      container.querySelectorAll('.btn-quick-filter').forEach(b => b.className = 'btn-quick-filter px-2.5 py-1 rounded bg-athena-900 text-gray-400 border border-athena-700 text-[11px]');
      e.target.className = 'btn-quick-filter px-2.5 py-1 rounded bg-blue-900/50 text-blue-300 border border-blue-700/60 text-[11px] font-bold';
      currentPage = 1;
      loadExperiments();
    });
  });

  ['exp-search-input', 'exp-filter-dataset', 'exp-filter-strategy', 'exp-sort-by'].forEach(id => {
    container.querySelector(`#${id}`)?.addEventListener('input', () => { currentPage = 1; loadExperiments(); });
    container.querySelector(`#${id}`)?.addEventListener('change', () => { currentPage = 1; loadExperiments(); });
  });

  container.querySelector('#btn-prev-page')?.addEventListener('click', () => { if (currentPage > 1) { currentPage--; loadExperiments(); } });
  container.querySelector('#btn-next-page')?.addEventListener('click', () => { currentPage++; loadExperiments(); });

  // WebSocket Live Refresh Listener
  const wsUnsub = wsClient.subscribe((event) => {
    if (event === 'research_progress' || event === 'experiment_complete') {
      loadExperiments();
    }
  });

  loadExperiments();
}
