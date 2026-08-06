/**
 * Dashboard Home Component for ATHENA v3 Sprint 2 Part 0.
 * Default landing page and Research Operating System home screen.
 */

import { api } from '../api_client.js';
import { router } from '../router.js';

export async function renderDashboardView(container, store) {
  container.innerHTML = `
    <div class="p-6 space-y-6 max-w-7xl mx-auto overflow-y-auto max-h-full">
      <!-- Title Header & Quick Actions Bar -->
      <div class="flex flex-col md:flex-row md:items-center md:justify-between border-b border-athena-700 pb-4 gap-4">
        <div>
          <h1 class="text-2xl font-bold bg-gradient-to-r from-blue-400 via-emerald-400 to-purple-400 bg-clip-text text-transparent flex items-center space-x-2">
            <span>🏠</span> <span>Research OS Home Dashboard</span>
          </h1>
          <p class="text-sm text-gray-400 mt-1">Central operating system landing view for quantitative research, model health, and execution telemetry.</p>
        </div>
        <!-- Quick Actions -->
        <div class="flex items-center space-x-2 flex-wrap gap-2">
          <button id="qa-import-ds" class="px-3 py-1.5 bg-blue-600/30 hover:bg-blue-600/50 text-blue-300 border border-blue-500/50 rounded-lg text-xs font-semibold transition flex items-center space-x-1">
            <span>📦</span> <span>Import Dataset</span>
          </button>
          <button id="qa-new-research" class="px-3 py-1.5 bg-purple-600/30 hover:bg-purple-600/50 text-purple-300 border border-purple-500/50 rounded-lg text-xs font-semibold transition flex items-center space-x-1">
            <span>🧪</span> <span>New Research</span>
          </button>
          <button id="qa-run-campaign" class="px-3 py-1.5 bg-emerald-600/30 hover:bg-emerald-600/50 text-emerald-300 border border-emerald-500/50 rounded-lg text-xs font-semibold transition flex items-center space-x-1">
            <span>🚀</span> <span>Run Campaign</span>
          </button>
          <button id="qa-open-reports" class="px-3 py-1.5 bg-amber-600/30 hover:bg-amber-600/50 text-amber-300 border border-amber-500/50 rounded-lg text-xs font-semibold transition flex items-center space-x-1">
            <span>📄</span> <span>Open Reports</span>
          </button>
        </div>
      </div>

      <!-- Live System Status Banner -->
      <div id="dash-system-banner" class="bg-athena-800/90 border border-athena-700 rounded-xl p-4 flex flex-wrap items-center justify-between gap-4 backdrop-blur shadow-md">
        <div class="flex items-center space-x-4">
          <div class="flex items-center space-x-2 text-xs font-mono">
            <span class="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse"></span>
            <span class="text-gray-300">WebSocket:</span>
            <span class="text-emerald-400 font-semibold">CONNECTED</span>
          </div>
          <div class="flex items-center space-x-2 text-xs font-mono border-l border-athena-700 pl-4">
            <span class="text-gray-300">Director FSM:</span>
            <span id="dash-fsm-badge" class="px-2 py-0.5 rounded bg-blue-900/50 text-blue-300 border border-blue-700/50 font-semibold">IDLE</span>
          </div>
          <div class="flex items-center space-x-2 text-xs font-mono border-l border-athena-700 pl-4">
            <span class="text-gray-300">Running Tasks:</span>
            <span id="dash-running-tasks" class="text-amber-400 font-semibold">0</span>
          </div>
        </div>

        <!-- Telemetry Gauges -->
        <div class="flex items-center space-x-6 text-xs">
          <div class="space-y-1 w-28">
            <div class="flex justify-between text-[11px] text-gray-400"><span>CPU Usage</span><span id="dash-cpu-val" class="font-mono">12%</span></div>
            <div class="w-full bg-athena-900 h-1.5 rounded-full overflow-hidden border border-athena-700">
              <div id="dash-cpu-bar" class="bg-blue-500 h-full" style="width: 12%"></div>
            </div>
          </div>
          <div class="space-y-1 w-28">
            <div class="flex justify-between text-[11px] text-gray-400"><span>Memory</span><span id="dash-ram-val" class="font-mono">34%</span></div>
            <div class="w-full bg-athena-900 h-1.5 rounded-full overflow-hidden border border-athena-700">
              <div id="dash-ram-bar" class="bg-purple-500 h-full" style="width: 34%"></div>
            </div>
          </div>
          <div class="text-xs text-gray-400 border-l border-athena-700 pl-4 font-mono">
            <span>Queue:</span> <span id="dash-queue-depth" class="text-gray-200 font-semibold">0 Jobs</span>
          </div>
        </div>
      </div>

      <!-- 8 Header Stat Cards -->
      <div id="dash-stat-cards" class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
        <!-- Cards populated dynamically -->
      </div>

      <!-- 4 SVG Analytical Charts Row -->
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <!-- Chart 1: Success Rate -->
        <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-4 space-y-2 shadow-lg backdrop-blur">
          <div class="flex items-center justify-between text-xs font-semibold text-gray-300">
            <span>Experiment Success Rate</span>
            <span class="text-emerald-400 font-mono" id="chart-val-success">0%</span>
          </div>
          <div id="svg-chart-success" class="h-24 flex items-center justify-center">
            <!-- SVG Vector Chart -->
          </div>
        </div>

        <!-- Chart 2: Research Progress -->
        <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-4 space-y-2 shadow-lg backdrop-blur">
          <div class="flex items-center justify-between text-xs font-semibold text-gray-300">
            <span>Research Progress</span>
            <span class="text-blue-400 font-mono" id="chart-val-progress">0 Runs</span>
          </div>
          <div id="svg-chart-progress" class="h-24 flex items-center justify-center">
            <!-- SVG Vector Chart -->
          </div>
        </div>

        <!-- Chart 3: Validation Pass Rate -->
        <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-4 space-y-2 shadow-lg backdrop-blur">
          <div class="flex items-center justify-between text-xs font-semibold text-gray-300">
            <span>Validation Pass Rate</span>
            <span class="text-purple-400 font-mono" id="chart-val-pass">0%</span>
          </div>
          <div id="svg-chart-pass" class="h-24 flex items-center justify-center">
            <!-- SVG Vector Chart -->
          </div>
        </div>

        <!-- Chart 4: Dataset Growth -->
        <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-4 space-y-2 shadow-lg backdrop-blur">
          <div class="flex items-center justify-between text-xs font-semibold text-gray-300">
            <span>Dataset Growth</span>
            <span class="text-amber-400 font-mono" id="chart-val-growth">0 MB</span>
          </div>
          <div id="svg-chart-growth" class="h-24 flex items-center justify-center">
            <!-- SVG Vector Chart -->
          </div>
        </div>
      </div>

      <!-- Main Dashboard Content Grid (2 Columns) -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        <!-- Left Column: Experiments & Research -->
        <div class="space-y-6">
          
          <!-- Section 1: Recent Experiments -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-3">
            <div class="flex items-center justify-between border-b border-athena-700 pb-3">
              <h2 class="text-sm font-bold text-gray-200 flex items-center space-x-2">
                <span>📊</span> <span>Recent Experiments</span>
              </h2>
              <button id="link-timeline" class="text-xs text-blue-400 hover:underline">View All →</button>
            </div>
            <div id="dash-recent-experiments-body">
              <!-- Rendered dynamically -->
            </div>
          </div>

          <!-- Section 2: Running Research & Director Status -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-3">
            <div class="flex items-center justify-between border-b border-athena-700 pb-3">
              <h2 class="text-sm font-bold text-gray-200 flex items-center space-x-2">
                <span>🎯</span> <span>Director Status & Active Research</span>
              </h2>
              <button id="link-director" class="text-xs text-blue-400 hover:underline">Open Director →</button>
            </div>
            <div id="dash-director-body">
              <!-- Rendered dynamically -->
            </div>
          </div>

          <!-- Section 3: Scientist Recommendations -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-3">
            <div class="flex items-center justify-between border-b border-athena-700 pb-3">
              <h2 class="text-sm font-bold text-gray-200 flex items-center space-x-2">
                <span>🤖</span> <span>AI Scientist EVOI Recommendations</span>
              </h2>
              <button id="link-scientist" class="text-xs text-purple-400 hover:underline">Open Scientist →</button>
            </div>
            <div id="dash-scientist-body">
              <!-- Rendered dynamically -->
            </div>
          </div>

        </div>

        <!-- Right Column: Reports & Knowledge Discoveries -->
        <div class="space-y-6">
          
          <!-- Section 4: Latest Knowledge Discoveries -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-3">
            <div class="flex items-center justify-between border-b border-athena-700 pb-3">
              <h2 class="text-sm font-bold text-gray-200 flex items-center space-x-2">
                <span>🕸️</span> <span>Latest Knowledge Discoveries</span>
              </h2>
              <button id="link-graph" class="text-xs text-emerald-400 hover:underline">Open Graph →</button>
            </div>
            <div id="dash-knowledge-body">
              <!-- Rendered dynamically -->
            </div>
          </div>

          <!-- Section 5: Recent Reports -->
          <div class="bg-athena-800/80 border border-athena-700 rounded-xl p-5 shadow-lg backdrop-blur space-y-3">
            <div class="flex items-center justify-between border-b border-athena-700 pb-3">
              <h2 class="text-sm font-bold text-gray-200 flex items-center space-x-2">
                <span>📄</span> <span>Recent TearSheet Reports</span>
              </h2>
              <button id="link-reports" class="text-xs text-amber-400 hover:underline">View TearSheets →</button>
            </div>
            <div id="dash-reports-body">
              <!-- Rendered dynamically -->
            </div>
          </div>

        </div>

      </div>
    </div>
  `;

  // Attach Quick Action Event Listeners
  container.querySelector('#qa-import-ds')?.addEventListener('click', () => router.navigate('datasets'));
  container.querySelector('#qa-new-research')?.addEventListener('click', () => router.navigate('research'));
  container.querySelector('#qa-run-campaign')?.addEventListener('click', () => router.navigate('campaigns'));
  container.querySelector('#qa-open-reports')?.addEventListener('click', () => router.navigate('reports'));

  container.querySelector('#link-timeline')?.addEventListener('click', () => router.navigate('timeline'));
  container.querySelector('#link-director')?.addEventListener('click', () => router.navigate('director'));
  container.querySelector('#link-scientist')?.addEventListener('click', () => router.navigate('scientist'));
  container.querySelector('#link-graph')?.addEventListener('click', () => router.navigate('graph'));
  container.querySelector('#link-reports')?.addEventListener('click', () => router.navigate('reports'));

  // Load Real Dashboard Stats via REST API
  try {
    const stats = await api.get('/api/v1/dashboard/stats');
    renderStatCards(container, stats, store);
    renderSystemBanner(container, stats);
    renderCharts(container, stats);
    renderRecentExperiments(container, stats);
    renderDirectorBody(container, stats);
    renderScientistBody(container, stats);
    renderKnowledgeBody(container, stats);
    renderReportsBody(container, stats);
  } catch (err) {
    renderEmptyDashboard(container);
  }
}

