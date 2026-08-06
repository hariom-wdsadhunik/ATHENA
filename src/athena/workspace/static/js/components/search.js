/**
 * Module 14: Global Search Component (ENG-21).
 * Cross-module search indexing experiments, findings, strategies, and citations.
 */

export function renderSearchView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>🔎</span> <span>Global Search Index</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Cross-module indexed search across all experiments, findings, citations, and roadmaps.</p>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 space-y-4">
        <input type="text" id="global-search-input" placeholder="Search catalog, findings, citations, strategies..." class="w-full bg-athena-900 border border-athena-700 rounded px-4 py-2.5 text-xs text-gray-100 focus:outline-none">
        <div id="search-results-list" class="space-y-2 text-xs text-gray-300">
          <div class="text-gray-500 italic text-center py-4">Type a query above or press <kbd class="bg-athena-700 px-1 py-0.5 rounded font-mono text-gray-300">Ctrl+K</kbd> anywhere to launch the search palette.</div>
        </div>
      </div>
    </div>
  `;
}
