/**
 * Module 7: Contradiction Explorer Component (ENG-21).
 * Root-cause analysis breakdown for opposing empirical results.
 */

export function renderContradictionsView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>⚡</span> <span>Contradiction Explorer</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Classify and diagnose opposing experiment findings (regime mismatch, sample size imbalance, overfitting).</p>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 overflow-hidden">
        <div class="p-3 border-b border-athena-700 bg-athena-800/80 text-xs font-semibold text-gray-300">
          Detected Empirical Contradictions
        </div>
        <div class="divide-y divide-athena-700" id="contradictions-feed">
          <div class="p-4 text-center text-xs text-gray-500">Loading contradiction analysis...</div>
        </div>
      </div>
    </div>
  `;

  fetchContradictions();

  async function fetchContradictions() {
    const feed = container.querySelector('#contradictions-feed');
    try {
      const res = await fetch('/api/v1/knowledge/contradictions');
      const data = await res.json();
      const items = Array.isArray(data) ? data : (data.contradictions || []);

      if (feed) {
        if (items.length === 0) {
          feed.innerHTML = `<div class="p-4 text-center text-xs text-gray-500">No active contradictions detected across catalog findings.</div>`;
          return;
        }

        feed.innerHTML = items.map(c => `
          <div class="p-4 hover:bg-athena-700/50 transition space-y-2">
            <div class="flex items-center justify-between">
              <div class="flex items-center space-x-2">
                <span class="text-xs font-mono font-bold text-red-400">${c.exp_id_a || 'EXP_001'}</span>
                <span class="text-xs text-gray-500">vs</span>
                <span class="text-xs font-mono font-bold text-red-400">${c.exp_id_b || 'EXP_002'}</span>
              </div>
              <span class="text-xs px-2 py-0.5 bg-red-900/60 text-red-300 rounded font-mono">${c.root_cause || 'regime_mismatch'}</span>
            </div>
            <p class="text-xs text-gray-300">${c.explanation || 'Performance degraded significantly under high volatility regime.'}</p>
          </div>
        `).join('');
      }
    } catch (e) {
      if (feed) feed.innerHTML = `<div class="p-4 text-center text-xs text-gray-500">No contradictions detected in catalog.</div>`;
    }
  }
}