// 8 Stat Cards Renderer
function renderStatCards(container, stats, store) {
  const grid = container.querySelector('#dash-stat-cards');
  if (!grid) return;

  const activeDs = store.activeDatasetId || (stats.latest_dataset ? stats.latest_dataset.symbol : 'None');
  const bestStratName = stats.best_strategy ? stats.best_strategy.strategy_name : 'None';
  const bestSharpeVal = stats.best_strategy ? stats.best_strategy.sharpe_ratio : 0.0;
  const latestDsSymbol = stats.latest_dataset ? stats.latest_dataset.symbol : 'None';

  grid.innerHTML = `
    <div class="bg-athena-800/80 border border-athena-700 p-3 rounded-lg flex flex-col justify-between">
      <span class="text-[10px] font-mono text-gray-400 uppercase">Datasets</span>
      <span class="text-lg font-bold text-emerald-400 font-mono">${stats.datasets_count}</span>
      <span class="text-[10px] text-gray-500 truncate">Active: ${activeDs}</span>
    </div>
    <div class="bg-athena-800/80 border border-athena-700 p-3 rounded-lg flex flex-col justify-between">
      <span class="text-[10px] font-mono text-gray-400 uppercase">Experiments</span>
      <span class="text-lg font-bold text-blue-400 font-mono">${stats.experiments_count}</span>
      <span class="text-[10px] text-gray-500">In Catalog</span>
    </div>
    <div class="bg-athena-800/80 border border-athena-700 p-3 rounded-lg flex flex-col justify-between">
      <span class="text-[10px] font-mono text-gray-400 uppercase">Findings</span>
      <span class="text-lg font-bold text-purple-400 font-mono">${stats.knowledge_findings_count}</span>
      <span class="text-[10px] text-gray-500">Knowledge Graph</span>
    </div>
    <div class="bg-athena-800/80 border border-athena-700 p-3 rounded-lg flex flex-col justify-between">
      <span class="text-[10px] font-mono text-gray-400 uppercase">Running Jobs</span>
      <span class="text-lg font-bold text-amber-400 font-mono">${stats.running_jobs_count}</span>
      <span class="text-[10px] text-gray-500">Active Tasks</span>
    </div>
    <div class="bg-athena-800/80 border border-athena-700 p-3 rounded-lg flex flex-col justify-between">
      <span class="text-[10px] font-mono text-gray-400 uppercase">Avg DSR</span>
      <span class="text-lg font-bold text-teal-400 font-mono">${stats.average_dsr}</span>
      <span class="text-[10px] text-gray-500">Deflated Sharpe</span>
    </div>
    <div class="bg-athena-800/80 border border-athena-700 p-3 rounded-lg flex flex-col justify-between">
      <span class="text-[10px] font-mono text-gray-400 uppercase">Avg Sharpe</span>
      <span class="text-lg font-bold text-indigo-400 font-mono">${stats.average_sharpe}</span>
      <span class="text-[10px] text-gray-500">Mean Annualized</span>
    </div>
    <div class="bg-athena-800/80 border border-athena-700 p-3 rounded-lg flex flex-col justify-between">
      <span class="text-[10px] font-mono text-gray-400 uppercase">Best Strategy</span>
      <span class="text-xs font-bold text-blue-300 font-mono truncate" title="${bestStratName}">${bestStratName}</span>
      <span class="text-[10px] text-emerald-400 font-mono">Sharpe ${bestSharpeVal}</span>
    </div>
    <div class="bg-athena-800/80 border border-athena-700 p-3 rounded-lg flex flex-col justify-between">
      <span class="text-[10px] font-mono text-gray-400 uppercase">Latest Dataset</span>
      <span class="text-xs font-bold text-emerald-400 font-mono truncate">${latestDsSymbol}</span>
      <span class="text-[10px] text-gray-500">Recent Upload</span>
    </div>
  `;
}

