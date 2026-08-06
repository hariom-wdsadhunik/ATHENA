/**
 * Module 8: Report Viewer Component (ENG-21).
 * Markdown teardowns, tearsheets, and interactive report rendering.
 */

export function renderReportsView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>📄</span> <span>Report Viewer</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Rendered research teardowns, tearsheets, statistical validation reports, and executive summaries.</p>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 p-6 space-y-4">
        <h3 class="text-sm font-bold text-gray-200 border-b border-athena-700 pb-2">Quantitative Research Summary Report</h3>
        <div class="prose prose-invert max-w-none text-xs text-gray-300 space-y-3 leading-relaxed">
          <p>
            <strong>ATHENA Research Intelligence Teardown</strong>: All evaluated strategy trials undergo Walk-Forward temporal validation, Deflated Sharpe Ratio (DSR) adjustments for multiple testing, and stationary bootstrap resampling.
          </p>
          <div class="bg-athena-900 p-4 rounded border border-athena-700 font-mono text-[11px] text-blue-300">
            DSR = PSR(SR*, N, γ3, γ4) where SR* is zero-hypothesis benchmark Sharpe ratio.
          </div>
        </div>
      </div>
    </div>
  `;
}
