/**
 * Module 8: Report Viewer Component (ENG-21 / BLK-02).
 * Markdown teardowns, tearsheets, and interactive report rendering wired to live endpoints.
 */

import { api } from '../api_client.js';

export function renderReportsView(container, store) {
  container.innerHTML = `
    <div class="space-y-6 max-w-7xl mx-auto">
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-4 border-b border-athena-700 gap-3">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>📄</span> <span>Report & Tearsheet Viewer</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Rendered research teardowns, tearsheets, statistical validation summaries, and executive reports.</p>
        </div>
        <div class="flex items-center space-x-2">
          <button id="btn-toggle-markdown" class="px-3 py-1.5 bg-blue-600 text-white rounded text-xs font-semibold transition">
            Markdown Report
          </button>
          <button id="btn-toggle-tearsheet" class="px-3 py-1.5 bg-athena-800 hover:bg-athena-700 text-gray-300 border border-athena-600 rounded text-xs font-semibold transition">
            HTML Tearsheet
          </button>
        </div>
      </div>

      <!-- Experiment Selection Bar -->
      <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div class="flex items-center space-x-3 flex-1">
          <label for="report-exp-select" class="text-xs font-bold text-gray-300 whitespace-nowrap">Select Experiment:</label>
          <select id="report-exp-select" class="bg-athena-900 border border-athena-700 rounded px-3 py-1.5 text-xs text-gray-100 font-mono focus:outline-none focus:border-blue-500 w-full sm:max-w-md">
            <option value="">Loading experiments...</option>
          </select>
        </div>
        <div id="report-actions" class="flex items-center space-x-2 hidden">
          <button id="btn-download-report" class="px-3 py-1.5 bg-athena-700 hover:bg-athena-600 text-gray-200 rounded text-xs transition flex items-center space-x-1">
            <span>⬇️</span> <span>Download Report</span>
          </button>
        </div>
      </div>

      <!-- Report View Body -->
      <div id="report-content-container" class="bg-athena-800 rounded-lg border border-athena-700 p-6 min-h-[400px]">
        <div id="report-loading-state" class="text-center py-16 text-gray-400 space-y-2">
          <div class="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-blue-400"></div>
          <p class="text-xs">Loading experiment reports...</p>
        </div>
      </div>
    </div>
  `;

  const expSelect = container.querySelector('#report-exp-select');
  const contentContainer = container.querySelector('#report-content-container');
  const btnMarkdown = container.querySelector('#btn-toggle-markdown');
  const btnTearsheet = container.querySelector('#btn-toggle-tearsheet');
  const reportActions = container.querySelector('#report-actions');
  const btnDownload = container.querySelector('#btn-download-report');

  let currentFormat = 'markdown'; // 'markdown' | 'tearsheet'
  let currentReportData = '';
  let experimentsList = [];

  const updateFormatButtons = () => {
    if (currentFormat === 'markdown') {
      btnMarkdown.className = 'px-3 py-1.5 bg-blue-600 text-white rounded text-xs font-semibold transition';
      btnTearsheet.className = 'px-3 py-1.5 bg-athena-800 hover:bg-athena-700 text-gray-300 border border-athena-600 rounded text-xs font-semibold transition';
    } else {
      btnMarkdown.className = 'px-3 py-1.5 bg-athena-800 hover:bg-athena-700 text-gray-300 border border-athena-600 rounded text-xs font-semibold transition';
      btnTearsheet.className = 'px-3 py-1.5 bg-blue-600 text-white rounded text-xs font-semibold transition';
    }
  };

  const loadReportForExperiment = async (expId) => {
    if (!expId) {
      contentContainer.innerHTML = `
        <div class="text-center py-16 text-gray-400 space-y-2">
          <span class="text-3xl block">📄</span>
          <p class="text-sm font-medium">Select an experiment to view its report or tearsheet</p>
        </div>
      `;
      reportActions.classList.add('hidden');
      return;
    }

    contentContainer.innerHTML = `
      <div class="text-center py-16 text-gray-400 space-y-2">
        <div class="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-blue-400"></div>
        <p class="text-xs">Loading ${currentFormat === 'markdown' ? 'Markdown report' : 'HTML tearsheet'} for ${expId}...</p>
      </div>
    `;

    try {
      if (currentFormat === 'markdown') {
        const res = await fetch(`/api/v1/reports/markdown/${encodeURIComponent(expId)}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`);
        const mdText = await res.text();
        currentReportData = mdText;

        contentContainer.innerHTML = `
          <div class="space-y-4">
            <div class="flex items-center justify-between border-b border-athena-700 pb-2">
              <span class="text-xs font-bold text-gray-300">Executive Report (${expId})</span>
              <span class="text-[11px] font-mono text-gray-500">Format: Markdown</span>
            </div>
            <pre class="bg-athena-900 p-4 rounded border border-athena-700 font-mono text-xs text-gray-200 whitespace-pre-wrap overflow-x-auto leading-relaxed">${escapeHtml(mdText)}</pre>
          </div>
        `;
        reportActions.classList.remove('hidden');
      } else {
        const res = await fetch(`/api/v1/reports/tearsheet/${encodeURIComponent(expId)}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`);
        const htmlText = await res.text();
        currentReportData = htmlText;

        contentContainer.innerHTML = `
          <div class="space-y-4">
            <div class="flex items-center justify-between border-b border-athena-700 pb-2">
              <span class="text-xs font-bold text-gray-300">Visual Tearsheet (${expId})</span>
              <span class="text-[11px] font-mono text-gray-500">Format: Standalone HTML</span>
            </div>
            <iframe id="tearsheet-frame" sandbox="allow-same-origin" class="w-full h-[600px] rounded border border-athena-700 bg-athena-950"></iframe>
          </div>
        `;
        const frame = contentContainer.querySelector('#tearsheet-frame');
        if (frame) {
          frame.srcdoc = htmlText;
        }
        reportActions.classList.remove('hidden');
      }
    } catch (err) {
      contentContainer.innerHTML = `
        <div class="p-6 bg-red-900/30 border border-red-700 text-red-300 rounded space-y-2">
          <span class="font-bold text-sm block">Failed to Load Report</span>
          <p class="text-xs">${err.message}</p>
          <p class="text-[11px] text-gray-400">Ensure the experiment completed and generated artifacts in artifacts/${expId}/.</p>
        </div>
      `;
      reportActions.classList.add('hidden');
    }
  };

  const loadExperiments = async () => {
    try {
      const res = await api.get('/api/v1/experiments?page=1&page_size=100');
      experimentsList = res.items || [];

      if (experimentsList.length === 0) {
        expSelect.innerHTML = `<option value="">No experiments recorded</option>`;
        contentContainer.innerHTML = `
          <div class="text-center py-16 text-gray-400 space-y-2">
            <span class="text-3xl block">📊</span>
            <p class="text-sm font-medium">No experiments found in catalog</p>
            <p class="text-xs text-gray-500">Execute research pipelines or campaigns to generate research reports.</p>
          </div>
        `;
        return;
      }

      expSelect.innerHTML = `
        <option value="">-- Choose an experiment --</option>
        ${experimentsList.map((e) => `<option value="${e.experiment_id}">${e.experiment_id} — ${e.strategy_name} (${e.symbol} ${e.timeframe})</option>`).join('')}
      `;

      // Auto-select first experiment
      if (experimentsList.length > 0) {
        expSelect.value = experimentsList[0].experiment_id;
        loadReportForExperiment(experimentsList[0].experiment_id);
      }
    } catch (err) {
      expSelect.innerHTML = `<option value="">Failed to load catalog</option>`;
      contentContainer.innerHTML = `
        <div class="p-4 bg-red-900/30 border border-red-700 text-red-300 rounded text-xs">
          Failed to fetch experiment catalog: ${err.message}
        </div>
      `;
    }
  };

  expSelect.addEventListener('change', (e) => {
    loadReportForExperiment(e.target.value);
  });

  btnMarkdown.addEventListener('click', () => {
    if (currentFormat !== 'markdown') {
      currentFormat = 'markdown';
      updateFormatButtons();
      loadReportForExperiment(expSelect.value);
    }
  });

  btnTearsheet.addEventListener('click', () => {
    if (currentFormat !== 'tearsheet') {
      currentFormat = 'tearsheet';
      updateFormatButtons();
      loadReportForExperiment(expSelect.value);
    }
  });

  btnDownload.addEventListener('click', () => {
    const expId = expSelect.value || 'report';
    const ext = currentFormat === 'markdown' ? 'md' : 'html';
    const mime = currentFormat === 'markdown' ? 'text/markdown' : 'text/html';
    const blob = new Blob([currentReportData], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${expId}_${currentFormat}.${ext}`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  });

  function escapeHtml(str) {
    return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  loadExperiments();
}