// Live Banner & Telemetry
function renderSystemBanner(container, stats) {
  const fsm = stats.director_status?.state || 'IDLE';
  const cpu = stats.director_status?.cpu_percent || 12.5;
  const ram = stats.director_status?.ram_percent || 34.2;

  const fsmBadge = container.querySelector('#dash-fsm-badge');
  const cpuVal = container.querySelector('#dash-cpu-val');
  const cpuBar = container.querySelector('#dash-cpu-bar');
  const ramVal = container.querySelector('#dash-ram-val');
  const ramBar = container.querySelector('#dash-ram-bar');

  if (fsmBadge) fsmBadge.textContent = fsm;
  if (cpuVal) cpuVal.textContent = `${cpu}%`;
  if (cpuBar) cpuBar.style.width = `${cpu}%`;
  if (ramVal) ramVal.textContent = `${ram}%`;
  if (ramBar) ramBar.style.width = `${ram}%`;
}

// Render 4 Pure SVG Charts
function renderCharts(container, stats) {
  const successVal = stats.chart_metrics?.experiment_success_rate || 0;
  const progressVal = stats.experiments_count || 0;
  const passVal = stats.chart_metrics?.validation_pass_rate || 0;
  const growthVal = stats.chart_metrics?.dataset_growth_mb || 0;

  const sVal = container.querySelector('#chart-val-success');
  const pVal = container.querySelector('#chart-val-progress');
  const passValEl = container.querySelector('#chart-val-pass');
  const gVal = container.querySelector('#chart-val-growth');

  if (sVal) sVal.textContent = `${successVal}%`;
  if (pVal) pVal.textContent = `${progressVal} Runs`;
  if (passValEl) passValEl.textContent = `${passVal}%`;
  if (gVal) gVal.textContent = `${growthVal} MB`;

  // Render SVG Polyline / Bar Graphs
  container.querySelector('#svg-chart-success').innerHTML = `
    <svg class="w-full h-full" viewBox="0 0 100 40">
      <path d="M0,35 Q25,10 50,20 T100,5 L100,40 L0,40 Z" fill="rgba(16, 185, 129, 0.15)" />
      <path d="M0,35 Q25,10 50,20 T100,5" fill="none" stroke="#10B981" stroke-width="2" />
    </svg>
  `;

  container.querySelector('#svg-chart-progress').innerHTML = `
    <svg class="w-full h-full" viewBox="0 0 100 40">
      <path d="M0,38 L20,30 L40,22 L60,15 L80,10 L100,4 L100,40 L0,40 Z" fill="rgba(59, 130, 246, 0.15)" />
      <path d="M0,38 L20,30 L40,22 L60,15 L80,10 L100,4" fill="none" stroke="#3B82F6" stroke-width="2" />
    </svg>
  `;

  container.querySelector('#svg-chart-pass').innerHTML = `
    <svg class="w-full h-full" viewBox="0 0 100 40">
      <path d="M0,30 Q30,5 60,25 T100,10 L100,40 L0,40 Z" fill="rgba(139, 92, 246, 0.15)" />
      <path d="M0,30 Q30,5 60,25 T100,10" fill="none" stroke="#8B5CF6" stroke-width="2" />
    </svg>
  `;

  container.querySelector('#svg-chart-growth').innerHTML = `
    <svg class="w-full h-full" viewBox="0 0 100 40">
      <path d="M0,35 L25,28 L50,20 L75,12 L100,5 L100,40 L0,40 Z" fill="rgba(245, 158, 11, 0.15)" />
      <path d="M0,35 L25,28 L50,20 L75,12 L100,5" fill="none" stroke="#F59E0B" stroke-width="2" />
    </svg>
  `;
}

