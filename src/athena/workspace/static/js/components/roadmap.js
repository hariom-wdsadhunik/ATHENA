/**
 * Module 11: Research Roadmap Component (ENG-21).
 * Weekly research roadmap calendar/Gantt view and Markdown export.
 */

export function renderRoadmapView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>🗺️</span> <span>Weekly Quantitative Research Roadmap</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Autonomous Director prioritized research roadmap schedule and compute distribution.</p>
        </div>
        <div class="flex items-center space-x-2">
          <button id="btn-export-roadmap" class="bg-blue-600 hover:bg-blue-500 text-white text-xs px-3 py-1 rounded transition">Export Markdown</button>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 space-y-4">
        <div class="text-xs text-gray-400 font-semibold border-b border-athena-700 pb-2 flex items-center justify-between">
          <span>Active Roadmap: Week of 2026-08-01</span>
          <span class="text-green-400 font-mono">Status: ACTIVE</span>
        </div>
        <div id="roadmap-content" class="text-xs text-gray-300 space-y-2">
          <div class="p-3 bg-athena-900/60 rounded border border-athena-700 space-y-1">
            <div class="font-bold text-blue-300">Phase 1: MeanReversion Parameter Sensitivity & Robustness</div>
            <p class="text-gray-400">Evaluate rolling window length [10, 20, 30, 40, 50] under high volatility market regimes.</p>
          </div>
          <div class="p-3 bg-athena-900/60 rounded border border-athena-700 space-y-1">
            <div class="font-bold text-purple-300">Phase 2: TrendFollowing Out-of-Sample CPCV Cross-Validation</div>
            <p class="text-gray-400">Run 10-path Combinatorial Purged Cross-Validation on SOL/USDT 5m dataset.</p>
          </div>
        </div>
      </div>
    </div>
  `;

  fetchRoadmap();

  async function fetchRoadmap() {
    try {
      const res = await fetch('/api/v1/director/roadmap');
      const data = await res.json();
      if (data.markdown_summary) {
        const content = container.querySelector('#roadmap-content');
        if (content) {
          content.innerHTML = `<pre class="font-mono text-xs text-gray-300 bg-athena-900 p-4 rounded border border-athena-700 overflow-x-auto">${escapeHtml(data.markdown_summary)}</pre>`;
        }
      }
    } catch (e) {
      // Keep static view
    }
  }

  function escapeHtml(str) {
    return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
}
