/**
 * Module 1: Experiment Timeline Component (ENG-21).
 * Visual timeline of experiment records with metric indicators.
 */

export function renderTimelineView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>📊</span> <span>Experiment Timeline</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Chronological history of empirical research trials and quantitative performance metrics.</p>
        </div>
        <div class="flex items-center space-x-2">
          <input type="text" id="timeline-search" placeholder="Filter by strategy, symbol..." class="bg-athena-800 border border-athena-700 rounded px-3 py-1 text-xs text-gray-200 focus:outline-none">
          <button id="btn-refresh-timeline" class="bg-blue-600 hover:bg-blue-500 text-white text-xs px-3 py-1 rounded transition">Refresh</button>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700">
          <div class="text-xs text-gray-400">Total Experiments</div>
          <div class="text-2xl font-bold text-blue-400 mt-1" id="stat-total-exp">--</div>
        </div>
        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700">
          <div class="text-xs text-gray-400">Top Deflated Sharpe (DSR)</div>
          <div class="text-2xl font-bold text-green-400 mt-1" id="stat-top-dsr">--</div>
        </div>
        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700">
          <div class="text-xs text-gray-400">Validation Method</div>
          <div class="text-2xl font-bold text-purple-400 mt-1">Walk-Forward</div>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 overflow-hidden">
        <div class="p-3 border-b border-athena-700 bg-athena-800/80 text-xs font-semibold text-gray-300">
          Recent Experiment Execution Feed
        </div>
        <div class="divide-y divide-athena-700" id="timeline-feed">
          <div class="p-4 text-center text-xs text-gray-500">Loading empirical experiment timeline...</div>
        </div>
      </div>
    </div>
  `;

  fetchTimelineData();

  const btnRefresh = container.querySelector('#btn-refresh-timeline');
  if (btnRefresh) btnRefresh.addEventListener('click', fetchTimelineData);

  async function fetchTimelineData() {
    try {
      const res = await fetch('/api/v1/catalog/records');
      const data = await res.json();
      const records = Array.isArray(data) ? data : (data.records || []);
      store.setState({ records });

      const totalExp = container.querySelector('#stat-total-exp');
      const topDsr = container.querySelector('#stat-top-dsr');
      const feed = container.querySelector('#timeline-feed');

      if (totalExp) totalExp.textContent = records.length;
      let maxDsr = 0;
      records.forEach(r => {
        const dsr = r.metrics?.deflated_sharpe_ratio || 0;
        if (dsr > maxDsr) maxDsr = dsr;
      });
      if (topDsr) topDsr.textContent = maxDsr > 0 ? maxDsr.toFixed(4) : 'N/A';

      if (feed) {
        if (records.length === 0) {
          feed.innerHTML = `<div class="p-4 text-center text-xs text-gray-500">No experiment records found in catalog.</div>`;
          return;
        }

        feed.innerHTML = records.map(r => {
          const dsr = r.metrics?.deflated_sharpe_ratio || 0;
          const sharpe = r.metrics?.sharpe_ratio || 0;
          const isHigh = dsr >= 0.90;
          return `
            <div class="p-3.5 hover:bg-athena-700/50 transition flex items-center justify-between">
              <div class="space-y-1">
                <div class="flex items-center space-x-2">
                  <span class="font-mono text-xs font-bold text-blue-400">${r.experiment_id}</span>
                  <span class="text-xs font-semibold text-gray-200">${r.strategy_name}</span>
                  <span class="text-[10px] px-1.5 py-0.5 bg-athena-700 text-gray-400 rounded">${r.symbol}</span>
                </div>
                <div class="text-[11px] text-gray-400 flex items-center space-x-3">
                  <span>Commit: <code class="text-gray-300 font-mono">${(r.git_commit_hash || 'abc').substring(0, 7)}</code></span>
                  <span>Validation: <span class="text-purple-300">${r.validation_method}</span></span>
                  <span>Time: <span>${r.timestamp_utc || '2026-08-01'}</span></span>
                </div>
              </div>
              <div class="text-right space-y-1">
                <div class="text-xs font-mono font-bold ${isHigh ? 'text-green-400' : 'text-gray-300'}">
                  DSR: ${dsr.toFixed(4)}
                </div>
                <div class="text-[11px] text-gray-400 font-mono">
                  Sharpe: ${sharpe.toFixed(2)}
                </div>
              </div>
            </div>
          `;
        }).join('');
      }
    } catch (e) {
      const feed = container.querySelector('#timeline-feed');
      if (feed) feed.innerHTML = `<div class="p-4 text-center text-xs text-red-400">Failed to load experiment records: ${e.message}</div>`;
    }
  }
}