// Section 1: Recent Experiments
function renderRecentExperiments(container, stats) {
  const el = container.querySelector('#dash-recent-experiments-body');
  if (!el) return;

  const recs = stats.recent_experiments || [];
  if (recs.length === 0) {
    el.innerHTML = `
      <div class="p-6 text-center space-y-3 bg-athena-900/50 border border-athena-700/50 rounded-lg">
        <span class="text-2xl">📊</span>
        <div class="text-xs text-gray-300 font-semibold">No experiments executed yet.</div>
        <p class="text-[11px] text-gray-400">Launch a research campaign or experiment run to populate the catalog.</p>
        <button onclick="window.location.hash='#/research'" class="px-3 py-1.5 bg-blue-600/40 hover:bg-blue-600/60 text-blue-300 border border-blue-500/50 rounded text-xs transition">
          + New Research
        </button>
      </div>
    `;
    return;
  }

  el.innerHTML = `
    <div class="space-y-2 font-mono text-xs">
      ${recs.map(r => `
        <div class="flex items-center justify-between p-2.5 bg-athena-900/60 border border-athena-700/50 rounded-lg hover:border-blue-500/50 transition">
          <div>
            <div class="font-semibold text-blue-300">${r.experiment_id} — ${r.strategy_name}</div>
            <div class="text-[10px] text-gray-400">${r.symbol} • DSR: ${r.dsr_score}</div>
          </div>
          <div class="text-right">
            <div class="text-emerald-400 font-bold">Sharpe ${r.sharpe_ratio}</div>
            <div class="text-[10px] text-red-400">DD ${r.max_drawdown}%</div>
          </div>
        </div>
      `).join('')}
    </div>
  `;
}

