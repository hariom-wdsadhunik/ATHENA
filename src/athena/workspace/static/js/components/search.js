/**
 * Module 14: Global Search Component (ENG-21 / BLK-02).
 * Cross-module search indexing experiments, findings, strategies, and citations wired to real catalog API.
 */

import { api } from '../api_client.js';

export function renderSearchView(container, store) {
  container.innerHTML = `
    <div class="space-y-6 max-w-5xl mx-auto">
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-4 border-b border-athena-700 gap-3">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>🔎</span> <span>Research Catalog Search</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Search experiments, strategy names, asset symbols, and research questions across the catalog.</p>
        </div>
        <div class="flex items-center space-x-2">
          <span class="text-xs text-gray-400">Quick Palette:</span>
          <kbd class="bg-athena-800 border border-athena-700 px-2 py-1 rounded font-mono text-xs text-blue-300">Ctrl+K</kbd>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 p-6 space-y-4">
        <div class="relative">
          <input
            type="text"
            id="global-search-input"
            placeholder="Search by experiment ID, strategy (e.g. MeanReversion), symbol (e.g. XAUUSD), or query keyword..."
            class="w-full bg-athena-900 border border-athena-700 rounded-lg px-4 py-3 text-xs text-gray-100 placeholder-gray-500 focus:outline-none focus:border-blue-500 font-mono transition"
            autofocus
          >
          <div id="search-spinner" class="hidden absolute right-3 top-3.5">
            <div class="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-400"></div>
          </div>
        </div>

        <!-- Live Results Container -->
        <div id="search-results-list" class="space-y-3 min-h-[250px]">
          <div class="text-gray-500 text-center py-12 text-xs space-y-2 font-sans">
            <span class="text-3xl block">🔍</span>
            <p class="font-medium text-gray-400">Enter a query above to search the research catalog</p>
            <p class="text-[11px] text-gray-500 max-w-md mx-auto">Search matches against experiment IDs, strategies, symbols, and research hypothesis text.</p>
          </div>
        </div>
      </div>
    </div>
  `;

  const input = container.querySelector('#global-search-input');
  const resultsContainer = container.querySelector('#search-results-list');
  const spinner = container.querySelector('#search-spinner');

  let debounceTimer = null;

  const performSearch = async (query) => {
    const trimmed = query.trim();
    if (!trimmed) {
      resultsContainer.innerHTML = `
        <div class="text-gray-500 text-center py-12 text-xs space-y-2 font-sans">
          <span class="text-3xl block">🔍</span>
          <p class="font-medium text-gray-400">Enter a query above to search the research catalog</p>
          <p class="text-[11px] text-gray-500 max-w-md mx-auto">Search matches against experiment IDs, strategies, symbols, and research hypothesis text.</p>
        </div>
      `;
      return;
    }

    spinner.classList.remove('hidden');

    try {
      const res = await api.get(`/api/v1/experiments?query=${encodeURIComponent(trimmed)}&page=1&page_size=20`);
      const items = res.items || [];

      if (items.length === 0) {
        resultsContainer.innerHTML = `
          <div class="text-center py-12 text-gray-400 space-y-2">
            <span class="text-2xl block">📭</span>
            <p class="text-xs font-semibold text-gray-300">No matching experiments found for "${escapeHtml(trimmed)}"</p>
            <p class="text-[11px] text-gray-500">Try searching for a different symbol (e.g. XAUUSD), strategy name, or partial ID.</p>
          </div>
        `;
        return;
      }

      resultsContainer.innerHTML = `
        <div class="flex items-center justify-between pb-2 border-b border-athena-700 text-[11px] text-gray-400">
          <span>Found <strong class="text-blue-400">${res.total || items.length}</strong> matching experiment${items.length === 1 ? '' : 's'}</span>
          <span class="font-mono text-gray-500">Top 20 results</span>
        </div>
        <div class="space-y-2">
          ${items.map((item) => `
            <div class="p-3 bg-athena-900 hover:bg-athena-700/40 rounded-lg border border-athena-700 transition flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
              <div class="space-y-1 truncate flex-1">
                <div class="flex items-center space-x-2">
                  <span class="font-mono font-bold text-blue-400 text-xs">${item.experiment_id}</span>
                  <span class="text-emerald-400 font-bold text-xs">${item.symbol}</span>
                  <span class="text-gray-500 text-[10px] font-mono">(${item.timeframe})</span>
                  <span class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-blue-950/60 text-blue-300 border border-blue-800/60">${item.strategy_name}</span>
                </div>
                <p class="text-gray-400 text-[11px] truncate font-sans">${escapeHtml(item.research_question || 'No research question recorded')}</p>
              </div>
              <div class="flex items-center space-x-3 text-xs font-mono shrink-0">
                <div class="text-right">
                  <span class="text-gray-500 block text-[10px]">Sharpe</span>
                  <span class="text-emerald-400 font-bold">${item.metrics?.sharpe_ratio ?? 'N/A'}</span>
                </div>
                <div class="text-right">
                  <span class="text-gray-500 block text-[10px]">DSR</span>
                  <span class="text-purple-300 font-bold">${item.metrics?.dsr_score ?? 'N/A'}</span>
                </div>
                <a href="#/experiments" class="px-2.5 py-1 bg-athena-800 hover:bg-athena-700 border border-athena-600 rounded text-[11px] text-gray-300 transition">
                  Inspect ↗
                </a>
              </div>
            </div>
          `).join('')}
        </div>
      `;
    } catch (err) {
      resultsContainer.innerHTML = `
        <div class="p-4 bg-red-900/30 border border-red-700 text-red-300 rounded text-xs">
          Search failed: ${err.message}
        </div>
      `;
    } finally {
      spinner.classList.add('hidden');
    }
  };

  input.addEventListener('input', (e) => {
    if (debounceTimer) clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      performSearch(e.target.value);
    }, 250);
  });

  function escapeHtml(str) {
    return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
}
