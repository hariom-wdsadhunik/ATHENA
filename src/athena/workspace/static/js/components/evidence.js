/**
 * Module 6: Evidence Browser Component (ENG-21).
 * Inspect empirical experiment records, SHA-256 checksums, parameters, and exports.
 */

export function renderEvidenceView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>🔍</span> <span>Evidence Browser</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Empirical experiment evidence catalog, git commits, configuration checksums, and dataset hashes.</p>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 overflow-hidden">
        <div class="p-3 border-b border-athena-700 bg-athena-800/80 text-xs font-semibold text-gray-300 flex items-center justify-between">
          <span>Experiment Records Catalog</span>
          <span class="text-[11px] text-gray-500 font-mono" id="ev-record-count">0 Records</span>
        </div>
        <div class="divide-y divide-athena-700" id="evidence-feed">
          <div class="p-4 text-center text-xs text-gray-500">Loading empirical evidence records...</div>
        </div>
      </div>
    </div>
  `;

  fetchEvidence();

  async function fetchEvidence() {
    const feed = container.querySelector('#evidence-feed');
    const countElem = container.querySelector('#ev-record-count');
    try {
      const res = await fetch('/api/v1/catalog/records');
      const data = await res.json();
      const records = Array.isArray(data) ? data : (data.records || []);

      if (countElem) countElem.textContent = `${records.length} Records`;

      if (feed) {
        if (records.length === 0) {
          feed.innerHTML = `<div class="p-4 text-center text-xs text-gray-500">No empirical evidence records found.</div>`;
          return;
        }

        feed.innerHTML = records.map(r => `
          <div class="p-3.5 hover:bg-athena-700/50 transition space-y-1">
            <div class="flex items-center justify-between">
              <span class="font-mono text-xs font-bold text-blue-400">${r.experiment_id}</span>
              <span class="text-xs font-mono font-semibold text-green-400">DSR: ${(r.metrics?.deflated_sharpe_ratio || 0).toFixed(4)}</span>
            </div>
            <div class="text-xs text-gray-300">${r.strategy_name} (${r.symbol} ${r.timeframe})</div>
            <div class="text-[11px] text-gray-500 font-mono flex items-center space-x-4">
              <span>Commit: ${r.git_commit_hash}</span>
              <span>Dataset SHA: ${(r.dataset_sha256 || 'deadbeef').substring(0, 8)}...</span>
            </div>
          </div>
        `).join('');
      }
    } catch (e) {
      if (feed) feed.innerHTML = `<div class="p-4 text-center text-xs text-red-400">Failed to load evidence catalog.</div>`;
    }
  }
}