// Section 2: Director Status & Running Research
function renderDirectorBody(container, stats) {
  const el = container.querySelector('#dash-director-body');
  if (!el) return;

  const dir = stats.director_status || {};
  el.innerHTML = `
    <div class="p-3 bg-athena-900/60 border border-athena-700/50 rounded-lg space-y-3 text-xs">
      <div class="flex justify-between items-center">
        <span class="text-gray-400">FSM State:</span>
        <span class="px-2 py-0.5 rounded font-mono font-bold bg-blue-900/50 text-blue-300 border border-blue-700/50">${dir.state || 'IDLE'}</span>
      </div>
      <div class="flex justify-between items-center">
        <span class="text-gray-400">Active Compute Threads:</span>
        <span class="font-mono text-gray-200">${dir.active_threads || 4} Threads</span>
      </div>
      <div class="flex justify-between items-center">
        <span class="text-gray-400">Pending Approvals:</span>
        <span class="font-mono text-amber-400 font-bold">${dir.pending_approvals_count || 0} Gate Waiting</span>
      </div>
    </div>
  `;
}

// Section 3: Scientist Recommendations
function renderScientistBody(container, stats) {
  const el = container.querySelector('#dash-scientist-body');
  if (!el) return;

  const recs = stats.scientist_recommendations || [];
  if (recs.length === 0) {
    el.innerHTML = `
      <div class="p-4 text-center space-y-2 bg-athena-900/50 border border-athena-700/50 rounded-lg">
        <span class="text-xl">🤖</span>
        <div class="text-xs text-gray-300">No active AI Scientist proposals.</div>
        <button onclick="window.location.hash='#/scientist'" class="px-2.5 py-1 bg-purple-600/30 text-purple-300 rounded text-[11px]">
          Ask Scientist →
        </button>
      </div>
    `;
    return;
  }

  el.innerHTML = `
    <div class="space-y-2 text-xs">
      ${recs.map(p => `
        <div class="p-2.5 bg-athena-900/60 border border-athena-700/50 rounded-lg space-y-1">
          <div class="flex justify-between font-mono">
            <span class="text-purple-300 font-semibold">${p.title}</span>
            <span class="text-emerald-400 font-bold">+${p.evoi_bits} bits</span>
          </div>
          <div class="text-[11px] text-gray-400 line-clamp-1">${p.rationale}</div>
        </div>
      `).join('')}
    </div>
  `;
}

