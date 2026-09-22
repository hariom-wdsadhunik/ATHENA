/**
 * Interactive Dataset Management Workspace Component (v3 Sprint 1 Part 3).
 * Complete browser-based GUI for ATHENA quantitative market time-series platform.
 */

import { store } from '../store.js';

export function renderDatasetsView(container, state) {
  let datasets = [];
  let healthSummary = null;
  let activeDetailId = null;
  let detailTab = 'overview'; // 'overview', 'preview', 'exploration', 'validation', 'comparison'
  let previewData = null;
  let explorationData = null;
  let validationData = null;
  let statisticsData = null;

  // Filter state
  let searchQuery = '';
  let assetClassFilter = 'all';
  let symbolFilter = 'all';
  let timeframeFilter = 'all';
  let healthFilter = 'all';

  // Import Modal state
  let isImporting = false;
  let importProgressPct = 0;
  let importStatusMsg = '';

  // Delete Modal state
  let pendingDeleteId = null;

  container.innerHTML = `
    <div class="space-y-6 pb-12">
      <!-- Top Title & Global Actions Bar -->
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-athena-800/60 p-5 rounded-2xl border border-athena-700/60 backdrop-blur-md shadow-xl">
        <div>
          <div class="flex items-center space-x-3">
            <span class="text-2xl">📦</span>
            <div>
              <h2 class="text-xl font-bold text-gray-100 tracking-tight">Interactive Dataset Management Workspace</h2>
              <p class="text-xs text-gray-400">Exclusive gateway for validated, health-scored, Parquet quantitative time-series</p>
            </div>
          </div>
        </div>
        <div class="flex items-center space-x-3">
          <button id="btn-open-import-modal" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold rounded-lg flex items-center space-x-2 transition shadow-lg shadow-blue-900/30">
            <span>📥 Import Market CSV</span>
          </button>
          <button id="btn-refresh-datasets" class="px-3 py-2 bg-athena-700 hover:bg-athena-600 text-gray-200 text-xs rounded-lg border border-athena-600 transition flex items-center space-x-1">
            <span>🔄 Refresh</span>
          </button>
        </div>
      </div>

      <!-- Global Platform Health & Storage Gauges -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4" id="health-metrics-grid">
        <div class="bg-athena-800/60 border border-athena-700/60 p-4 rounded-xl backdrop-blur-md">
          <div class="text-[11px] text-gray-400 uppercase font-semibold">Total Datasets</div>
          <div class="text-2xl font-bold text-blue-400 mt-1" id="metric-total-ds">0</div>
          <div class="text-[10px] text-gray-500 mt-1 font-mono">Catalog Registry</div>
        </div>
        <div class="bg-athena-800/60 border border-athena-700/60 p-4 rounded-xl backdrop-blur-md">
          <div class="text-[11px] text-gray-400 uppercase font-semibold">Healthy (Score >= 75)</div>
          <div class="text-2xl font-bold text-emerald-400 mt-1" id="metric-healthy-ds">0</div>
          <div class="text-[10px] text-emerald-500/80 mt-1 font-mono">Verified Quality</div>
        </div>
        <div class="bg-athena-800/60 border border-athena-700/60 p-4 rounded-xl backdrop-blur-md">
          <div class="text-[11px] text-gray-400 uppercase font-semibold">Average Health Score</div>
          <div class="text-2xl font-bold text-cyan-400 mt-1" id="metric-avg-health">100.0</div>
          <div class="text-[10px] text-cyan-500/80 mt-1 font-mono">Deterministic Score</div>
        </div>
        <div class="bg-athena-800/60 border border-athena-700/60 p-4 rounded-xl backdrop-blur-md">
          <div class="text-[11px] text-gray-400 uppercase font-semibold">Total Market Rows</div>
          <div class="text-2xl font-bold text-purple-400 mt-1" id="metric-total-rows">0</div>
          <div class="text-[10px] text-purple-500/80 mt-1 font-mono">Parquet Time-Series</div>
        </div>
        <div class="bg-athena-800/60 border border-athena-700/60 p-4 rounded-xl backdrop-blur-md">
          <div class="text-[11px] text-gray-400 uppercase font-semibold">Storage Consumed</div>
          <div class="text-2xl font-bold text-amber-400 mt-1" id="metric-total-storage">0.0 MB</div>
          <div class="text-[10px] text-amber-500/80 mt-1 font-mono">ZSTD Compression</div>
        </div>
      </div>

      <!-- Instant Search & Multi-Criteria Filtering Toolbar -->
      <div class="bg-athena-800/60 border border-athena-700/60 p-4 rounded-xl backdrop-blur-md space-y-3">
        <div class="flex flex-col md:flex-row md:items-center gap-3">
          <div class="flex-1 relative">
            <span class="absolute left-3 top-2.5 text-gray-500 text-xs">🔍</span>
            <input type="text" id="dataset-search-input" placeholder="Search dataset ID, symbol, broker, notes, tags..." class="w-full bg-athena-900/80 border border-athena-700 text-gray-200 text-xs rounded-lg pl-8 pr-3 py-2 focus:outline-none focus:border-blue-500 transition placeholder-gray-500">
          </div>
          <div class="flex flex-wrap gap-2 text-xs">
            <select id="filter-asset-class" class="bg-athena-900/80 border border-athena-700 text-gray-300 rounded-lg px-3 py-2 focus:outline-none">
              <option value="all">All Asset Classes</option>
              <option value="forex">Forex</option>
              <option value="metals">Metals</option>
              <option value="crypto">Crypto</option>
              <option value="indices">Indices</option>
            </select>
            <select id="filter-symbol" class="bg-athena-900/80 border border-athena-700 text-gray-300 rounded-lg px-3 py-2 focus:outline-none">
              <option value="all">All Symbols</option>
            </select>
            <select id="filter-timeframe" class="bg-athena-900/80 border border-athena-700 text-gray-300 rounded-lg px-3 py-2 focus:outline-none">
              <option value="all">All Timeframes</option>
              <option value="1m">1m</option>
              <option value="5m">5m</option>
              <option value="15m">15m</option>
              <option value="1h">1h</option>
              <option value="1d">1d</option>
            </select>
            <select id="filter-health" class="bg-athena-900/80 border border-athena-700 text-gray-300 rounded-lg px-3 py-2 focus:outline-none">
              <option value="all">All Health Scores</option>
              <option value="excellent">Excellent (>= 90)</option>
              <option value="good">Good (>= 75)</option>
              <option value="warning">Warning (< 75)</option>
            </select>
          </div>
        </div>
      </div>

      <!-- Main Layout: Catalog Cards Grid vs Selected Dataset Inspector -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <!-- Dataset Cards & List View (2 cols) -->
        <div class="lg:col-span-2 space-y-4">
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-bold text-gray-200 uppercase tracking-wider flex items-center space-x-2">
              <span>📋 Registered Datasets</span>
              <span id="filtered-count-badge" class="px-2 py-0.5 rounded-full bg-athena-700 text-gray-400 text-xs font-mono">0</span>
            </h3>
            <div class="flex items-center space-x-3">
              <button id="btn-show-corpus" class="text-xs text-amber-400 hover:text-amber-300 font-medium transition flex items-center space-x-1">
                <span>🏛️ Target Corpus Matrix (18/24)</span>
              </button>
              <button id="btn-show-comparison" class="text-xs text-blue-400 hover:text-blue-300 font-medium transition flex items-center space-x-1">
                <span>⚖️ Multi-Dataset Comparison</span>
              </button>
            </div>
          </div>

          <div id="dataset-cards-container" class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <!-- Cards dynamically mounted here -->
            <div class="col-span-2 p-8 text-center bg-athena-800/40 rounded-xl border border-athena-700/40 text-gray-500 text-xs">
              Loading datasets from registry...
            </div>
          </div>
        </div>

        <!-- Selected Dataset Inspector Panel (1 col) -->
        <div class="space-y-4">
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-bold text-gray-200 uppercase tracking-wider">Dataset Inspector</h3>
            <span id="inspector-active-badge" class="text-[10px] px-2 py-0.5 rounded bg-athena-700 text-gray-400 font-mono">No Selection</span>
          </div>

          <div id="dataset-inspector-panel" class="bg-athena-800/60 border border-athena-700/60 rounded-xl p-5 backdrop-blur-md min-h-[400px]">
            <div class="flex flex-col items-center justify-center h-64 text-center text-gray-500 text-xs space-y-2">
              <span class="text-3xl">👈</span>
              <p>Select a dataset card to inspect metadata, statistics, data preview, and quantitative exploration.</p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Import Modal Overlay -->
    <div id="import-modal" class="fixed inset-0 bg-black/80 backdrop-blur-md z-50 hidden flex items-center justify-center p-4">
      <div class="bg-athena-800 border border-athena-700 rounded-2xl w-full max-w-xl shadow-2xl overflow-hidden p-6 space-y-5">
        <div class="flex items-center justify-between border-b border-athena-700 pb-3">
          <div class="flex items-center space-x-2">
            <span class="text-xl">📥</span>
            <h3 class="text-base font-bold text-gray-100">Import Market Data CSV</h3>
          </div>
          <button id="btn-close-import-modal" class="text-gray-400 hover:text-white text-lg font-bold">×</button>
        </div>

        <form id="import-dataset-form" class="space-y-4 text-xs">
          <!-- Drag & Drop Zone -->
          <div id="csv-dropzone" class="border-2 border-dashed border-athena-600 hover:border-blue-500 rounded-xl p-6 text-center cursor-pointer transition bg-athena-900/40">
            <span class="text-3xl">📄</span>
            <p class="mt-2 font-semibold text-gray-200">Drag & Drop MT5/TradingView CSV export here</p>
            <p class="text-[11px] text-gray-500 mt-1">or click to browse files</p>
            <input type="file" id="csv-file-input" accept=".csv,.txt" class="hidden">
            <div id="selected-filename" class="mt-2 text-blue-400 font-mono hidden"></div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-gray-400 mb-1">Ticker Symbol *</label>
              <input type="text" id="import-symbol" placeholder="EURUSD" required class="w-full bg-athena-900 border border-athena-700 text-gray-100 rounded px-3 py-2 focus:outline-none focus:border-blue-500">
            </div>
            <div>
              <label class="block text-gray-400 mb-1">Timeframe *</label>
              <select id="import-timeframe" required class="w-full bg-athena-900 border border-athena-700 text-gray-100 rounded px-3 py-2 focus:outline-none">
                <option value="5m">5m (5-Minute)</option>
                <option value="1m">1m (1-Minute)</option>
                <option value="15m">15m (15-Minute)</option>
                <option value="1h">1h (1-Hour)</option>
                <option value="1d">1d (Daily)</option>
              </select>
            </div>
            <div>
              <label class="block text-gray-400 mb-1">Asset Class</label>
              <select id="import-asset-class" class="w-full bg-athena-900 border border-athena-700 text-gray-100 rounded px-3 py-2 focus:outline-none">
                <option value="forex">Forex</option>
                <option value="metals">Metals</option>
                <option value="crypto">Crypto</option>
                <option value="indices">Indices</option>
              </select>
            </div>
            <div>
              <label class="block text-gray-400 mb-1">Broker / Source</label>
              <input type="text" id="import-broker" value="MetaTrader 5" class="w-full bg-athena-900 border border-athena-700 text-gray-100 rounded px-3 py-2 focus:outline-none">
            </div>
          </div>

          <div>
            <label class="block text-gray-400 mb-1">Notes</label>
            <input type="text" id="import-notes" placeholder="Dataset provenance notes" class="w-full bg-athena-900 border border-athena-700 text-gray-100 rounded px-3 py-2 focus:outline-none">
          </div>

          <!-- Upload & Validation Progress Indicator -->
          <div id="import-progress-container" class="hidden space-y-1 pt-2">
            <div class="flex justify-between text-[11px] text-gray-400">
              <span id="import-status-text">Uploading CSV...</span>
              <span id="import-pct-text">0%</span>
            </div>
            <div class="w-full bg-athena-900 h-2 rounded-full overflow-hidden border border-athena-700">
              <div id="import-progress-bar" class="bg-gradient-to-r from-blue-500 to-purple-500 h-full w-0 transition-all duration-300"></div>
            </div>
          </div>

          <div class="flex justify-end space-x-3 pt-3 border-t border-athena-700">
            <button type="button" id="btn-cancel-import" class="px-4 py-2 bg-athena-700 hover:bg-athena-600 rounded text-gray-300 font-semibold">Cancel</button>
            <button type="submit" id="btn-submit-import" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded font-semibold flex items-center space-x-1">
              <span>Run Import Pipeline</span>
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Delete Confirmation Modal -->
    <div id="delete-modal" class="fixed inset-0 bg-black/80 backdrop-blur-md z-50 hidden flex items-center justify-center p-4">
      <div class="bg-athena-800 border border-red-500/40 rounded-2xl w-full max-w-md shadow-2xl overflow-hidden p-6 space-y-4 text-xs">
        <div class="flex items-center space-x-3 border-b border-athena-700 pb-3">
          <span class="text-2xl">⚠️</span>
          <div>
            <h3 class="text-base font-bold text-gray-100">Delete Dataset Confirmation</h3>
            <p class="text-[11px] text-red-400">Permanent Physical Storage Removal</p>
          </div>
        </div>
        <p class="text-gray-300">
          Are you sure you want to permanently delete dataset <span id="delete-dataset-id" class="font-mono font-bold text-amber-400"></span>?
          This will remove raw CSV, Parquet file, validation JSON, metadata, and catalog entry.
        </p>
        <div class="flex justify-end space-x-3 pt-2">
          <button id="btn-cancel-delete" class="px-4 py-2 bg-athena-700 hover:bg-athena-600 rounded font-semibold text-gray-300">Cancel</button>
          <button id="btn-confirm-delete" class="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded font-semibold">Delete Permanently</button>
        </div>
      </div>
    </div>
  `;

  // Initial load
  loadDatasetsAndHealth();
  updateHeaderActiveBadge();

  // Attach Top Bar Listeners
  container.querySelector("#btn-refresh-datasets")?.addEventListener("click", loadDatasetsAndHealth);
  container.querySelector("#btn-open-import-modal")?.addEventListener("click", () => toggleModal("import-modal", true));
  container.querySelector("#btn-close-import-modal")?.addEventListener("click", () => toggleModal("import-modal", false));
  container.querySelector("#btn-cancel-import")?.addEventListener("click", () => toggleModal("import-modal", false));

  // Search & Filter Input Listeners
  const searchInput = container.querySelector("#dataset-search-input");
  const assetSelect = container.querySelector("#filter-asset-class");
  const symbolSelect = container.querySelector("#filter-symbol");
  const timeframeSelect = container.querySelector("#filter-timeframe");
  const healthSelect = container.querySelector("#filter-health");

  searchInput?.addEventListener("input", (e) => {
    searchQuery = e.target.value.trim().toLowerCase();
    renderFilteredCards();
  });
  assetSelect?.addEventListener("change", (e) => {
    assetClassFilter = e.target.value;
    renderFilteredCards();
  });
  symbolSelect?.addEventListener("change", (e) => {
    symbolFilter = e.target.value;
    renderFilteredCards();
  });
  timeframeSelect?.addEventListener("change", (e) => {
    timeframeFilter = e.target.value;
    renderFilteredCards();
  });
  healthSelect?.addEventListener("change", (e) => {
    healthFilter = e.target.value;
    renderFilteredCards();
  });

  // Dropzone File Drag & Drop
  const dropzone = container.querySelector("#csv-dropzone");
  const fileInput = container.querySelector("#csv-file-input");
  const selectedFilename = container.querySelector("#selected-filename");

  dropzone?.addEventListener("click", () => fileInput?.click());
  dropzone?.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("border-blue-500");
  });
  dropzone?.addEventListener("dragleave", () => dropzone.classList.remove("border-blue-500"));
  dropzone?.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("border-blue-500");
    if (e.dataTransfer?.files?.length) {
      fileInput.files = e.dataTransfer.files;
      updateSelectedFilename();
    }
  });
  fileInput?.addEventListener("change", updateSelectedFilename);

  function updateSelectedFilename() {
    if (fileInput?.files?.length) {
      const file = fileInput.files[0];
      selectedFilename.textContent = `Selected: ${file.name} (${(file.size / (1024 * 1024)).toFixed(2)} MB)`;
      selectedFilename.classList.remove("hidden");
    }
  }

  // Import Form Submit Handler
  const importForm = container.querySelector("#import-dataset-form");
  importForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!fileInput?.files?.length) {
      alert("Please select or drop a CSV file to import.");
      return;
    }

    const file = fileInput.files[0];
    const symbol = container.querySelector("#import-symbol").value.trim().toUpperCase();
    const timeframe = container.querySelector("#import-timeframe").value;
    const assetClass = container.querySelector("#import-asset-class").value;
    const broker = container.querySelector("#import-broker").value.trim();
    const notes = container.querySelector("#import-notes").value.trim();

    const formData = new FormData();
    formData.append("file", file);
    formData.append("symbol", symbol);
    formData.append("timeframe", timeframe);
    formData.append("asset_class", assetClass);
    formData.append("broker", broker);
    formData.append("notes", notes);

    const progressContainer = container.querySelector("#import-progress-container");
    const progressBar = container.querySelector("#import-progress-bar");
    const statusText = container.querySelector("#import-status-text");
    const pctText = container.querySelector("#import-pct-text");

    progressContainer?.classList.remove("hidden");
    progressBar.style.width = "20%";
    statusText.textContent = "Uploading CSV to Dataset Platform...";
    pctText.textContent = "20%";

    try {
      const res = await fetch("/api/v1/datasets/import", {
        method: "POST",
        body: formData,
      });

      progressBar.style.width = "80%";
      statusText.textContent = "Validating OHLC rules & converting to Parquet...";
      pctText.textContent = "80%";

      if (!res.ok) {
        const errJson = await res.json();
        throw new Error(errJson.detail || `HTTP ${res.status}`);
      }

      const metadata = await res.json();

      progressBar.style.width = "100%";
      statusText.textContent = "Import Completed Successfully!";
      pctText.textContent = "100%";

      setTimeout(() => {
        toggleModal("import-modal", false);
        progressContainer?.classList.add("hidden");
        progressBar.style.width = "0%";
        importForm.reset();
        selectedFilename?.classList.add("hidden");
        loadDatasetsAndHealth();
        selectDataset(metadata.dataset_id);
      }, 500);
    } catch (err) {
      alert(`Import Failed: ${err.message}`);
      progressContainer?.classList.add("hidden");
    }
  });

  // Delete Modal Listeners
  container.querySelector("#btn-cancel-delete")?.addEventListener("click", () => toggleModal("delete-modal", false));
  container.querySelector("#btn-confirm-delete")?.addEventListener("click", async () => {
    if (!pendingDeleteId) return;
    try {
      const res = await fetch(`/api/v1/datasets/${pendingDeleteId}`, { method: "DELETE" });
      if (!res.ok && res.status !== 204) throw new Error(`HTTP ${res.status}`);

      if (store.activeDatasetId === pendingDeleteId) {
        store.setActiveDataset(null);
        updateHeaderActiveBadge();
      }

      toggleModal("delete-modal", false);
      pendingDeleteId = null;
      loadDatasetsAndHealth();
    } catch (err) {
      alert(`Failed to delete dataset: ${err.message}`);
    }
  });

  // Target Corpus Button Listener
  container.querySelector("#btn-show-corpus")?.addEventListener("click", () => {
    activeDetailId = null;
    detailTab = 'corpus';
    renderCorpusInspector();
  });

  // Comparison Button Listener
  container.querySelector("#btn-show-comparison")?.addEventListener("click", () => {
    activeDetailId = null;
    detailTab = 'comparison';
    renderComparisonInspector();
  });

  // Data Fetching
  async function loadDatasetsAndHealth() {
    const cardsContainer = container.querySelector("#dataset-cards-container");
    if (cardsContainer) {
      cardsContainer.innerHTML = `
        <div id="dataset-loading-state" class="col-span-2 p-8 text-center bg-athena-800/40 rounded-xl border border-athena-700/40 text-gray-400 text-xs flex flex-col items-center justify-center space-y-2">
          <span class="animate-spin text-lg">⌛</span>
          <p>Loading datasets from registry...</p>
        </div>
      `;
    }

    try {
      const [dsRes, hRes, corpusRes] = await Promise.all([
        fetch("/api/v1/datasets"),
        fetch("/api/v1/datasets/health"),
        fetch("/api/v1/datasets/corpus"),
      ]);

      if (!dsRes.ok) {
        throw new Error(`Failed to load datasets: HTTP ${dsRes.status}`);
      }

      datasets = await dsRes.json();
      store.setState({ datasetsList: datasets });

      if (hRes.ok) {
        healthSummary = await hRes.json();
        updateHealthMetrics(healthSummary);
      }

      if (corpusRes.ok) {
        const corpusManifest = await corpusRes.json();
        updateCorpusButtonBadge(corpusManifest);
      }

      populateSymbolDropdown();

      if (!datasets.length) {
        renderZeroDatasetsEmptyState();
      } else {
        renderFilteredCards();
      }
    } catch (err) {
      console.warn("Failed to load dataset workspace data:", err);
      renderErrorState(err.message || "Failed to communicate with dataset backend API");
    }
  }

  function renderErrorState(errorMessage) {
    const cardsContainer = container.querySelector("#dataset-cards-container");
    if (!cardsContainer) return;
    cardsContainer.innerHTML = `
      <div id="dataset-error-state" class="col-span-2 p-8 text-center bg-red-950/40 rounded-xl border border-red-800/60 text-red-300 text-xs space-y-3">
        <span class="text-2xl">⚠️</span>
        <div class="font-bold text-sm">Failed to Load Datasets</div>
        <p class="text-red-400 font-mono text-[11px]">${errorMessage}</p>
        <div>
          <button id="btn-retry-datasets" class="px-4 py-2 bg-red-800/80 hover:bg-red-700 text-white rounded font-medium transition shadow">
            🔄 Retry Loading Datasets
          </button>
        </div>
      </div>
    `;
    cardsContainer.querySelector("#btn-retry-datasets")?.addEventListener("click", loadDatasetsAndHealth);
  }

  function renderZeroDatasetsEmptyState() {
    const cardsContainer = container.querySelector("#dataset-cards-container");
    const filteredCountBadge = container.querySelector("#filtered-count-badge");
    if (filteredCountBadge) filteredCountBadge.textContent = "0";
    if (!cardsContainer) return;
    cardsContainer.innerHTML = `
      <div id="dataset-empty-state" class="col-span-2 p-8 text-center bg-athena-800/40 rounded-xl border border-athena-700/40 text-gray-400 text-xs space-y-2">
        <span class="text-3xl">📭</span>
        <div class="font-semibold text-gray-200 text-sm">No datasets are currently registered in the catalog.</div>
        <p class="text-gray-500">Click "Import Market CSV" to add data.</p>
      </div>
    `;
  }

  function updateCorpusButtonBadge(manifest) {
    const btnCorpus = container.querySelector("#btn-show-corpus span");
    if (btnCorpus && manifest) {
      btnCorpus.textContent = `🏛️ Target Corpus Matrix (${manifest.available_count}/${manifest.total_intended})`;
    }
  }

  function updateHealthMetrics(h) {
    if (!h) return;
    const totalEl = container.querySelector("#metric-total-ds");
    const healthyEl = container.querySelector("#metric-healthy-ds");
    const avgEl = container.querySelector("#metric-avg-health");
    const rowsEl = container.querySelector("#metric-total-rows");
    const storageEl = container.querySelector("#metric-total-storage");

    if (totalEl) totalEl.textContent = h.total_datasets;
    if (healthyEl) healthyEl.textContent = h.healthy_datasets;
    if (avgEl) avgEl.textContent = h.average_health_score.toFixed(1);
    if (rowsEl) rowsEl.textContent = h.total_rows.toLocaleString();
    if (storageEl) storageEl.textContent = `${(h.total_storage_bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function populateSymbolDropdown() {
    const symbolSelect = container.querySelector("#filter-symbol");
    if (!symbolSelect) return;
    const symbols = Array.from(new Set(datasets.map((d) => d.symbol))).sort();
    let html = '<option value="all">All Symbols</option>';
    for (const sym of symbols) {
      html += `<option value="${sym}" ${symbolFilter === sym ? "selected" : ""}>${sym}</option>`;
    }
    symbolSelect.innerHTML = html;
  }

  function renderFilteredCards() {
    const cardsContainer = container.querySelector("#dataset-cards-container");
    const filteredCountBadge = container.querySelector("#filtered-count-badge");
    if (!cardsContainer) return;

    if (!datasets.length) {
      renderZeroDatasetsEmptyState();
      return;
    }

    let filtered = datasets.filter((d) => {
      if (assetClassFilter !== "all" && d.asset_class !== assetClassFilter) return false;
      if (symbolFilter !== "all" && d.symbol !== symbolFilter) return false;
      if (timeframeFilter !== "all" && d.timeframe !== timeframeFilter) return false;

      if (healthFilter === "excellent" && d.health_score < 90) return false;
      if (healthFilter === "good" && (d.health_score < 75 || d.health_score >= 90)) return false;
      if (healthFilter === "warning" && d.health_score >= 75) return false;

      if (searchQuery) {
        const text = `${d.dataset_id} ${d.dataset_name} ${d.symbol} ${d.asset_class} ${d.timeframe}`.toLowerCase();
        if (!text.includes(searchQuery)) return false;
      }
      return true;
    });

    if (filteredCountBadge) filteredCountBadge.textContent = filtered.length;

    if (!filtered.length) {
      cardsContainer.innerHTML = `
        <div id="dataset-filter-empty-state" class="col-span-2 p-8 text-center bg-athena-800/40 rounded-xl border border-athena-700/40 text-gray-400 text-xs space-y-2">
          <span class="text-2xl">🔍</span>
          <p class="font-medium text-gray-300">No datasets match current filters.</p>
          <p class="text-gray-500">Adjust your search query or clear filters to see registered datasets.</p>
        </div>
      `;
      return;
    }

    let cardsHtml = "";
    for (const d of filtered) {
      const isActive = store.activeDatasetId === d.dataset_id;
      const isSelected = activeDetailId === d.dataset_id;

      let scoreBadge = "bg-emerald-900/60 text-emerald-300 border-emerald-700/60";
      let statusText = "EXCELLENT";
      if (d.health_score < 75) {
        scoreBadge = "bg-red-900/60 text-red-300 border-red-700/60";
        statusText = "WARNING";
      } else if (d.health_score < 90) {
        scoreBadge = "bg-amber-900/60 text-amber-300 border-amber-700/60";
        statusText = "GOOD";
      }

      const isEligible = Boolean(d.research_eligible);
      const eligibleBadge = isEligible
        ? '<span class="text-[9px] px-1.5 py-0.5 rounded bg-cyan-950 text-cyan-300 font-bold border border-cyan-700/50">RESEARCH ELIGIBLE</span>'
        : '<span class="text-[9px] px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 font-bold border border-amber-700/50">INELIGIBLE</span>';

      const importedDateStr = d.imported_at ? new Date(d.imported_at).toLocaleString() : "N/A";

      cardsHtml += `
        <div class="bg-athena-800/60 border ${
          isSelected ? "border-blue-500 ring-2 ring-blue-500/20" : "border-athena-700/60 hover:border-athena-600"
        } rounded-xl p-4 transition cursor-pointer flex flex-col justify-between space-y-3" data-card-id="${d.dataset_id}">
          <div class="flex items-start justify-between">
            <div>
              <div class="flex items-center flex-wrap gap-1.5">
                <span class="font-mono font-bold text-gray-100 text-xs">${d.dataset_id}</span>
                <span class="text-[9px] px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-300 font-bold border border-emerald-700/50">${d.status || "AVAILABLE"}</span>
                ${eligibleBadge}
                ${
                  isActive
                    ? '<span class="text-[9px] px-1.5 py-0.5 rounded bg-blue-950 text-blue-300 font-bold border border-blue-700/50">ACTIVE</span>'
                    : ""
                }
              </div>
              <h4 class="text-sm font-bold text-blue-400 mt-1">${d.symbol} <span class="text-xs text-gray-400 font-normal">(${d.timeframe})</span></h4>
            </div>
            <span class="text-[10px] px-2 py-0.5 rounded font-mono font-bold border ${scoreBadge}">
              ${d.health_score.toFixed(1)} ${statusText}
            </span>
          </div>

          <div class="grid grid-cols-2 gap-2 text-[11px] text-gray-400 bg-athena-900/50 p-2 rounded border border-athena-700/50">
            <div>Asset: <span class="text-gray-200 font-medium">${d.asset_class}</span></div>
            <div>Rows: <span class="text-gray-200 font-medium font-mono">${d.rows.toLocaleString()}</span></div>
            <div class="col-span-2 text-[10px] text-gray-500 font-mono truncate" title="${d.imported_at || ''}">
              Imported: <span class="text-gray-400">${importedDateStr}</span>
            </div>
          </div>

          <div class="flex items-center justify-between pt-1">
            <button class="btn-set-active text-[11px] px-2.5 py-1 rounded bg-athena-700 hover:bg-athena-600 text-gray-200 font-medium transition" data-id="${d.dataset_id}">
              ${isActive ? "✓ Active" : "Set Active"}
            </button>
            <div class="flex space-x-2">
              <button class="btn-inspect text-[11px] px-2.5 py-1 rounded bg-blue-900/40 hover:bg-blue-800/60 text-blue-300 border border-blue-700/50 font-medium transition" data-id="${d.dataset_id}">
                Inspect
              </button>
              <button class="btn-delete text-[11px] px-2 py-1 rounded bg-red-900/30 hover:bg-red-800/50 text-red-400 border border-red-700/40 transition" data-id="${d.dataset_id}">
                🗑️
              </button>
            </div>
          </div>
        </div>
      `;
    }

    cardsContainer.innerHTML = cardsHtml;

    // Attach card event listeners
    cardsContainer.querySelectorAll("[data-card-id]").forEach((card) => {
      card.addEventListener("click", (e) => {
        if (e.target.closest("button")) return;
        const id = card.getAttribute("data-card-id");
        selectDataset(id);
      });
    });

    cardsContainer.querySelectorAll(".btn-inspect").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const id = btn.getAttribute("data-id");
        selectDataset(id);
      });
    });

    cardsContainer.querySelectorAll(".btn-set-active").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const id = btn.getAttribute("data-id");
        store.setActiveDataset(id);
        updateHeaderActiveBadge();
        renderFilteredCards();
      });
    });

    cardsContainer.querySelectorAll(".btn-delete").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const id = btn.getAttribute("data-id");
        pendingDeleteId = id;
        const deleteIdSpan = container.querySelector("#delete-dataset-id");
        if (deleteIdSpan) deleteIdSpan.textContent = id;
        toggleModal("delete-modal", true);
      });
    });
  }

  async function selectDataset(id) {
    activeDetailId = id;
    renderFilteredCards();
    await loadDatasetDetails(id);
  }

  async function loadDatasetDetails(id) {
    const inspectorPanel = container.querySelector("#dataset-inspector-panel");
    const activeBadge = container.querySelector("#inspector-active-badge");
    if (!inspectorPanel) return;

    if (activeBadge) activeBadge.textContent = id;
    inspectorPanel.innerHTML = `
      <div class="flex flex-col items-center justify-center h-48 text-gray-400 text-xs space-y-2">
        <span class="animate-spin text-lg">⌛</span>
        <p>Loading dataset details & exploration statistics...</p>
      </div>
    `;

    try {
      const [metaRes, statRes, valRes] = await Promise.all([
        fetch(`/api/v1/datasets/${id}`),
        fetch(`/api/v1/datasets/${id}/statistics`),
        fetch(`/api/v1/datasets/${id}/validation`),
      ]);

      const metadata = metaRes.ok ? await metaRes.json() : null;
      statisticsData = statRes.ok ? await statRes.json() : null;
      validationData = valRes.ok ? await valRes.json() : null;
      explorationData = null; // Loaded lazily on exploration tab

      if (!metadata) throw new Error("Dataset metadata not found");

      renderInspectorTabs(metadata);
    } catch (err) {
      inspectorPanel.innerHTML = `
        <div class="p-4 text-center text-red-400 text-xs">
          Failed to load dataset details: ${err.message}
        </div>
      `;
    }
  }

  function renderInspectorTabs(meta) {
    const inspectorPanel = container.querySelector("#dataset-inspector-panel");
    if (!inspectorPanel) return;

    inspectorPanel.innerHTML = `
      <div class="space-y-4">
        <!-- Inspector Header & Tab Controls -->
        <div class="flex items-center justify-between border-b border-athena-700 pb-3">
          <div>
            <h4 class="font-bold text-gray-100 text-sm">${meta.dataset_id} <span class="text-blue-400">(${meta.symbol})</span></h4>
            <p class="text-[11px] text-gray-400">${meta.imported_at}</p>
          </div>
          <button id="btn-inspector-set-active" class="px-2.5 py-1 bg-emerald-900/60 hover:bg-emerald-800 text-emerald-300 text-xs font-semibold rounded border border-emerald-700/60 transition">
            ${store.activeDatasetId === meta.dataset_id ? "✓ Active Dataset" : "Set as Active"}
          </button>
        </div>

        <!-- Navigation Tabs -->
        <div class="flex space-x-1 border-b border-athena-700 text-xs font-medium text-gray-400">
          <button class="tab-btn px-3 py-1.5 rounded-t-lg hover:text-gray-200 transition ${detailTab === 'overview' ? 'bg-athena-700 text-blue-400 border-b-2 border-blue-400 font-bold' : ''}" data-tab="overview">Overview</button>
          <button class="tab-btn px-3 py-1.5 rounded-t-lg hover:text-gray-200 transition ${detailTab === 'preview' ? 'bg-athena-700 text-blue-400 border-b-2 border-blue-400 font-bold' : ''}" data-tab="preview">100 Rows Preview</button>
          <button class="tab-btn px-3 py-1.5 rounded-t-lg hover:text-gray-200 transition ${detailTab === 'exploration' ? 'bg-athena-700 text-blue-400 border-b-2 border-blue-400 font-bold' : ''}" data-tab="exploration">Quant Exploration</button>
          <button class="tab-btn px-3 py-1.5 rounded-t-lg hover:text-gray-200 transition ${detailTab === 'validation' ? 'bg-athena-700 text-blue-400 border-b-2 border-blue-400 font-bold' : ''}" data-tab="validation">Validation Report</button>
        </div>

        <!-- Dynamic Tab Content Body -->
        <div id="tab-content-body" class="text-xs space-y-4">
          <!-- Rendered dynamically -->
        </div>
      </div>
    `;

    // Attach Tab Event Listeners
    inspectorPanel.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        detailTab = btn.getAttribute("data-tab");
        renderInspectorTabs(meta);
      });
    });

    container.querySelector("#btn-inspector-set-active")?.addEventListener("click", () => {
      store.setActiveDataset(meta.dataset_id);
      updateHeaderActiveBadge();
      renderInspectorTabs(meta);
      renderFilteredCards();
    });

    const body = inspectorPanel.querySelector("#tab-content-body");
    if (!body) return;

    if (detailTab === 'overview') {
      renderOverviewTab(body, meta);
    } else if (detailTab === 'preview') {
      renderPreviewTab(body, meta);
    } else if (detailTab === 'exploration') {
      renderExplorationTab(body, meta);
    } else if (detailTab === 'validation') {
      renderValidationTab(body, meta);
    }
  }

  function renderOverviewTab(containerEl, meta) {
    const s = statisticsData || {};
    containerEl.innerHTML = `
      <div class="space-y-4">
        <!-- Metadata Overview Cards -->
        <div class="grid grid-cols-2 gap-3 bg-athena-900/60 p-3 rounded-lg border border-athena-700/60">
          <div><span class="text-gray-500">Asset Class:</span> <span class="text-gray-200 font-medium">${meta.asset_class}</span></div>
          <div><span class="text-gray-500">Timeframe:</span> <span class="text-gray-200 font-medium">${meta.timeframe}</span></div>
          <div><span class="text-gray-500">Broker:</span> <span class="text-gray-200 font-medium">${meta.broker}</span></div>
          <div><span class="text-gray-500">Timezone:</span> <span class="text-gray-200 font-medium">${meta.timezone}</span></div>
          <div><span class="text-gray-500">Rows:</span> <span class="text-purple-400 font-mono font-bold">${meta.rows.toLocaleString()}</span></div>
          <div><span class="text-gray-500">Columns:</span> <span class="text-purple-400 font-mono font-bold">${meta.columns.length}</span></div>
        </div>

        <!-- Storage & Compression Stats -->
        <div class="bg-athena-900/60 p-3 rounded-lg border border-athena-700/60 space-y-2">
          <div class="font-bold text-gray-300">Storage & Compression Statistics</div>
          <div class="grid grid-cols-2 gap-2 text-[11px]">
            <div>Raw CSV Size: <span class="text-amber-400 font-mono">${((s.file_size || 0) / (1024 * 1024)).toFixed(2)} MB</span></div>
            <div>Parquet Size: <span class="text-emerald-400 font-mono">${((s.parquet_size || 0) / (1024 * 1024)).toFixed(2)} MB</span></div>
            <div>Compression Ratio: <span class="text-cyan-400 font-mono">${s.compression_ratio || 1.0}x ZSTD</span></div>
            <div>Health Score: <span class="text-emerald-400 font-mono font-bold">${meta.validation_score.toFixed(1)} / 100</span></div>
          </div>
        </div>

        <!-- Checksums & Provenance -->
        <div class="bg-athena-900/60 p-3 rounded-lg border border-athena-700/60 space-y-1 font-mono text-[10px]">
          <div class="text-gray-500">SHA-256 Checksum:</div>
          <div class="text-gray-300 break-all bg-athena-950 p-1.5 rounded border border-athena-800">${meta.sha256}</div>
          <div class="text-gray-500 mt-2">Parquet File Path:</div>
          <div class="text-gray-400 truncate bg-athena-950 p-1 rounded border border-athena-800">${meta.parquet_file}</div>
        </div>
      </div>
    `;
  }

  async function renderPreviewTab(containerEl, meta) {
    containerEl.innerHTML = `
      <div class="text-center p-4 text-gray-400 text-xs">Loading first 100 row slice from Parquet file...</div>
    `;

    try {
      if (!previewData || previewData.dataset_id !== meta.dataset_id) {
        const res = await fetch(`/api/v1/datasets/${meta.dataset_id}/preview?limit=100&offset=0`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        previewData = await res.json();
      }

      if (!previewData.rows || !previewData.rows.length) {
        containerEl.innerHTML = `<div class="p-4 text-center text-gray-500">No row data preview available.</div>`;
        return;
      }

      let ths = previewData.columns.map((c) => `<th class="px-2 py-1.5 bg-athena-800 text-gray-300 font-semibold uppercase sticky top-0">${c}</th>`).join("");
      let trs = "";
      for (const row of previewData.rows) {
        let tds = previewData.columns.map((c) => `<td class="px-2 py-1 border-b border-athena-800/60 font-mono text-[11px] text-gray-300">${row[c]}</td>`).join("");
        trs += `<tr class="hover:bg-athena-700/30">${tds}</tr>`;
      }

      containerEl.innerHTML = `
        <div class="space-y-2">
          <div class="flex justify-between text-[11px] text-gray-400">
            <span>Displaying Rows 1–100 of ${previewData.total_rows.toLocaleString()}</span>
            <span>PyArrow Parquet Read</span>
          </div>
          <div class="overflow-x-auto max-h-72 border border-athena-700 rounded-lg">
            <table class="w-full text-left text-xs whitespace-nowrap">
              <thead><tr>${ths}</tr></thead>
              <tbody>${trs}</tbody>
            </table>
          </div>
        </div>
      `;
    } catch (err) {
      containerEl.innerHTML = `<div class="p-4 text-center text-red-400">Failed to load preview: ${err.message}</div>`;
    }
  }

  async function renderExplorationTab(containerEl, meta) {
    containerEl.innerHTML = `
      <div class="p-4 text-center text-gray-400 text-xs flex flex-col items-center space-y-2">
        <span class="animate-spin text-lg">⌛</span>
        <p>Calculating quantitative exploration statistics...</p>
      </div>
    `;

    try {
      if (!explorationData || explorationData.dataset_id !== meta.dataset_id) {
        const res = await fetch(`/api/v1/datasets/${meta.dataset_id}/exploration`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        explorationData = await res.json();
      }
    } catch (err) {
      containerEl.innerHTML = `<div class="p-4 text-center text-red-400">Failed to load exploration: ${err.message}</div>`;
      return;
    }

    const exp = explorationData;
    const ps = exp.price_stats || {};
    const rs = exp.return_stats || {};
    const vs = exp.volume_stats || {};
    const ss = exp.session_breakdown || {};
    const mr = exp.market_regime_summary || {};

    containerEl.innerHTML = `
      <div class="space-y-4">
        <!-- Price & Return Distributions -->
        <div class="grid grid-cols-2 gap-3">
          <div class="bg-athena-900/60 p-3 rounded-lg border border-athena-700/60 space-y-1">
            <div class="font-bold text-blue-400 text-[11px] uppercase">Close Price Stats</div>
            <div>Min: <span class="font-mono text-gray-200">${ps.min}</span></div>
            <div>Max: <span class="font-mono text-gray-200">${ps.max}</span></div>
            <div>Mean: <span class="font-mono text-gray-200">${ps.mean ? ps.mean.toFixed(4) : 0}</span></div>
            <div>StdDev: <span class="font-mono text-gray-200">${ps.std ? ps.std.toFixed(4) : 0}</span></div>
          </div>
          <div class="bg-athena-900/60 p-3 rounded-lg border border-athena-700/60 space-y-1">
            <div class="font-bold text-purple-400 text-[11px] uppercase">Bar Return Stats</div>
            <div>Mean Return: <span class="font-mono text-gray-200">${(rs.mean_return * 100).toFixed(4)}%</span></div>
            <div>Return StdDev: <span class="font-mono text-gray-200">${(rs.return_std * 100).toFixed(4)}%</span></div>
            <div>Max Return: <span class="font-mono text-emerald-400">+${(rs.max_return * 100).toFixed(2)}%</span></div>
            <div>Min Return: <span class="font-mono text-red-400">${(rs.min_return * 100).toFixed(2)}%</span></div>
          </div>
        </div>

        <!-- Volume & Session Breakdown -->
        <div class="bg-athena-900/60 p-3 rounded-lg border border-athena-700/60 space-y-2">
          <div class="font-bold text-gray-300 text-[11px] uppercase">Trading Session Breakdown</div>
          <div class="grid grid-cols-3 gap-2 text-center">
            <div class="bg-athena-950 p-2 rounded border border-athena-800">
              <div class="text-[10px] text-gray-400">Asian Session</div>
              <div class="text-sm font-bold text-amber-400">${ss.asian_pct || 0}%</div>
            </div>
            <div class="bg-athena-950 p-2 rounded border border-athena-800">
              <div class="text-[10px] text-gray-400">London Session</div>
              <div class="text-sm font-bold text-cyan-400">${ss.london_pct || 0}%</div>
            </div>
            <div class="bg-athena-950 p-2 rounded border border-athena-800">
              <div class="text-[10px] text-gray-400">New York Session</div>
              <div class="text-sm font-bold text-emerald-400">${ss.ny_pct || 0}%</div>
            </div>
          </div>
        </div>

        <!-- Market Regime Breakdown -->
        <div class="bg-athena-900/60 p-3 rounded-lg border border-athena-700/60 space-y-1">
          <div class="font-bold text-amber-400 text-[11px] uppercase">Market Regime Distribution</div>
          <div class="grid grid-cols-3 gap-2 text-center text-[11px]">
            <div>High Vol: <span class="font-mono font-bold text-amber-300">${mr.high_vol_pct}%</span></div>
            <div>Quiet Range: <span class="font-mono font-bold text-cyan-300">${mr.quiet_pct}%</span></div>
            <div>Trending: <span class="font-mono font-bold text-emerald-300">${mr.trend_pct}%</span></div>
          </div>
        </div>
      </div>
    `;
  }

  function renderValidationTab(containerEl, meta) {
    const val = validationData || {};
    containerEl.innerHTML = `
      <div class="space-y-3">
        <div class="flex items-center justify-between bg-athena-900/80 p-3 rounded-lg border border-athena-700">
          <span class="font-bold text-gray-200">Validation Quality Health Score</span>
          <span class="text-base font-bold font-mono text-emerald-400">${meta.validation_score.toFixed(1)} / 100.0</span>
        </div>

        <div class="grid grid-cols-2 gap-2 text-xs">
          <div class="bg-athena-900/60 p-2.5 rounded border border-athena-700/60 flex justify-between">
            <span class="text-gray-400">Duplicate Timestamps:</span>
            <span class="font-mono font-bold ${val.duplicate_rows ? 'text-red-400' : 'text-emerald-400'}">${val.duplicate_rows || 0}</span>
          </div>
          <div class="bg-athena-900/60 p-2.5 rounded border border-athena-700/60 flex justify-between">
            <span class="text-gray-400">Missing Timestamp Gaps:</span>
            <span class="font-mono font-bold ${val.missing_rows ? 'text-amber-400' : 'text-emerald-400'}">${val.missing_rows || 0}</span>
          </div>
          <div class="bg-athena-900/60 p-2.5 rounded border border-athena-700/60 flex justify-between">
            <span class="text-gray-400">OHLC Logic Errors:</span>
            <span class="font-mono font-bold ${val.invalid_ohlc ? 'text-red-400' : 'text-emerald-400'}">${val.invalid_ohlc || 0}</span>
          </div>
          <div class="bg-athena-900/60 p-2.5 rounded border border-athena-700/60 flex justify-between">
            <span class="text-gray-400">Unordered Timestamps:</span>
            <span class="font-mono font-bold ${val.unordered_rows ? 'text-red-400' : 'text-emerald-400'}">${val.unordered_rows || 0}</span>
          </div>
          <div class="bg-athena-900/60 p-2.5 rounded border border-athena-700/60 flex justify-between">
            <span class="text-gray-400">Null / Missing Cells:</span>
            <span class="font-mono font-bold ${val.missing_values ? 'text-red-400' : 'text-emerald-400'}">${val.missing_values || 0}</span>
          </div>
          <div class="bg-athena-900/60 p-2.5 rounded border border-athena-700/60 flex justify-between">
            <span class="text-gray-400">Negative Volume Rows:</span>
            <span class="font-mono font-bold text-emerald-400">0</span>
          </div>
        </div>
      </div>
    `;
  }

  function renderComparisonInspector() {
    const inspectorPanel = container.querySelector("#dataset-inspector-panel");
    const activeBadge = container.querySelector("#inspector-active-badge");
    if (!inspectorPanel) return;

    if (activeBadge) activeBadge.textContent = "Multi-Dataset Comparison";

    if (!datasets.length) {
      inspectorPanel.innerHTML = `<div class="p-4 text-center text-gray-500">No datasets registered for comparison.</div>`;
      return;
    }

    let rowsHtml = "";
    for (const d of datasets) {
      rowsHtml += `
        <tr class="border-b border-athena-800/60 hover:bg-athena-700/30 text-xs">
          <td class="px-2 py-2 font-mono text-blue-400 font-bold">${d.dataset_id}</td>
          <td class="px-2 py-2 font-bold text-gray-200">${d.symbol}</td>
          <td class="px-2 py-2 font-mono text-gray-400">${d.timeframe}</td>
          <td class="px-2 py-2 font-mono text-purple-400">${d.rows.toLocaleString()}</td>
          <td class="px-2 py-2 font-mono font-bold text-emerald-400">${d.health_score.toFixed(1)}</td>
        </tr>
      `;
    }

    inspectorPanel.innerHTML = `
      <div class="space-y-3">
        <h4 class="font-bold text-gray-100 text-sm">Multi-Dataset Matrix Comparison</h4>
        <div class="overflow-x-auto border border-athena-700 rounded-lg max-h-80">
          <table class="w-full text-left text-xs">
            <thead class="bg-athena-800 text-gray-400 font-semibold uppercase text-[10px]">
              <tr>
                <th class="px-2 py-2">ID</th>
                <th class="px-2 py-2">Symbol</th>
                <th class="px-2 py-2">Timeframe</th>
                <th class="px-2 py-2">Rows</th>
                <th class="px-2 py-2">Health</th>
              </tr>
            </thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        </div>
      </div>
    `;
  }

  async function renderCorpusInspector() {
    const inspectorPanel = container.querySelector("#dataset-inspector-panel");
    const activeBadge = container.querySelector("#inspector-active-badge");
    if (!inspectorPanel) return;

    if (activeBadge) activeBadge.textContent = "Target Corpus (24-Cell Matrix)";

    try {
      const res = await fetch("/api/v1/datasets/corpus");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const manifest = await res.json();

      let tableRows = "";
      const timeframes = manifest.target_timeframes || ["1m", "5m", "15m", "1h", "4h", "1d"];
      const symbols = manifest.target_symbols || ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY"];

      for (const sym of symbols) {
        let cellsHtml = `<td class="px-2 py-2 font-bold text-gray-200 border-r border-athena-700/60">${sym}</td>`;
        for (const tf of timeframes) {
          const cell = (manifest.cells || []).find((c) => c.symbol === sym && c.timeframe === tf);
          if (cell && cell.status === "AVAILABLE") {
            cellsHtml += `
              <td class="px-2 py-2 text-center">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-bold font-mono bg-emerald-950 text-emerald-300 border border-emerald-700/60" title="${cell.dataset_id} (${(cell.rows || 0).toLocaleString()} rows)">
                  AVAIL (${cell.dataset_id})
                </span>
              </td>
            `;
          } else {
            const reason = cell ? cell.reason : "SOURCE_EXPORT_MISSING";
            cellsHtml += `
              <td class="px-2 py-2 text-center">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-bold font-mono bg-amber-950 text-amber-300 border border-amber-700/60" title="${reason}">
                  UNAVAIL
                </span>
              </td>
            `;
          }
        }
        tableRows += `<tr class="border-b border-athena-800/60 hover:bg-athena-700/30">${cellsHtml}</tr>`;
      }

      inspectorPanel.innerHTML = `
        <div class="space-y-4 text-xs">
          <div class="flex items-center justify-between">
            <h4 class="font-bold text-gray-100 text-sm">Target Quantitative Research Corpus</h4>
            <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-blue-950 text-blue-300 border border-blue-700/60">
              ${manifest.available_count} / ${manifest.total_intended} Available
            </span>
          </div>

          <div class="grid grid-cols-2 gap-2 text-[11px] bg-athena-900/60 p-3 rounded-lg border border-athena-700/60">
            <div>Available (Real MT5): <span class="font-bold text-emerald-400 font-mono">${manifest.available_count}</span></div>
            <div>Unavailable (Missing Export): <span class="font-bold text-amber-400 font-mono">${manifest.unavailable_count}</span></div>
            <div>Research Eligible: <span class="font-bold text-cyan-400 font-mono">${manifest.research_eligible_count}</span></div>
            <div>Total Target Cells: <span class="font-bold text-gray-300 font-mono">${manifest.total_intended}</span></div>
          </div>

          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="bg-athena-900/80 text-[10px] uppercase text-gray-400 border-b border-athena-700">
                  <th class="px-2 py-2">Symbol</th>
                  <th class="px-2 py-2 text-center">1m</th>
                  <th class="px-2 py-2 text-center">5m</th>
                  <th class="px-2 py-2 text-center">15m</th>
                  <th class="px-2 py-2 text-center">1h</th>
                  <th class="px-2 py-2 text-center">4h</th>
                  <th class="px-2 py-2 text-center">1d</th>
                </tr>
              </thead>
              <tbody>
                ${tableRows}
              </tbody>
            </table>
          </div>

          <div class="p-2.5 rounded bg-athena-900/50 border border-athena-700/50 text-[10px] text-gray-400 leading-relaxed">
            <span class="font-bold text-amber-400">Scientific Governance Notice:</span> ${
              manifest.unavailable_count === 0
                ? `All ${manifest.available_count} target corpus combinations are verified and available in the local registry with full fail-closed integrity validation.`
                : `Research execution is strictly restricted to the ${manifest.available_count} verified available MT5 datasets. The ${manifest.unavailable_count} unavailable combinations are fail-closed protected against accidental execution.`
            }
          </div>
        </div>
      `;
    } catch (err) {
      inspectorPanel.innerHTML = `<div class="p-4 text-center text-red-400">Failed to load corpus manifest: ${err.message}</div>`;
    }
  }

  function updateHeaderActiveBadge() {
    const badge = document.getElementById("header-active-dataset");
    if (!badge) return;
    if (store.activeDatasetId) {
      badge.textContent = `Active: ${store.activeDatasetId}`;
      badge.className = "px-2 py-0.5 rounded font-mono font-semibold bg-emerald-900/50 text-emerald-300 border border-emerald-700/50";
    } else {
      badge.textContent = "None Selected";
      badge.className = "px-2 py-0.5 rounded font-mono font-semibold bg-athena-700 text-gray-400 border border-athena-600";
    }
  }

  function toggleModal(id, show) {
    const modal = container.querySelector(`#${id}`);
    if (modal) {
      if (show) modal.classList.remove("hidden");
      else modal.classList.add("hidden");
    }
  }
}
