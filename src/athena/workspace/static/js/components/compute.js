/**
 * Module 10: Compute Environment Information (ENG-21 / BLK-02).
 * Honest description of the local host execution model with zero fabricated quotas.
 */

export function renderComputeView(container, store) {
  container.innerHTML = `
    <div class="space-y-6 max-w-4xl mx-auto">
      <div class="flex items-center justify-between pb-4 border-b border-athena-700">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>💻</span> <span>Compute Environment</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Host resource model, execution architecture, and runtime concurrency boundaries.</p>
        </div>
        <a href="#/" class="px-3 py-1.5 bg-athena-800 hover:bg-athena-700 text-gray-300 border border-athena-600 rounded text-xs transition flex items-center space-x-1">
          <span>🏠</span> <span>Return to Dashboard</span>
        </a>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 p-6 space-y-4">
        <div class="flex items-center space-x-3">
          <span class="text-2xl">🖥️</span>
          <div>
            <h3 class="text-sm font-bold text-gray-200">Local Research Host Architecture</h3>
            <span class="text-xs text-emerald-400 font-mono">Status: Private Dedicated Compute</span>
          </div>
        </div>

        <div class="prose prose-invert text-xs text-gray-300 space-y-3 leading-relaxed">
          <p>
            ATHENA executes in a strictly local, self-contained environment. Research pipelines, combinatorial purged cross-validations (CPCV), and hypothesis evaluations run directly on the host machine using vectorized NumPy pipelines and background worker threads.
          </p>
          <div class="p-4 bg-athena-900 rounded border border-athena-700 space-y-2 font-mono text-[11px]">
            <div class="text-gray-400"><strong class="text-gray-200">Execution Mode:</strong> Local Uvicorn / Async FastAPI</div>
            <div class="text-gray-400"><strong class="text-gray-200">Quota Constraints:</strong> None (No artificial trial quotas or metering)</div>
            <div class="text-gray-400"><strong class="text-gray-200">Thread Worker Pool:</strong> Thread-safe ResearchExecutionEngine with fail-closed isolation</div>
            <div class="text-gray-400"><strong class="text-gray-200">Data Persistence:</strong> Local ZSTD Parquet tables and cryptographic JSON catalogs</div>
          </div>
          <p class="text-gray-400 italic">
            Note: Cloud compute budgeting and cluster quota monitoring are not required for this local deployment. Live trial progress and FSM state transitions can be observed in the <a href="#/progress" class="text-blue-400 hover:underline">Live Monitoring</a> view.
          </p>
        </div>
      </div>
    </div>
  `;
}
