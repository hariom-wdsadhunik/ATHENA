/**
 * Module 9: Experiment Comparison Matrix Component (ENG-21 / BLK-02).
 * Multi-experiment side-by-side metric comparison wired to live REST endpoints.
 */

import { api } from '../api_client.js';

export function renderComparisonView(container, store) {
  container.innerHTML = `
    <div class="space-y-6 max-w-7xl mx-auto">
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-4 border-b border-athena-700 gap-3">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>⚖️</span> <span>Experiment Comparison Matrix</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Side-by-side metric evaluation and best-performer analysis across research runs.</p>
        </div>
        <div class="flex items-center space-x-3">
          <a href="#/experiments" class="px-3 py-1.5 bg-athena-800 hover:bg-athena-700 text-gray-300 border border-athena-600 rounded text-xs transition flex items-center space-x-1">
            <span>🔬</span> <span>Experiment Explorer</span>
          </a>
          <button id="btn-run-compare" class="px-4 py-1.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-40 disabled:cursor-not-allowed text-white rounded text-xs font-semibold transition" disabled>
            Compare Selected (<span id="selected-compare-count">0</span>)
          </button>
        </div>
      </div>

      <!-- Experiment Selection Controls -->
      <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 space-y-3">
        <div class="flex items-center justify-between">
          <h3 class="text-xs font-bold text-gray-300 uppercase tracking-wider">Select Experiments to Compare (Min: 2)</h3>
          <span id="exp-fetch-status" class="text-[11px] text-gray-400">Loading catalog...</span>
        </div>
        <div id="exp-selection-list" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2 max-h-48 overflow-y-auto p-1 font-mono text-xs">
          <!-- Populated dynamically -->
        </div>
      </div>

      <!-- Comparison Results Area -->
      <div id="comparison-result-area" class="bg-athena-800 rounded-lg border border-athena-700 p-6">
        <div id="comparison-placeholder" class="text-center py-10 text-gray-400 space-y-2">
          <span class="text-3xl block">⚖️</span>
          <p class="text-sm font-medium">Select at least 2 experiments above and click "Compare Selected"</p>
          <p class="text-xs text-gray-500 max-w-md mx-auto">Comparisons compute side-by-side Sharpe ratios, Deflated Sharpe Ratios (DSR), drawdowns, and identify the non-dominated performer.</p>
        </div>
      </div>
    </div>
  `;

  const selectedIds = new Set();
  const selectionContainer = container.querySelector('#exp-selection-list');
  const fetchStatus = container.querySelector('#exp-fetch-status');
  const btnCompare = container.querySelector('#btn-run-compare');
  const countSpan = container.querySelector('#selected-compare-count');
  const resultArea = container.querySelector('#comparison-result-area');

  const updateSelectionState = () => {
    countSpan.textContent = selectedIds.size;
    btnCompare.disabled = selectedIds.size < 2;
  };

  const loadExperiments = async () => {
    try {
      fetchStatus.textContent = 'Fetching experiments...';
      const res = await api.get('/api/v1/experiments?page=1&page_size=50');
      const items = res.items || [];

      if (items.length === 0) {
        fetchStatus.textContent = '0 experiments found';
        selectionContainer.innerHTML = `
          <div class="col-span-full text-center py-4 text-gray-500">
            No experiments found in catalog. Run a research pipeline or campaign first.
          </div>
        `;
        return;
      }

      fetchStatus.textContent = `${items.length} experiments available`;
      selectionContainer.innerHTML = items.map((exp) => `
        <label class="flex items-center space-x-2 p-2 bg-athena-900/60 hover:bg-athena-700/40 rounded border border-athena-700/60 cursor-pointer transition">
          <input type="checkbox" value="${exp.experiment_id}" class="exp-compare-chk rounded bg-athena-800 border-athena-600 text-blue-500">
          <div class="truncate flex-1">
            <span class="font-bold text-blue-400">${exp.experiment_id}</span>
            <span class="text-gray-400 text-[11px] block truncate font-sans">${exp.strategy_name} (${exp.symbol} ${exp.timeframe})</span>
          </div>
        </label>
      `).join('');

      selectionContainer.querySelectorAll('.exp-compare-chk').forEach((chk) => {
        chk.addEventListener('change', (e) => {
          const id = e.target.value;
          if (e.target.checked) selectedIds.add(id);
          else selectedIds.delete(id);
          updateSelectionState();
        });
      });
    } catch (err) {
      fetchStatus.textContent = 'Failed to load experiments';
      selectionContainer.innerHTML = `
        <div class="col-span-full p-3 bg-red-900/30 border border-red-700 text-red-300 rounded text-xs">
          Failed to fetch experiment catalog: ${err.message}
        </div>
      `;
    }
  };

  btnCompare.addEventListener('click', async () => {
    if (selectedIds.size < 2) return;

    resultArea.innerHTML = `
      <div class="text-center py-10 text-gray-400 space-y-2">
        <div class="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-blue-400"></div>
        <p class="text-xs">Computing multi-experiment metric comparison...</p>
      </div>
    `;

    try {
      const payload = { experiment_ids: Array.from(selectedIds) };
      const res = await api.post('/api/v1/experiments/compare', payload);

      const expIds = res.experiment_ids || [];
      const metrics = res.metrics_comparison || [];

      if (metrics.length === 0) {
        resultArea.innerHTML = `
          <div class="text-center py-8 text-gray-400">
            No metrics available to compare for the selected experiments.
          </div>
        `;
        return;
      }

      resultArea.innerHTML = `
        <div class="space-y-4">
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-bold text-gray-200">Comparison Results (${expIds.length} Experiments)</h3>
            <span class="text-xs text-gray-400 font-mono">Status: Evaluated</span>
          </div>

          <div class="overflow-x-auto border border-athena-700 rounded-lg">
            <table class="w-full text-xs text-left text-gray-300 border-collapse">
              <thead>
                <tr class="bg-athena-900 border-b border-athena-700 font-mono text-gray-400">
                  <th class="p-3">Metric Name</th>
                  ${expIds.map((id) => `<th class="p-3 text-center text-blue-400 font-bold">${id}</th>`).join('')}
                  <th class="p-3 text-right text-emerald-400 font-bold">Best Performer</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-athena-700/60 font-mono">
                ${metrics.map((row) => `
                  <tr class="hover:bg-athena-700/20 transition">
                    <td class="p-3 font-bold text-gray-300 font-sans uppercase text-[11px]">${row.metric_name.replace(/_/g, ' ')}</td>
                    ${expIds.map((id) => {
                      const val = row.values[id];
                      const isBest = id === row.best_experiment_id;
                      const formatted = typeof val === 'number' ? (Number.isInteger(val) ? val : val.toFixed(4)) : (val ?? 'N/A');
                      return `<td class="p-3 text-center ${isBest ? 'text-emerald-400 font-bold bg-emerald-950/20' : 'text-gray-300'}">${formatted}</td>`;
                    }).join('')}
                    <td class="p-3 text-right text-emerald-400 font-bold">${row.best_experiment_id || '—'}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>
      `;
    } catch (err) {
      resultArea.innerHTML = `
        <div class="p-4 bg-red-900/30 border border-red-700 text-red-300 rounded text-xs space-y-1">
          <span class="font-bold block">Comparison Request Failed</span>
          <p>${err.message}</p>
        </div>
      `;
    }
  });

  loadExperiments();
}
