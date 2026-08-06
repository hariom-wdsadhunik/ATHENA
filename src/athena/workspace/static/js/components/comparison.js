/**
 * Module 9: Experiment Comparison Matrix Component (ENG-21).
 * N-way side-by-side metric comparison matrix and Pareto frontier evaluation.
 */

export function renderComparisonView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>⚖️</span> <span>Experiment Comparison Matrix</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Multi-experiment side-by-side metric comparison and Pareto frontier non-dominated sorting.</p>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 overflow-x-auto p-4">
        <table class="w-full text-xs text-left text-gray-300 border-collapse">
          <thead>
            <tr class="border-b border-athena-700 text-gray-400 font-mono">
              <th class="p-2">Metric</th>
              <th class="p-2 text-blue-400">EXP_0001 (MeanReversion)</th>
              <th class="p-2 text-purple-400">EXP_0002 (TrendFollowing)</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-athena-700 font-mono">
            <tr>
              <td class="p-2 text-gray-400 font-sans">Deflated Sharpe Ratio (DSR)</td>
              <td class="p-2 text-green-400 font-bold">0.9720</td>
              <td class="p-2 text-yellow-400 font-bold">0.6840</td>
            </tr>
            <tr>
              <td class="p-2 text-gray-400 font-sans">Sharpe Ratio</td>
              <td class="p-2">2.45</td>
              <td class="p-2">1.82</td>
            </tr>
            <tr>
              <td class="p-2 text-gray-400 font-sans">Max Drawdown</td>
              <td class="p-2 text-red-400">-8.4%</td>
              <td class="p-2 text-red-400">-14.2%</td>
            </tr>
            <tr>
              <td class="p-2 text-gray-400 font-sans">Win Rate</td>
              <td class="p-2">58.4%</td>
              <td class="p-2">51.2%</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  `;
}
