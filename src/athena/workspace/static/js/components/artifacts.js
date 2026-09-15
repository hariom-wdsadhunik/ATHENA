/**
 * Module 12: Artifact Inspector Component (ENG-21 / BLK-02).
 * Raw JSON metadata, artifact inspection, file streaming, and checksum verification.
 */

import { api } from '../api_client.js';

export function renderArtifactsView(container, store) {
  container.innerHTML = `
    <div class="space-y-6 max-w-7xl mx-auto">
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-4 border-b border-athena-700 gap-3">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>📁</span> <span>Artifact Inspector</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Inspect persistent storage artifacts, manifests, Parquet data tables, and verify cryptographic reproducibility.</p>
        </div>
        <div class="flex items-center space-x-2">
          <button id="btn-verify-artifacts" class="px-3.5 py-1.5 bg-emerald-700 hover:bg-emerald-600 disabled:opacity-40 disabled:cursor-not-allowed text-white rounded text-xs font-semibold transition flex items-center space-x-1.5" disabled>
            <span>🔒</span> <span>Verify Checksums</span>
          </button>
        </div>
      </div>

      <!-- Experiment Selection Bar -->
      <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div class="flex items-center space-x-3 flex-1">
          <label for="artifact-exp-select" class="text-xs font-bold text-gray-300 whitespace-nowrap">Select Experiment:</label>
          <select id="artifact-exp-select" class="bg-athena-900 border border-athena-700 rounded px-3 py-1.5 text-xs text-gray-100 font-mono focus:outline-none focus:border-blue-500 w-full sm:max-w-md">
            <option value="">Loading experiments...</option>
          </select>
        </div>
        <div id="artifact-dir-info" class="text-[11px] font-mono text-gray-400 truncate max-w-sm"></div>
      </div>

      <!-- Verification Banner (Mounted dynamically) -->
      <div id="verification-banner" class="hidden"></div>

      <!-- Main Dual-Pane Inspector (Files List + Content Preview) -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <!-- Left: File List -->
        <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 space-y-3">
          <div class="flex items-center justify-between border-b border-athena-700 pb-2">
            <h3 class="text-xs font-bold text-gray-300 uppercase tracking-wider">Experiment Files</h3>
            <span id="artifact-count-badge" class="text-[10px] font-mono px-2 py-0.5 rounded bg-athena-900 text-gray-400">0 files</span>
          </div>
          <div id="artifact-files-list" class="space-y-1 max-h-[500px] overflow-y-auto font-mono text-xs">
            <div class="text-center py-8 text-gray-500">Select an experiment to inspect files</div>
          </div>
        </div>

        <!-- Right: File Content Viewer -->
        <div class="lg:col-span-2 bg-athena-800 rounded-lg border border-athena-700 p-4 space-y-3 flex flex-col">
          <div class="flex items-center justify-between border-b border-athena-700 pb-2">
            <div class="flex items-center space-x-2">
              <span class="text-gray-400 text-xs font-bold">File:</span>
              <span id="active-file-name" class="text-xs font-mono text-blue-400">None selected</span>
            </div>
            <span id="active-file-size" class="text-[11px] font-mono text-gray-500"></span>
          </div>
          <div id="file-viewer-content" class="bg-athena-900 rounded border border-athena-700 p-4 font-mono text-xs text-gray-300 flex-1 min-h-[400px] max-h-[600px] overflow-auto whitespace-pre-wrap">
            <div class="text-center py-16 text-gray-500">Click an artifact file on the left to preview its content</div>
          </div>
        </div>
      </div>
    </div>
  `;

  const expSelect = container.querySelector('#artifact-exp-select');
  const dirInfo = container.querySelector('#artifact-dir-info');
  const filesList = container.querySelector('#artifact-files-list');
  const countBadge = container.querySelector('#artifact-count-badge');
  const activeFileName = container.querySelector('#active-file-name');
  const activeFileSize = container.querySelector('#active-file-size');
  const viewerContent = container.querySelector('#file-viewer-content');
  const btnVerify = container.querySelector('#btn-verify-artifacts');
  const verificationBanner = container.querySelector('#verification-banner');

  let currentExpId = null;
  let activeArtifactPath = null;

  const formatBytes = (bytes) => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
  };

  const getFileIcon = (name) => {
    if (name.endsWith('.json')) return '📋';
    if (name.endsWith('.parquet')) return '📊';
    if (name.endsWith('.html')) return '🌐';
    if (name.endsWith('.md')) return '📄';
    if (name.endsWith('.csv')) return '📈';
    if (name.endsWith('.log')) return '📝';
    return '📄';
  };

  const loadArtifactContent = async (expId, relPath, sizeBytes) => {
    activeArtifactPath = relPath;
    activeFileName.textContent = relPath;
    activeFileSize.textContent = formatBytes(sizeBytes);

    viewerContent.innerHTML = `
      <div class="text-center py-12 text-gray-400 space-y-2">
        <div class="inline-block animate-spin rounded-full h-6 w-6 border-b-2 border-blue-400"></div>
        <p class="text-xs">Streaming artifact content...</p>
      </div>
    `;

    try {
      const res = await fetch(`/api/v1/storage/artifacts/${encodeURIComponent(expId)}/view?relative_path=${encodeURIComponent(relPath)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`);

      const contentType = res.headers.get('content-type') || '';
      if (contentType.includes('application/octet-stream') || relPath.endsWith('.parquet')) {
        viewerContent.innerHTML = `
          <div class="text-center py-12 space-y-3">
            <span class="text-3xl block">📊</span>
            <p class="text-sm text-gray-200 font-bold">Binary Parquet / Data Artifact</p>
            <p class="text-xs text-gray-400 max-w-md mx-auto">This binary artifact is compressed with ZSTD. Download or query via DuckDB / PipelineRunner.</p>
            <a href="/api/v1/storage/artifacts/${encodeURIComponent(expId)}/view?relative_path=${encodeURIComponent(relPath)}" download="${relPath.split('/').pop()}" class="inline-block px-4 py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded text-xs font-semibold">
              Download ${relPath.split('/').pop()} (${formatBytes(sizeBytes)})
            </a>
          </div>
        `;
        return;
      }

      const text = await res.text();
      viewerContent.textContent = text;
    } catch (err) {
      viewerContent.innerHTML = `
        <div class="p-4 bg-red-900/30 border border-red-700 text-red-300 rounded text-xs">
          Failed to stream artifact content: ${err.message}
        </div>
      `;
    }
  };

  const loadExperimentArtifacts = async (expId) => {
    currentExpId = expId;
    btnVerify.disabled = !expId;
    verificationBanner.classList.add('hidden');

    if (!expId) {
      filesList.innerHTML = `<div class="text-center py-8 text-gray-500">Select an experiment to inspect files</div>`;
      countBadge.textContent = '0 files';
      dirInfo.textContent = '';
      return;
    }

    filesList.innerHTML = `
      <div class="text-center py-8 text-gray-400 space-y-2">
        <div class="inline-block animate-spin rounded-full h-5 w-5 border-b-2 border-blue-400"></div>
        <p class="text-[11px]">Scanning storage directory...</p>
      </div>
    `;

    try {
      const res = await api.get(`/api/v1/storage/artifacts/${encodeURIComponent(expId)}`);
      dirInfo.textContent = res.artifact_dir || `artifacts/${expId}`;

      const files = res.artifacts || [];
      countBadge.textContent = `${files.length} file${files.length === 1 ? '' : 's'}`;

      if (files.length === 0) {
        filesList.innerHTML = `
          <div class="text-center py-8 text-gray-500 text-xs">
            No artifacts found on disk for ${expId}.
          </div>
        `;
        viewerContent.innerHTML = `
          <div class="text-center py-16 text-gray-500 text-xs">
            No artifacts available for preview in this experiment directory.
          </div>
        `;
        activeFileName.textContent = 'None';
        activeFileSize.textContent = '';
        return;
      }

      filesList.innerHTML = files.map((f) => `
        <div class="artifact-file-item flex items-center justify-between p-2 rounded hover:bg-athena-700/50 cursor-pointer transition border border-transparent hover:border-athena-700" data-path="${f.relative_path}" data-size="${f.size_bytes}">
          <div class="flex items-center space-x-2 truncate">
            <span>${getFileIcon(f.name)}</span>
            <span class="truncate text-gray-300 font-sans text-[11px]">${f.relative_path}</span>
          </div>
          <span class="text-[10px] text-gray-500 font-mono whitespace-nowrap ml-2">${formatBytes(f.size_bytes)}</span>
        </div>
      `).join('');

      filesList.querySelectorAll('.artifact-file-item').forEach((item) => {
        item.addEventListener('click', () => {
          filesList.querySelectorAll('.artifact-file-item').forEach((i) => i.classList.remove('bg-athena-700', 'border-blue-500'));
          item.classList.add('bg-athena-700', 'border-blue-500');
          const path = item.getAttribute('data-path');
          const size = parseInt(item.getAttribute('data-size'), 10);
          loadArtifactContent(expId, path, size);
        });
      });

      // Auto-preview first file
      if (files.length > 0) {
        const firstItem = filesList.querySelector('.artifact-file-item');
        if (firstItem) firstItem.click();
      }
    } catch (err) {
      filesList.innerHTML = `
        <div class="p-3 bg-red-900/30 border border-red-700 text-red-300 rounded text-xs">
          Failed to scan artifacts: ${err.message}
        </div>
      `;
    }
  };

  const loadExperiments = async () => {
    try {
      const res = await api.get('/api/v1/experiments?page=1&page_size=100');
      const items = res.items || [];

      if (items.length === 0) {
        expSelect.innerHTML = `<option value="">No experiments recorded</option>`;
        filesList.innerHTML = `<div class="text-center py-8 text-gray-500">No experiments available in catalog.</div>`;
        return;
      }

      expSelect.innerHTML = `
        <option value="">-- Choose an experiment --</option>
        ${items.map((e) => `<option value="${e.experiment_id}">${e.experiment_id} — ${e.strategy_name} (${e.symbol})</option>`).join('')}
      `;

      if (items.length > 0) {
        expSelect.value = items[0].experiment_id;
        loadExperimentArtifacts(items[0].experiment_id);
      }
    } catch (err) {
      expSelect.innerHTML = `<option value="">Failed to load catalog</option>`;
    }
  };

  expSelect.addEventListener('change', (e) => {
    loadExperimentArtifacts(e.target.value);
  });

  btnVerify.addEventListener('click', async () => {
    if (!currentExpId) return;

    btnVerify.disabled = true;
    verificationBanner.classList.remove('hidden');
    verificationBanner.innerHTML = `
      <div class="p-3 bg-athena-900 border border-athena-700 rounded text-xs text-gray-400 flex items-center space-x-2">
        <div class="inline-block animate-spin rounded-full h-4 w-4 border-b-2 border-emerald-400"></div>
        <span>Auditing SHA-256 manifests and reproducibility invariants...</span>
      </div>
    `;

    try {
      const res = await api.post(`/api/v1/storage/verify/${encodeURIComponent(currentExpId)}`, {});
      verificationBanner.innerHTML = `
        <div class="p-4 bg-emerald-950/40 border border-emerald-600/50 rounded-lg text-xs space-y-2">
          <div class="flex items-center justify-between">
            <span class="text-emerald-400 font-bold flex items-center space-x-1.5">
              <span>✅</span> <span>Reproducibility Verified: ${res.experiment_id}</span>
            </span>
            <span class="px-2 py-0.5 bg-emerald-900/60 border border-emerald-700 text-emerald-300 rounded font-mono text-[10px]">PASS</span>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-3 gap-2 font-mono text-[11px] pt-1">
            <div class="p-2 bg-athena-900 rounded border border-athena-800">
              <span class="text-gray-500 block text-[10px]">Git Commit</span>
              <span class="text-blue-300">${res.git_commit_hash || 'HEAD'}</span>
            </div>
            <div class="p-2 bg-athena-900 rounded border border-athena-800">
              <span class="text-gray-500 block text-[10px]">Dataset SHA-256</span>
              <span class="text-gray-200 truncate block">${res.dataset_sha256}</span>
            </div>
            <div class="p-2 bg-athena-900 rounded border border-athena-800">
              <span class="text-gray-500 block text-[10px]">Manifest State</span>
              <span class="text-emerald-400">${res.manifest_verified ? 'Manifest Validated' : 'Record Checksummed'}</span>
            </div>
          </div>
        </div>
      `;
    } catch (err) {
      verificationBanner.innerHTML = `
        <div class="p-3 bg-red-900/30 border border-red-700 text-red-300 rounded text-xs">
          Checksum verification failed: ${err.message}
        </div>
      `;
    } finally {
      btnVerify.disabled = false;
    }
  });

  loadExperiments();
}
