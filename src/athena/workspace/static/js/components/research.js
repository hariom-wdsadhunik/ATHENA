/**
 * Research Workspace Component for ATHENA v3 Sprint 2 Part 2.
 * Connected directly to ATHENA's real production execution engine.
 */

import { api } from '../api_client.js';
import { wsClient } from '../ws.js';

export async function renderResearchView(container, store) {
  container.innerHTML = `
    <div class="p-6 space-y-6 max-w-7xl mx-auto overflow-y-auto max-h-full">
      <!-- Title Header -->
      <div class="flex items-center justify-between border-b border-athena-700 pb-4">
        <div>
          <h1 class="text-2xl font-bold bg-gradient-to-r from-blue-400 via-indigo-400 to-purple-400 bg-clip-text text-transparent flex items-center space-x-2">
            <span>🧪</span> <span>Research Execution Workspace</span>
          </h1>
          <p class="text-sm text-gray-400 mt-1">Visually configure and execute real quantitative research campaigns with live engine telemetry.</p>
        </div>
        <div class="flex items-center space-x-2 text-xs font-mono text-gray-400">
          <span class="px-2.5 py-1 rounded bg-emerald-900/40 text-emerald-300 border border-emerald-700/50">Sprint 2 Part 2 (Real Engine)</span>
        </div>
      </div>

      <!-- Live Execution Progress Panel (Hidden until job starts) -->
      <div id="res-execution-panel" class="hidden bg-athena-800 border border-blue-500/50 rounded-xl p-5 shadow-2xl backdrop-blur space-y-4">
        <div class="flex items-center justify-between border-b border-athena-700 pb-3">
          <div class="flex items-center space-x-3">
            <span class="w-3 h-3 rounded-full bg-blue-500 animate-ping"></span>
            <span class="text-sm font-bold text-gray-100 font-mono" id="exec-job-id">JOB_0000</span>
            <span class="px-2.5 py-0.5 rounded text-xs font-mono font-bold bg-blue-900/60 text-blue-300 border border-blue-700/60" id="exec-status-badge font-mono">QUEUED</span>
          </div>
          <button id="btn-cancel-job" class="px-3 py-1.5 bg-red-600/30 hover:bg-red-600/50 text-red-300 border border-red-500/50 rounded-lg text-xs font-semibold transition">
            ✕ Cancel Job
          </button>
        </div>

        <!-- Progress Bar & Stage Lifecycle -->
        <div class="space-y-2">
          <div class="flex justify-between text-xs text-gray-300 font-mono">
            <span>Stage: <strong id="exec-stage-name" class="text-blue-400">VALIDATING</strong></span>
            <span>Progress: <strong id="exec-completed-count" class="text-emerald-400">0</strong> / <span id="exec-total-count">100</span> Experiments</span>
          </div>
          <div class="w-full bg-athena-900 h-2.5 rounded-full overflow-hidden border border-athena-700">
            <div id="exec-progress-bar" class="bg-gradient-to-r from-blue-500 to-indigo-500 h-full transition-all duration-300" style="width: 0%"></div>
          </div>
        </div>

        <!-- Real-Time Metrics & Telemetry Grid -->
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
          <div class="p-2.5 bg-athena-900/80 border border-athena-700/60 rounded-lg">
            <span class="text-gray-400 block text-[10px]">Elapsed Time</span>
            <span id="exec-elapsed-time" class="text-gray-100 font-bold">0.0s</span>
          </div>
          <div class="p-2.5 bg-athena-900/80 border border-athena-700/60 rounded-lg">
            <span class="text-gray-400 block text-[10px]">Est. Remaining</span>
            <span id="exec-remaining-time" class="text-gray-100 font-bold">0.0s</span>
          </div>
          <div class="p-2.5 bg-athena-900/80 border border-athena-700/60 rounded-lg">
            <span class="text-gray-400 block text-[10px]">Latest Sharpe</span>
            <span id="exec-latest-sharpe" class="text-emerald-400 font-bold">0.00</span>
          </div>
          <div class="p-2.5 bg-athena-900/80 border border-athena-700/60 rounded-lg">
            <span class="text-gray-400 block text-[10px]">Latest Drawdown</span>
            <span id="exec-latest-dd" class="text-red-400 font-bold">0.0%</span>
          </div>
        </div>

        <!-- Real-Time Execution Log Box -->
        <div class="p-3 bg-athena-900 border border-athena-700 rounded-lg space-y-1 font-mono text-[11px] text-gray-300 max-h-28 overflow-y-auto" id="exec-log-box">
          <div class="text-blue-400">[SYSTEM] Submitting job configuration to production ATHENA engines...</div>
        </div>
      </div>

      <!-- Main Layout Grid (Controls on Left, Live Summary on Right) -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        <!-- Left 2 Columns: Config Controls -->
        <div class="lg:col-span-2 space-y-6">
          
          <!-- Section 1: Research Question -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-3">
            <label class="block text-sm font-semibold text-gray-200 flex items-center space-x-2">
              <span class="text-blue-400 font-bold">1.</span> <span>Research Question & Hypothesis</span>
            </label>
            <textarea id="res-question" rows="3" class="w-full bg-athena-900 border border-athena-700 rounded-lg p-3 text-sm text-gray-100 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition font-sans" placeholder='e.g., "Can ATR filtering improve London Breakout performance on EURUSD M5?"'></textarea>
          </div>

          <!-- Section 2: Dataset Selector -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-3">
            <div class="flex items-center justify-between">
              <label class="block text-sm font-semibold text-gray-200 flex items-center space-x-2">
                <span class="text-blue-400 font-bold">2.</span> <span>Target Market Dataset</span>
              </label>
              <span id="res-dataset-status" class="text-xs font-mono text-gray-400">Loading datasets...</span>
            </div>
            <select id="res-dataset-select" class="w-full bg-athena-900 border border-athena-700 rounded-lg p-3 text-sm text-gray-100 focus:border-blue-500 transition font-mono">
              <option value="">Select a dataset...</option>
            </select>
          </div>

          <!-- Section 3: Strategy Selector -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-3">
            <div class="flex items-center justify-between">
              <label class="block text-sm font-semibold text-gray-200 flex items-center space-x-2">
                <span class="text-blue-400 font-bold">3.</span> <span>Quantitative Strategy</span>
              </label>
              <span id="res-strategy-status" class="text-xs font-mono text-gray-400">Loading strategies...</span>
            </div>
            <select id="res-strategy-select" class="w-full bg-athena-900 border border-athena-700 rounded-lg p-3 text-sm text-gray-100 focus:border-blue-500 transition font-mono">
              <option value="">Select a strategy...</option>
            </select>
            <div id="res-strategy-info" class="p-3 bg-athena-900/60 border border-athena-700/50 rounded-lg text-xs text-gray-300 space-y-1">
              <span class="text-gray-400">Select a strategy to view details and parameters.</span>
            </div>
          </div>

          <!-- Section 4: Validation Pipeline Toggles -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-3">
            <label class="block text-sm font-semibold text-gray-200 flex items-center space-x-2">
              <span class="text-blue-400 font-bold">4.</span> <span>Statistical Validation Pipeline</span>
            </label>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <label class="flex items-center space-x-2 bg-athena-900/80 border border-athena-700 p-3 rounded-lg cursor-pointer hover:border-blue-500/50 transition">
                <input type="checkbox" id="val-wf" checked class="rounded bg-athena-700 border-athena-600 text-blue-500 focus:ring-0">
                <span class="text-xs font-medium text-gray-200">Walk Forward</span>
              </label>
              <label class="flex items-center space-x-2 bg-athena-900/80 border border-athena-700 p-3 rounded-lg cursor-pointer hover:border-blue-500/50 transition">
                <input type="checkbox" id="val-cpcv" checked class="rounded bg-athena-700 border-athena-600 text-blue-500 focus:ring-0">
                <span class="text-xs font-medium text-gray-200">CPCV</span>
              </label>
              <label class="flex items-center space-x-2 bg-athena-900/80 border border-athena-700 p-3 rounded-lg cursor-pointer hover:border-blue-500/50 transition">
                <input type="checkbox" id="val-mc" checked class="rounded bg-athena-700 border-athena-600 text-blue-500 focus:ring-0">
                <span class="text-xs font-medium text-gray-200">Monte Carlo</span>
              </label>
            </div>
          </div>

          <!-- Section 5: Experiment Budget -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-4">
            <label class="block text-sm font-semibold text-gray-200 flex items-center space-x-2">
              <span class="text-blue-400 font-bold">5.</span> <span>Experiment Compute Budget</span>
            </label>
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div>
                <label class="block text-[11px] font-mono text-gray-400 mb-1">Max Experiments</label>
                <input type="number" id="budget-max-exp" value="10" min="1" max="10000" class="w-full bg-athena-900 border border-athena-700 rounded-lg p-2.5 text-xs text-gray-100">
              </div>
              <div>
                <label class="block text-[11px] font-mono text-gray-400 mb-1">Max Runtime (s)</label>
                <input type="number" id="budget-runtime" value="3600" min="10" class="w-full bg-athena-900 border border-athena-700 rounded-lg p-2.5 text-xs text-gray-100">
              </div>
              <div>
                <label class="block text-[11px] font-mono text-gray-400 mb-1">Random Seed</label>
                <input type="number" id="budget-seed" value="42" class="w-full bg-athena-900 border border-athena-700 rounded-lg p-2.5 text-xs text-gray-100 font-mono">
              </div>
              <div>
                <label class="block text-[11px] font-mono text-gray-400 mb-1">Priority</label>
                <select id="budget-priority" class="w-full bg-athena-900 border border-athena-700 rounded-lg p-2.5 text-xs text-gray-100">
                  <option value="LOW">LOW</option>
                  <option value="NORMAL" selected>NORMAL</option>
                  <option value="HIGH">HIGH</option>
                  <option value="CRITICAL">CRITICAL</option>
                </select>
              </div>
            </div>
          </div>

          <!-- Section 6: Dynamic Parameter Builder -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-4">
            <div class="flex items-center justify-between">
              <label class="block text-sm font-semibold text-gray-200 flex items-center space-x-2">
                <span class="text-blue-400 font-bold">6.</span> <span>Parameter Range Builder</span>
              </label>
              <button id="btn-add-param" class="px-3 py-1.5 bg-blue-600/30 hover:bg-blue-600/50 text-blue-300 border border-blue-500/50 rounded-lg text-xs font-semibold transition flex items-center space-x-1">
                <span>+ Add Parameter</span>
              </button>
            </div>
            <div id="param-builder-list" class="space-y-3">
              <!-- Parameter Rows Rendered Dynamically -->
            </div>
          </div>

        </div>

        <!-- Right 1 Column: Live Summary & Action Buttons -->
        <div class="space-y-6">
          
          <!-- Section 7: Live Research Summary -->
          <div class="bg-athena-800/90 border border-athena-700 rounded-xl p-5 shadow-xl backdrop-blur space-y-4 sticky top-6">
            <h2 class="text-sm font-bold tracking-wide text-gray-200 flex items-center justify-between border-b border-athena-700 pb-3">
              <span class="flex items-center space-x-2"><span>📋</span> <span>Research Summary</span></span>
              <span class="w-2 h-2 rounded-full bg-emerald-400 animate-ping"></span>
            </h2>

            <div id="summary-card-body" class="space-y-3 text-xs">
              <div class="p-3 bg-athena-900/80 border border-athena-700/60 rounded-lg space-y-2">
                <div>
                  <span class="text-gray-400 font-mono block">Question:</span>
                  <span id="sum-question" class="text-gray-200 font-medium italic">"No question specified..."</span>
                </div>
                <div class="flex justify-between border-t border-athena-700/50 pt-2">
                  <span class="text-gray-400">Dataset:</span>
                  <span id="sum-dataset" class="font-mono text-emerald-400 font-semibold">None</span>
                </div>
                <div class="flex justify-between">
                  <span class="text-gray-400">Strategy:</span>
                  <span id="sum-strategy" class="font-mono text-blue-400 font-semibold">None</span>
                </div>
                <div class="flex justify-between">
                  <span class="text-gray-400">Validation:</span>
                  <span id="sum-validation" class="font-mono text-purple-400 font-semibold">WF + CPCV + MC</span>
                </div>
                <div class="flex justify-between">
                  <span class="text-gray-400">Budget:</span>
                  <span id="sum-budget" class="font-mono text-amber-400 font-semibold">10 Experiments</span>
                </div>
              </div>

              <div class="p-3 bg-athena-900/80 border border-athena-700/60 rounded-lg space-y-1">
                <span class="text-gray-400 font-mono block mb-1">Parameter Grid Summary:</span>
                <div id="sum-params-list" class="font-mono text-[11px] text-gray-300 space-y-0.5 max-h-32 overflow-y-auto">
                  <span class="text-gray-500">No parameters defined.</span>
                </div>
              </div>

              <!-- Banner Output Alert -->
              <div id="res-alert-banner" class="hidden p-3 rounded-lg text-xs font-mono"></div>
            </div>

            <!-- Section 8: Action Buttons -->
            <div class="space-y-2 pt-2 border-t border-athena-700">
              <button id="btn-start-research" class="w-full py-2.5 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white font-semibold rounded-lg text-xs shadow-lg transition flex items-center justify-center space-x-2">
                <span>🚀</span> <span>Start Research</span>
              </button>
              <div class="grid grid-cols-2 gap-2">
                <button id="btn-validate-config" class="py-2 bg-athena-700 hover:bg-athena-600 text-gray-200 font-medium rounded-lg text-xs transition">
                  Validate Config
                </button>
                <button id="btn-save-draft" class="py-2 bg-athena-700 hover:bg-athena-600 text-gray-200 font-medium rounded-lg text-xs transition">
                  Save Draft
                </button>
              </div>
            </div>

          </div>

        </div>

      </div>
    </div>
  `;

  let currentJobId = null;
  let parameters = [
    { name: "entry_threshold", type: "float", min_val: 1.5, max_val: 2.5, step: 0.5, default: 2.0 },
    { name: "zscore_window", type: "integer", min_val: 10, max_val: 30, step: 10, default: 20 }
  ];

  let datasets = [];
  let strategies = [];

  // Load Datasets
  try {
    const dsRes = await api.get('/api/v1/datasets');
    datasets = Array.isArray(dsRes) ? dsRes : (dsRes.items || []);
    const dsSelect = container.querySelector('#res-dataset-select');
    const dsStatus = container.querySelector('#res-dataset-status');
    
    if (dsSelect && datasets.length > 0) {
      dsSelect.innerHTML = datasets.map(d => `<option value="${d.dataset_id}">${d.dataset_id} — ${d.symbol} (${d.timeframe})</option>`).join('');
      if (dsStatus) dsStatus.textContent = `${datasets.length} datasets ready`;
      if (store.activeDatasetId) dsSelect.value = store.activeDatasetId;
    } else if (dsStatus) {
      dsStatus.textContent = '0 datasets found';
    }
  } catch (err) {
    const dsStatus = container.querySelector('#res-dataset-status');
    if (dsStatus) dsStatus.textContent = 'Failed to load datasets';
  }

  // Load Strategies
  try {
    const stratRes = await api.get('/api/v1/research/strategies');
    strategies = Array.isArray(stratRes) ? stratRes : [];
    const stratSelect = container.querySelector('#res-strategy-select');
    const stratStatus = container.querySelector('#res-strategy-status');

    if (stratSelect && strategies.length > 0) {
      stratSelect.innerHTML = strategies.map(s => `<option value="${s.name}">${s.name}</option>`).join('');
      if (stratStatus) stratStatus.textContent = `${strategies.length} strategies registered`;
    }
  } catch (err) {
    const stratStatus = container.querySelector('#res-strategy-status');
    if (stratStatus) stratStatus.textContent = 'Failed to load strategies';
  }

  // Parameter Builder Rows
  const renderParamRows = () => {
    const listEl = container.querySelector('#param-builder-list');
    if (!listEl) return;

    listEl.innerHTML = parameters.map((p, idx) => `
      <div class="p-3 bg-athena-900/80 border border-athena-700/80 rounded-lg space-y-2 relative group">
        <div class="flex items-center justify-between">
          <input type="text" value="${p.name}" data-idx="${idx}" data-field="name" class="param-input bg-athena-800 border border-athena-700 rounded px-2 py-1 text-xs text-blue-300 font-mono font-semibold w-48">
          <div class="flex items-center space-x-2">
            <select data-idx="${idx}" data-field="type" class="param-input bg-athena-800 border border-athena-700 rounded px-2 py-1 text-xs text-gray-300 font-mono">
              <option value="float" ${p.type === 'float' ? 'selected' : ''}>float</option>
              <option value="integer" ${p.type === 'integer' ? 'selected' : ''}>integer</option>
              <option value="boolean" ${p.type === 'boolean' ? 'selected' : ''}>boolean</option>
              <option value="categorical" ${p.type === 'categorical' ? 'selected' : ''}>categorical</option>
            </select>
            <button data-idx="${idx}" class="btn-del-param text-red-400 hover:text-red-300 font-bold px-1 text-xs">✕</button>
          </div>
        </div>
        ${p.type !== 'boolean' && p.type !== 'categorical' ? `
          <div class="grid grid-cols-3 gap-2 text-xs">
            <div><label class="text-[10px] text-gray-500 font-mono">Min</label><input type="number" step="any" value="${p.min_val ?? ''}" data-idx="${idx}" data-field="min_val" class="param-input w-full bg-athena-800 border border-athena-700 rounded p-1 text-xs text-gray-200"></div>
            <div><label class="text-[10px] text-gray-500 font-mono">Max</label><input type="number" step="any" value="${p.max_val ?? ''}" data-idx="${idx}" data-field="max_val" class="param-input w-full bg-athena-800 border border-athena-700 rounded p-1 text-xs text-gray-200"></div>
            <div><label class="text-[10px] text-gray-500 font-mono">Step</label><input type="number" step="any" value="${p.step ?? ''}" data-idx="${idx}" data-field="step" class="param-input w-full bg-athena-800 border border-athena-700 rounded p-1 text-xs text-gray-200"></div>
          </div>
        ` : ''}
      </div>
    `).join('');

    listEl.querySelectorAll('.param-input').forEach(input => {
      input.addEventListener('change', (e) => {
        const idx = parseInt(e.target.getAttribute('data-idx'));
        const field = e.target.getAttribute('data-field');
        let val = e.target.value;
        if (['min_val', 'max_val', 'step'].includes(field)) val = val !== '' ? parseFloat(val) : null;
        parameters[idx][field] = val;
        updateSummary();
      });
    });

    listEl.querySelectorAll('.btn-del-param').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const idx = parseInt(e.target.getAttribute('data-idx'));
        parameters.splice(idx, 1);
        renderParamRows();
        updateSummary();
      });
    });
  };

  container.querySelector('#btn-add-param')?.addEventListener('click', () => {
    parameters.push({ name: `param_${parameters.length + 1}`, type: "float", min_val: 1.0, max_val: 10.0, step: 1.0, default: 5.0 });
    renderParamRows();
    updateSummary();
  });

  const updateSummary = () => {
    const qEl = container.querySelector('#res-question');
    const dsEl = container.querySelector('#res-dataset-select');
    const stEl = container.querySelector('#res-strategy-select');
    const wfEl = container.querySelector('#val-wf');
    const cpcvEl = container.querySelector('#val-cpcv');
    const mcEl = container.querySelector('#val-mc');
    const maxExpEl = container.querySelector('#budget-max-exp');

    const sumQ = container.querySelector('#sum-question');
    const sumDs = container.querySelector('#sum-dataset');
    const sumSt = container.querySelector('#sum-strategy');
    const sumVal = container.querySelector('#sum-validation');
    const sumBudg = container.querySelector('#sum-budget');
    const sumParams = container.querySelector('#sum-params-list');

    if (sumQ) sumQ.textContent = qEl?.value.trim() ? `"${qEl.value.trim()}"` : '"No question specified..."';
    if (sumDs) sumDs.textContent = dsEl?.value || 'None';
    if (sumSt) sumSt.textContent = stEl?.value || 'None';

    const vals = [];
    if (wfEl?.checked) vals.push('WF');
    if (cpcvEl?.checked) vals.push('CPCV');
    if (mcEl?.checked) vals.push('MC');
    if (sumVal) sumVal.textContent = vals.length > 0 ? vals.join(' + ') : 'None';

    if (sumBudg) sumBudg.textContent = `${maxExpEl?.value || 10} Experiments`;

    if (sumParams) {
      if (parameters.length === 0) {
        sumParams.innerHTML = '<span class="text-gray-500">No parameters defined.</span>';
      } else {
        sumParams.innerHTML = parameters.map(p => `
          <div class="flex justify-between">
            <span class="text-blue-300">${p.name}:</span>
            <span class="text-gray-400">${p.type} (${p.min_val ?? ''}-${p.max_val ?? ''})</span>
          </div>
        `).join('');
      }
    }
  };

  ['res-question', 'res-dataset-select', 'res-strategy-select', 'val-wf', 'val-cpcv', 'val-mc', 'budget-max-exp'].forEach(id => {
    const el = container.querySelector(`#${id}`);
    if (el) {
      el.addEventListener('input', updateSummary);
      el.addEventListener('change', updateSummary);
    }
  });

  // Action: Validate Configuration
  container.querySelector('#btn-validate-config')?.addEventListener('click', async () => {
    const payload = getPayload(container, parameters);
    const banner = container.querySelector('#res-alert-banner');
    try {
      const res = await api.post('/api/v1/research/validate', payload);
      if (banner) {
        banner.classList.remove('hidden', 'bg-red-900/50', 'border-red-700', 'text-red-300', 'bg-emerald-900/50', 'border-emerald-700', 'text-emerald-300');
        if (res.valid) {
          banner.classList.add('bg-emerald-900/50', 'border', 'border-emerald-700', 'text-emerald-300');
          banner.innerHTML = `✓ Config Validated! ${res.summary}`;
        } else {
          banner.classList.add('bg-red-900/50', 'border', 'border-red-700', 'text-red-300');
          banner.innerHTML = `⚠ Validation Errors: ${res.errors.join(' | ')}`;
        }
      }
    } catch (err) {
      if (banner) {
        banner.classList.remove('hidden');
        banner.classList.add('bg-red-900/50', 'border', 'border-red-700', 'text-red-300');
        banner.textContent = `Validation Error: ${err.message}`;
      }
    }
  });

  // Action: Start Research (Launches REAL Execution Engine Job)
  container.querySelector('#btn-start-research')?.addEventListener('click', async () => {
    const payload = getPayload(container, parameters);
    const execPanel = container.querySelector('#res-execution-panel');
    const logBox = container.querySelector('#exec-log-box');
    const banner = container.querySelector('#res-alert-banner');

    try {
      const res = await api.post('/api/v1/research/submit', payload);
      currentJobId = res.job_id;

      if (execPanel) execPanel.classList.remove('hidden');
      const jobIdEl = container.querySelector('#exec-job-id');
      const statusBadge = container.querySelector('#exec-status-badge');
      if (jobIdEl) jobIdEl.textContent = res.job_id;
      if (statusBadge) statusBadge.textContent = res.status;

      if (logBox) {
        logBox.innerHTML += `<div class="text-emerald-400">[SUBMIT] Job ${res.job_id} queued! ${res.message}</div>`;
      }
      if (banner) {
        banner.classList.remove('hidden');
        banner.classList.add('bg-emerald-900/50', 'border', 'border-emerald-700', 'text-emerald-300');
        banner.textContent = `🚀 Job ${res.job_id} active. Streaming live progress...`;
      }
    } catch (err) {
      if (banner) {
        banner.classList.remove('hidden');
        banner.classList.add('bg-red-900/50', 'border', 'border-red-700', 'text-red-300');
        banner.textContent = `Error Launching Job: ${err.message}`;
      }
    }
  });

  // Action: Cancel Job
  container.querySelector('#btn-cancel-job')?.addEventListener('click', async () => {
    if (!currentJobId) return;
    try {
      await api.post(`/api/v1/research/jobs/${currentJobId}/cancel`);
      const logBox = container.querySelector('#exec-log-box');
      if (logBox) logBox.innerHTML += `<div class="text-red-400">[CANCEL] Cancellation requested for ${currentJobId}</div>`;
    } catch (err) {
      console.error(err);
    }
  });

  // WebSocket Live Event Listener
  const wsUnsub = wsClient.subscribe((event, data) => {
    if (event === 'research_progress' && data.job_id === currentJobId) {
      const stageEl = container.querySelector('#exec-stage-name');
      const statusBadge = container.querySelector('#exec-status-badge');
      const completedEl = container.querySelector('#exec-completed-count');
      const totalEl = container.querySelector('#exec-total-count');
      const barEl = container.querySelector('#exec-progress-bar');
      const elapsedEl = container.querySelector('#exec-elapsed-time');
      const remainingEl = container.querySelector('#exec-remaining-time');
      const sharpeEl = container.querySelector('#exec-latest-sharpe');
      const ddEl = container.querySelector('#exec-latest-dd');
      const logBox = container.querySelector('#exec-log-box');

      if (stageEl) stageEl.textContent = data.stage;
      if (statusBadge) statusBadge.textContent = data.status;
      if (completedEl) completedEl.textContent = data.completed;
      if (totalEl) totalEl.textContent = data.total;

      const pct = data.total > 0 ? Math.min(100, Math.round((data.completed / data.total) * 100)) : 0;
      if (barEl) barEl.style.width = `${pct}%`;

      if (elapsedEl) elapsedEl.textContent = `${data.elapsed}s`;
      if (remainingEl) remainingEl.textContent = `${data.remaining}s`;

      if (data.latest_result) {
        if (sharpeEl) sharpeEl.textContent = data.latest_result.sharpe_ratio;
        if (ddEl) ddEl.textContent = `${data.latest_result.max_drawdown}%`;
        if (logBox) {
          logBox.innerHTML += `<div>[${data.stage}] Exp ${data.completed}/${data.total}: Sharpe ${data.latest_result.sharpe_ratio}, DD ${data.latest_result.max_drawdown}%</div>`;
          logBox.scrollTop = logBox.scrollHeight;
        }
      }

      if (data.stage === 'COMPLETE') {
        if (statusBadge) {
          statusBadge.textContent = 'COMPLETE';
          statusBadge.className = 'px-2.5 py-0.5 rounded text-xs font-mono font-bold bg-emerald-900/60 text-emerald-300 border border-emerald-700/60';
        }
        if (logBox) logBox.innerHTML += `<div class="text-emerald-400 font-bold">[COMPLETE] Job finished cleanly! Finding: ${data.latest_discovery || 'Done.'}</div>`;
      }
    }
  });

  renderParamRows();
  updateSummary();
}

function getPayload(container, parameters) {
  const q = container.querySelector('#res-question')?.value || 'Default Research Question';
  const ds = container.querySelector('#res-dataset-select')?.value || 'DS_000001';
  const st = container.querySelector('#res-strategy-select')?.value || 'MeanReversionStrategy';
  const wf = container.querySelector('#val-wf')?.checked;
  const cpcv = container.querySelector('#val-cpcv')?.checked;
  const mc = container.querySelector('#val-mc')?.checked;
  const maxExp = parseInt(container.querySelector('#budget-max-exp')?.value || '10');
  const runtime = parseInt(container.querySelector('#budget-runtime')?.value || '3600');
  const seed = parseInt(container.querySelector('#budget-seed')?.value || '42');
  const priority = container.querySelector('#budget-priority')?.value || 'NORMAL';

  const vals = [];
  if (wf) vals.push('Walk Forward');
  if (cpcv) vals.push('CPCV');
  if (mc) vals.push('Monte Carlo');

  return {
    question: q,
    dataset_id: ds,
    strategy_name: st,
    validation_methods: vals,
    max_experiments: maxExp,
    max_runtime_seconds: runtime,
    random_seed: seed,
    priority: priority,
    parameters: parameters
  };
}