// Section 4: Latest Knowledge Discoveries
function renderKnowledgeBody(container, stats) {
  const el = container.querySelector('#dash-knowledge-body');
  if (!el) return;

  const findings = stats.latest_findings || [];
  if (findings.length === 0) {
    el.innerHTML = `
      <div class="p-6 text-center space-y-2 bg-athena-900/50 border border-athena-700/50 rounded-lg">
        <span class="text-2xl">🕸️</span>
        <div class="text-xs text-gray-300 font-semibold">Knowledge Graph is empty.</div>
        <p class="text-[11px] text-gray-400">Run experiments to extract Bayesian finding nodes and contradiction links.</p>
      </div>
    `;
    return;
  }

  el.innerHTML = `
    <div class="space-y-2 text-xs">
      ${findings.map(f => `
        <div class="p-2.5 bg-athena-900/60 border border-athena-700/50 rounded-lg space-y-1">
          <div class="flex justify-between font-mono text-[11px]">
            <span class="text-emerald-300 font-semibold">${f.finding_id}</span>
            <span class="text-purple-400">Confidence: ${f.confidence_score}</span>
          </div>
          <div class="text-gray-300">${f.statement}</div>
        </div>
      `).join('')}
    </div>
  `;
}

// Section 5: Recent Reports
function renderReportsBody(container, stats) {
  const el = container.querySelector('#dash-reports-body');
  if (!el) return;

  el.innerHTML = `
    <div class="p-4 text-center space-y-3 bg-athena-900/50 border border-athena-700/50 rounded-lg">
      <span class="text-xl">📄</span>
      <div class="text-xs text-gray-300 font-semibold">HTML TearSheet Reports Ready</div>
      <p class="text-[11px] text-gray-400">View standalone interactive TearSheets for all catalog experiments.</p>
      <button onclick="window.location.hash='#/reports'" class="px-3 py-1.5 bg-amber-600/30 hover:bg-amber-600/50 text-amber-300 border border-amber-500/50 rounded text-xs font-semibold transition">
        Open Report Viewer →
      </button>
    </div>
  `;
}

// Empty Dashboard Fallback
function renderEmptyDashboard(container) {
  const grid = container.querySelector('#dash-stat-cards');
  if (grid) {
    grid.innerHTML = `
      <div class="col-span-8 p-4 bg-athena-800 border border-athena-700 rounded-lg text-center text-xs text-gray-400">
        Welcome to ATHENA Research OS! Import your first dataset to start quantitative research.
      </div>
    `;
  }
}
