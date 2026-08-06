/**
 * Module 12: Artifact Inspector Component (ENG-21).
 * Raw JSON metadata, Parquet dataset inspect, and configuration file viewer.
 */

export function renderArtifactsView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>📁</span> <span>Artifact Inspector</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Inspect persistent storage artifacts, JSON catalogs, Parquet tables, and execution logs.</p>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 space-y-3">
        <h3 class="text-xs font-bold text-gray-200 border-b border-athena-700 pb-2">Artifact Storage Directory (`artifacts/`)</h3>
        <div class="text-xs text-gray-300 font-mono bg-athena-900 p-4 rounded border border-athena-700 space-y-1">
          <div>artifacts/catalog/registry.json</div>
          <div>artifacts/knowledge/findings.json</div>
          <div>artifacts/reports/tearsheet.html</div>
        </div>
      </div>
    </div>
  `;
}
