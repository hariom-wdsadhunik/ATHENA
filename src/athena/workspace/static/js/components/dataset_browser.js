/**
 * Dataset Browser Component for ATHENA Workspace Server (ENG-22).
 * Displays registered dataset catalog, Health Score badges, SHA256 checksums, and import controls.
 */
export function renderDatasetBrowser(container, state) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-slate-100 flex items-center gap-2">
            <span>📦</span> Dataset Management Gateway
          </h2>
          <p class="text-sm text-slate-400">Exclusive gateway for validated, health-scored, Parquet market time-series</p>
        </div>
        <div class="flex gap-2">
          <button id="btn-refresh-datasets" class="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs rounded border border-slate-700 transition">
            🔄 Refresh Registry
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div class="bg-slate-900/60 border border-slate-800/80 p-4 rounded-xl">
          <div class="text-xs text-slate-400 uppercase font-semibold">Total Datasets</div>
          <div class="text-2xl font-bold text-indigo-400 mt-1" id="metric-total-datasets">0</div>
        </div>
        <div class="bg-slate-900/60 border border-slate-800/80 p-4 rounded-xl">
          <div class="text-xs text-slate-400 uppercase font-semibold">Excellent Datasets</div>
          <div class="text-2xl font-bold text-emerald-400 mt-1" id="metric-excellent-datasets">0</div>
        </div>
        <div class="bg-slate-900/60 border border-slate-800/80 p-4 rounded-xl">
          <div class="text-xs text-slate-400 uppercase font-semibold">Average Health Score</div>
          <div class="text-2xl font-bold text-cyan-400 mt-1" id="metric-avg-health">100.0</div>
        </div>
        <div class="bg-slate-900/60 border border-slate-800/80 p-4 rounded-xl">
          <div class="text-xs text-slate-400 uppercase font-semibold">Raw Data Rule</div>
          <div class="text-xs text-emerald-400 mt-2 font-mono">CSV → Validated Parquet</div>
        </div>
      </div>

      <div class="bg-slate-900/60 border border-slate-800/80 rounded-xl p-5">
        <h3 class="text-sm font-semibold text-slate-200 mb-4">Registered Dataset Catalog</h3>
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs text-slate-300">
            <thead class="text-xs text-slate-400 uppercase bg-slate-800/50">
              <tr>
                <th class="px-4 py-3">Dataset ID</th>
                <th class="px-4 py-3">Symbol</th>
                <th class="px-4 py-3">Timeframe</th>
                <th class="px-4 py-3">Asset</th>
                <th class="px-4 py-3">Health Score</th>
                <th class="px-4 py-3">Status</th>
                <th class="px-4 py-3">SHA-256 (Parquet)</th>
                <th class="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody id="dataset-table-body" class="divide-y divide-slate-800/50">
              <tr>
                <td colspan="8" class="px-4 py-6 text-center text-slate-500">Loading datasets from registry...</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;

  fetchDatasets();

  container.querySelector("#btn-refresh-datasets")?.addEventListener("click", () => {
    fetchDatasets();
  });

  async function fetchDatasets() {
    try {
      const res = await fetch("/api/v1/datasets");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderTable(data.datasets || []);
    } catch (err) {
      console.warn("Dataset fetch failed:", err);
      renderTable([]);
    }
  }

  function renderTable(datasets) {
    const tbody = container.querySelector("#dataset-table-body");
    if (!tbody) return;

    if (!datasets.length) {
      tbody.innerHTML = `
        <tr>
          <td colspan="8" class="px-4 py-6 text-center text-slate-500">
            No datasets currently registered. Run <code class="text-indigo-400 font-mono">athena dataset import</code> to register.
          </td>
        </tr>
      `;
      return;
    }

    let excCount = 0;
    let scoreSum = 0;

    tbody.innerHTML = datasets.map(d => {
      scoreSum += d.health_score || 0;
      if (d.health_status === "EXCELLENT") excCount++;

      let badgeColor = "bg-emerald-500/20 text-emerald-300 border-emerald-500/30";
      if (d.health_status === "GOOD") badgeColor = "bg-blue-500/20 text-blue-300 border-blue-500/30";
      if (d.health_status === "WARNING") badgeColor = "bg-amber-500/20 text-amber-300 border-amber-500/30";
      if (d.health_status === "CRITICAL") badgeColor = "bg-rose-500/20 text-rose-300 border-rose-500/30";

      return `
        <tr class="hover:bg-slate-800/30 transition">
          <td class="px-4 py-3 font-mono font-semibold text-indigo-300">${d.dataset_id}</td>
          <td class="px-4 py-3 font-semibold text-slate-100">${d.symbol}</td>
          <td class="px-4 py-3">${d.timeframe}</td>
          <td class="px-4 py-3 uppercase text-slate-400">${d.asset_class}</td>
          <td class="px-4 py-3 font-mono font-bold text-slate-100">${d.health_score}</td>
          <td class="px-4 py-3">
            <span class="px-2 py-0.5 text-[10px] rounded border ${badgeColor}">${d.health_status}</span>
          </td>
          <td class="px-4 py-3 font-mono text-slate-400 text-[11px]">${d.parquet_sha256 ? d.parquet_sha256.substring(0, 12) + "..." : "-"}</td>
          <td class="px-4 py-3 text-right">
            <button class="btn-verify-dataset px-2 py-1 bg-slate-800 hover:bg-slate-700 text-slate-300 text-[11px] rounded border border-slate-700" data-id="${d.dataset_id}">
              Verify SHA256
            </button>
          </td>
        </tr>
      `;
    }).join("");

    container.querySelector("#metric-total-datasets").textContent = datasets.length;
    container.querySelector("#metric-excellent-datasets").textContent = excCount;
    container.querySelector("#metric-avg-health").textContent = (datasets.length ? (scoreSum / datasets.length).toFixed(1) : "100.0");

    tbody.querySelectorAll(".btn-verify-dataset").forEach(btn => {
      btn.addEventListener("click", async (e) => {
        const id = e.target.dataset.id;
        try {
          const res = await fetch(`/api/v1/datasets/${id}/verify`, { method: "POST" });
          const json = await res.json();
          if (json.integrity_valid) {
            alert(`✅ Integrity Verified for dataset '${id}': All checksums match!`);
          } else {
            alert(`❌ Checksum Mismatch for dataset '${id}'! File may be modified.`);
          }
        } catch (err) {
          alert(`Verification failed: ${err.message}`);
        }
      });
    });
  }
}
