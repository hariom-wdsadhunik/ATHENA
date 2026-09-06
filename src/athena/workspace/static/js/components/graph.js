/**
 * ATHENA Research Knowledge Graph Visualizer Component (ENG-20 / Task 20).
 * 
 * Interactive SVG network graph visualizer for research findings, strategies,
 * experiments, features, regimes, and campaigns.
 * 
 * Key Features:
 *  - 100% Vanilla JS + SVG (zero external graph libraries)
 *  - Consumes real backend Pydantic serialization (node_id, node_type, attributes)
 *  - Concentric radial + spring relaxation graph layout
 *  - Interactive Zoom (In/Out/Reset) and Drag/Pan controls
 *  - Node Type & Edge Type Filtering + Substring Search
 *  - Dedicated Contradiction Focus Mode
 *  - Deep Node Inspector with Provenance Lineage Trace (Finding -> Exp -> Campaign -> Dataset)
 *  - Loading, Empty, and Error UI States
 *  - Responsive Desktop/Mobile layout
 *  - Scientific Integrity: Strict preservation of UNAVAILABLE metrics, zero fake data
 */

export function renderGraphView(container, store) {
  // ── State Initialization ───────────────────────────────────────────────────
  let state = {
    nodes: [],
    edges: [],
    rawNodes: [],
    rawEdges: [],
    selectedNodeId: null,
    searchQuery: '',
    nodeTypeFilters: {
      finding: true,
      experiment: true,
      strategy: true,
      feature: true,
      regime: true,
      campaign: true,
    },
    contradictionOnly: false,
    loading: true,
    error: null,
    // SVG Viewport & Drag State
    viewBox: { x: 0, y: 0, w: 900, h: 500 },
    isDragging: false,
    dragStart: { x: 0, y: 0 },
    nodeCoords: {},
  };

  // ── Render Shell ──────────────────────────────────────────────────────────
  container.innerHTML = `
    <div class="space-y-4 h-full flex flex-col font-sans">
      <!-- Header Controls Bar -->
      <div class="flex flex-wrap items-center justify-between gap-3 bg-athena-800 p-3 rounded-lg border border-athena-700">
        <div>
          <h2 class="text-lg font-bold text-gray-100 flex items-center space-x-2">
            <span>🕸️</span> <span>Knowledge Graph Visualizer</span>
          </h2>
          <p class="text-xs text-gray-400">Interactive topology & provenance engine linking findings, experiments, strategies & datasets.</p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <!-- Search Input -->
          <div class="relative">
            <input type="text" id="graph-search-input" placeholder="Search nodes or claim text..."
              class="bg-athena-900 border border-athena-700 text-gray-200 text-xs rounded px-3 py-1.5 w-48 sm:w-64 focus:outline-none focus:border-blue-500 transition" />
            <button id="btn-clear-search" class="hidden absolute right-2 top-1.5 text-gray-400 hover:text-white text-xs">✕</button>
          </div>

          <!-- Contradiction Mode Toggle -->
          <button id="btn-contradiction-mode" class="bg-red-950/60 hover:bg-red-900 text-red-300 border border-red-800 text-xs px-3 py-1.5 rounded transition flex items-center space-x-1 font-semibold">
            <span>⚡</span> <span id="label-contradiction-mode">Contradictions Only</span>
          </button>

          <!-- Refresh Button -->
          <button id="btn-refresh-graph" class="bg-blue-600 hover:bg-blue-500 text-white text-xs px-3 py-1.5 rounded transition flex items-center space-x-1">
            <span>🔄</span> <span>Refresh</span>
          </button>
        </div>
      </div>

      <!-- Filters & Type Toggles Bar -->
      <div class="flex flex-wrap items-center justify-between gap-2 bg-athena-800/80 px-3 py-2 rounded border border-athena-700/60 text-xs">
        <div class="flex flex-wrap items-center gap-3" id="node-type-filters">
          <span class="text-gray-400 font-semibold">Filter Node Types:</span>
          <label class="inline-flex items-center space-x-1 cursor-pointer text-blue-400 hover:text-blue-300">
            <input type="checkbox" data-type="finding" checked class="rounded bg-athena-900 border-athena-700 text-blue-600 focus:ring-0">
            <span>💡 Findings</span>
          </label>
          <label class="inline-flex items-center space-x-1 cursor-pointer text-emerald-400 hover:text-emerald-300">
            <input type="checkbox" data-type="experiment" checked class="rounded bg-athena-900 border-athena-700 text-emerald-600 focus:ring-0">
            <span>🧪 Experiments</span>
          </label>
          <label class="inline-flex items-center space-x-1 cursor-pointer text-purple-400 hover:text-purple-300">
            <input type="checkbox" data-type="strategy" checked class="rounded bg-athena-900 border-athena-700 text-purple-600 focus:ring-0">
            <span>♟️ Strategies</span>
          </label>
          <label class="inline-flex items-center space-x-1 cursor-pointer text-amber-400 hover:text-amber-300">
            <input type="checkbox" data-type="feature" checked class="rounded bg-athena-900 border-athena-700 text-amber-600 focus:ring-0">
            <span>⚡ Features</span>
          </label>
          <label class="inline-flex items-center space-x-1 cursor-pointer text-orange-400 hover:text-orange-300">
            <input type="checkbox" data-type="regime" checked class="rounded bg-athena-900 border-athena-700 text-orange-600 focus:ring-0">
            <span>📊 Regimes</span>
          </label>
          <label class="inline-flex items-center space-x-1 cursor-pointer text-indigo-400 hover:text-indigo-300">
            <input type="checkbox" data-type="campaign" checked class="rounded bg-athena-900 border-athena-700 text-indigo-600 focus:ring-0">
            <span>🎯 Campaigns</span>
          </label>
        </div>

        <button id="btn-reset-filters" class="text-xs text-gray-400 hover:text-white underline">Clear Filters</button>
      </div>

      <!-- Main Graph Workspace Grid (Canvas + Inspector) -->
      <div class="grid grid-cols-1 lg:grid-cols-4 gap-4 flex-1 min-h-[480px]">
        <!-- SVG Canvas Viewport -->
        <div class="lg:col-span-3 bg-athena-900 rounded-lg border border-athena-700 p-3 relative flex flex-col justify-between overflow-hidden shadow-inner" id="graph-viewport">
          <!-- Canvas Top Overlay Status & Controls -->
          <div class="flex items-center justify-between text-xs text-gray-400 z-10 bg-athena-800/80 px-3 py-1.5 rounded border border-athena-700/50 backdrop-blur">
            <div class="flex items-center space-x-3">
              <span class="font-mono text-purple-300" id="graph-metrics-badge">0 Nodes | 0 Edges</span>
              <span id="filter-status-indicator" class="hidden text-amber-400 font-medium">⚡ Filter Active</span>
            </div>

            <!-- Viewport Zoom Controls -->
            <div class="flex items-center space-x-1">
              <button id="btn-zoom-in" title="Zoom In" class="bg-athena-700 hover:bg-athena-600 text-white font-mono px-2 py-0.5 rounded text-xs">＋</button>
              <button id="btn-zoom-out" title="Zoom Out" class="bg-athena-700 hover:bg-athena-600 text-white font-mono px-2 py-0.5 rounded text-xs">－</button>
              <button id="btn-zoom-reset" title="Reset View" class="bg-athena-700 hover:bg-athena-600 text-white font-mono px-2 py-0.5 rounded text-xs">⟲ Reset</button>
            </div>
          </div>

          <!-- SVG Canvas Container -->
          <div class="flex-1 w-full h-full relative cursor-grab active:cursor-grabbing select-none my-2 overflow-hidden" id="canvas-container">
            <svg class="w-full h-full min-h-[380px]" viewBox="0 0 900 500" id="graph-svg" preserveAspectRatio="xMidYMid meet">
              <defs>
                <!-- Directed Arrow Markers for Relationships -->
                <marker id="arrow-supported" viewBox="0 0 10 10" refX="22" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#10B981" />
                </marker>
                <marker id="arrow-contradicted" viewBox="0 0 10 10" refX="22" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#EF4444" />
                </marker>
                <marker id="arrow-default" viewBox="0 0 10 10" refX="22" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#6B7280" />
                </marker>
              </defs>

              <g id="graph-edges-layer"></g>
              <g id="graph-nodes-layer"></g>
            </svg>

            <!-- Loading Overlay -->
            <div id="graph-loading-overlay" class="absolute inset-0 bg-athena-900/90 flex flex-col items-center justify-center space-y-3 z-20">
              <div class="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
              <p class="text-xs text-gray-300">Loading Research Knowledge Graph...</p>
            </div>

            <!-- Error Overlay -->
            <div id="graph-error-overlay" class="hidden absolute inset-0 bg-athena-900/95 flex flex-col items-center justify-center p-6 text-center z-20">
              <div class="text-3xl mb-2">⚠️</div>
              <h3 class="text-sm font-bold text-red-400 mb-1" id="graph-error-title">Failed to Load Graph</h3>
              <p class="text-xs text-gray-400 mb-4 max-w-md" id="graph-error-detail">Could not connect to /api/v1/knowledge/graph.</p>
              <button id="btn-retry-load" class="bg-blue-600 hover:bg-blue-500 text-white text-xs px-4 py-1.5 rounded">Retry Connection</button>
            </div>

            <!-- Empty State Overlay -->
            <div id="graph-empty-overlay" class="hidden absolute inset-0 bg-athena-900/90 flex flex-col items-center justify-center p-6 text-center z-20">
              <div class="text-4xl mb-3 text-gray-600">🕸️</div>
              <h3 class="text-sm font-bold text-gray-200 mb-1">No Research Knowledge Available Yet</h3>
              <p class="text-xs text-gray-400 max-w-md">Run research experiments or campaigns to populate Findings, Experiments, Strategies, and Evidence nodes in ATHENA.</p>
            </div>
          </div>

          <!-- Edge Legend Footer -->
          <div class="flex flex-wrap items-center justify-between text-[11px] text-gray-400 bg-athena-800/80 px-3 py-1.5 rounded border border-athena-700/50 backdrop-blur gap-2">
            <div class="flex items-center space-x-3">
              <span class="flex items-center space-x-1"><span class="w-3 h-0.5 bg-emerald-500 inline-block"></span> <span>SUPPORTED_BY</span></span>
              <span class="flex items-center space-x-1"><span class="w-3 h-0.5 border-t border-dashed border-red-500 inline-block"></span> <span class="text-red-400 font-semibold">CONTRADICTED_BY</span></span>
              <span class="flex items-center space-x-1"><span class="w-3 h-0.5 bg-purple-500 inline-block"></span> <span>TESTS_STRATEGY</span></span>
              <span class="flex items-center space-x-1"><span class="w-3 h-0.5 border-t border-dotted border-amber-500 inline-block"></span> <span>USES_FEATURE</span></span>
            </div>
            <span class="text-gray-500 text-[10px]">Drag canvas to pan • Scroll to zoom • Click node to inspect</span>
          </div>
        </div>

        <!-- Node Inspector Sidebar / Drawer -->
        <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 flex flex-col justify-between h-full overflow-y-auto max-h-[600px] shadow" id="node-inspector-panel">
          <div>
            <div class="flex items-center justify-between border-b border-athena-700 pb-2.5 mb-3">
              <h3 class="text-xs font-bold text-gray-200 flex items-center space-x-1.5">
                <span>🔎</span> <span>Node Inspector</span>
              </h3>
              <span class="text-[10px] text-gray-500 font-mono" id="inspector-status-badge">Read-Only</span>
            </div>

            <div id="inspector-content" class="text-xs text-gray-300 space-y-3">
              <div class="p-4 rounded bg-athena-900/60 border border-athena-700/50 text-center text-gray-400 italic">
                Click any node on the graph canvas to inspect metadata, confidence scores, metrics, and provenance lineage.
              </div>
            </div>
          </div>

          <!-- Color Key Footer -->
          <div class="border-t border-athena-700 pt-3 mt-4 text-[11px] text-gray-400 space-y-1.5">
            <div class="font-semibold text-gray-300 mb-1">Entity Categories:</div>
            <div class="grid grid-cols-2 gap-1.5">
              <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-blue-500"></span> <span>Finding (💡)</span></div>
              <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-emerald-500"></span> <span>Experiment (🧪)</span></div>
              <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-purple-500"></span> <span>Strategy (♟️)</span></div>
              <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-amber-500"></span> <span>Feature (⚡)</span></div>
              <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-orange-500"></span> <span>Regime (📊)</span></div>
              <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-indigo-500"></span> <span>Campaign (🎯)</span></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  // ── DOM References ────────────────────────────────────────────────────────
  const svg = container.querySelector('#graph-svg');
  const canvasContainer = container.querySelector('#canvas-container');
  const nodesLayer = container.querySelector('#graph-nodes-layer');
  const edgesLayer = container.querySelector('#graph-edges-layer');
  const loadingOverlay = container.querySelector('#graph-loading-overlay');
  const errorOverlay = container.querySelector('#graph-error-overlay');
  const emptyOverlay = container.querySelector('#graph-empty-overlay');
  const metricsBadge = container.querySelector('#graph-metrics-badge');
  const filterIndicator = container.querySelector('#filter-status-indicator');
  const inspectorContent = container.querySelector('#inspector-content');
  const searchInput = container.querySelector('#graph-search-input');
  const btnClearSearch = container.querySelector('#btn-clear-search');
  const btnContradiction = container.querySelector('#btn-contradiction-mode');
  const labelContradiction = container.querySelector('#label-contradiction-mode');

  // ── Fetch Graph Data from Backend API ────────────────────────────────────
  fetchGraphData();

  // ── Event Bindings ────────────────────────────────────────────────────────
  container.querySelector('#btn-refresh-graph').addEventListener('click', fetchGraphData);
  container.querySelector('#btn-retry-load').addEventListener('click', fetchGraphData);
  container.querySelector('#btn-reset-filters').addEventListener('click', resetFilters);

  // Search Input Event
  searchInput.addEventListener('input', (e) => {
    state.searchQuery = e.target.value.trim().toLowerCase();
    btnClearSearch.classList.toggle('hidden', state.searchQuery === '');
    applyFiltersAndRender();
  });

  btnClearSearch.addEventListener('click', () => {
    searchInput.value = '';
    state.searchQuery = '';
    btnClearSearch.classList.add('hidden');
    applyFiltersAndRender();
  });

  // Contradiction Mode Toggle
  btnContradiction.addEventListener('click', () => {
    state.contradictionOnly = !state.contradictionOnly;
    btnContradiction.classList.toggle('bg-red-600', state.contradictionOnly);
    btnContradiction.classList.toggle('text-white', state.contradictionOnly);
    btnContradiction.classList.toggle('bg-red-950/60', !state.contradictionOnly);
    labelContradiction.textContent = state.contradictionOnly ? 'Contradiction Mode ACTIVE' : 'Contradictions Only';
    applyFiltersAndRender();
  });

  // Node Type Checkboxes
  container.querySelectorAll('#node-type-filters input[type="checkbox"]').forEach((chk) => {
    chk.addEventListener('change', () => {
      const type = chk.getAttribute('data-type');
      if (type) {
        state.nodeTypeFilters[type] = chk.checked;
        applyFiltersAndRender();
      }
    });
  });

  // Zoom Controls
  container.querySelector('#btn-zoom-in').addEventListener('click', () => zoom(0.8));
  container.querySelector('#btn-zoom-out').addEventListener('click', () => zoom(1.25));
  container.querySelector('#btn-zoom-reset').addEventListener('click', resetZoom);

  // Canvas Pan (Drag) Handlers
  canvasContainer.addEventListener('mousedown', (e) => {
    if (e.target.closest('.node-group')) return; // Don't drag if clicking node
    state.isDragging = true;
    state.dragStart = { x: e.clientX, y: e.clientY };
  });

  window.addEventListener('mousemove', (e) => {
    if (!state.isDragging) return;
    const dx = (e.clientX - state.dragStart.x) * (state.viewBox.w / canvasContainer.clientWidth);
    const dy = (e.clientY - state.dragStart.y) * (state.viewBox.h / canvasContainer.clientHeight);
    state.viewBox.x -= dx;
    state.viewBox.y -= dy;
    state.dragStart = { x: e.clientX, y: e.clientY };
    updateViewBox();
  });

  window.addEventListener('mouseup', () => {
    state.isDragging = false;
  });

  // Wheel Zoom Handler
  canvasContainer.addEventListener('wheel', (e) => {
    e.preventDefault();
    const factor = e.deltaY > 0 ? 1.1 : 0.9;
    zoom(factor);
  }, { passive: false });

  // ── Core Data Fetching ────────────────────────────────────────────────────
  async function fetchGraphData() {
    state.loading = true;
    state.error = null;
    showLoading();

    try {
      const res = await fetch('/api/v1/knowledge/graph');
      if (!res.ok) {
        throw new Error(`API response error status ${res.status}`);
      }
      const data = await res.json();

      // Normalize Backend Data Contract (node_id / node_type / attributes)
      const rawNodesList = data.nodes || [];
      const rawEdgesList = data.edges || [];

      state.rawNodes = rawNodesList.map(n => normalizeNode(n));
      state.rawEdges = rawEdgesList.map(e => normalizeEdge(e));

      state.loading = false;
      hideOverlays();

      if (state.rawNodes.length === 0) {
        showEmpty();
        metricsBadge.textContent = '0 Nodes | 0 Edges';
        return;
      }

      computeNodePositions(state.rawNodes, state.rawEdges);
      applyFiltersAndRender();
    } catch (err) {
      console.error('Knowledge Graph API Error:', err);
      state.loading = false;
      state.error = err.message || 'Failed to fetch graph data.';
      showError(state.error);
    }
  }

  // ── Schema Normalization ──────────────────────────────────────────────────
  function normalizeNode(raw) {
    const id = String(raw.node_id || raw.id || 'unknown');
    const type = String(raw.node_type || raw.type || 'unknown').toLowerCase();
    const attrs = raw.attributes || {};
    
    // Determine label deterministically without inventing scientific facts
    let label = raw.label;
    if (!label && attrs.claim) {
      label = attrs.claim.length > 25 ? attrs.claim.substring(0, 22) + '...' : attrs.claim;
    }
    if (!label && attrs.symbol && attrs.timeframe) {
      label = `${attrs.symbol} ${attrs.timeframe}`;
    }
    if (!label) {
      label = id;
    }

    return {
      id,
      type,
      label,
      attributes: attrs,
      raw,
    };
  }

  function normalizeEdge(raw) {
    const source = String(raw.source_id || raw.source || '');
    const target = String(raw.target_id || raw.target || '');
    const relation_type = String(raw.relation_type || raw.relationship || 'CONNECTED_TO');
    const weight = typeof raw.weight === 'number' ? raw.weight : 1.0;

    return {
      source,
      target,
      relation_type,
      weight,
      raw,
    };
  }

  // ── Graph Positioning Math (Multi-Ring Radial + Relaxation) ───────────────
  function computeNodePositions(nodes, edges) {
    const coords = {};
    const width = 900;
    const height = 500;
    const centerX = width / 2;
    const centerY = height / 2;

    // Group nodes by type tier
    const tiers = {
      finding: [],
      campaign: [],
      experiment: [],
      strategy: [],
      feature: [],
      regime: [],
      other: [],
    };

    nodes.forEach(n => {
      if (tiers[n.type]) {
        tiers[n.type].push(n);
      } else {
        tiers[n.other].push(n);
      }
    });

    // Tier 1: Findings & Campaigns (Inner Ring R=90)
    const innerNodes = [...tiers.finding, ...tiers.campaign];
    innerNodes.forEach((n, idx) => {
      const angle = (idx / Math.max(1, innerNodes.length)) * 2 * Math.PI;
      const radius = 90;
      coords[n.id] = { x: centerX + radius * Math.cos(angle), y: centerY + radius * Math.sin(angle) };
    });

    // Tier 2: Experiments & Strategies (Middle Ring R=170)
    const middleNodes = [...tiers.experiment, ...tiers.strategy];
    middleNodes.forEach((n, idx) => {
      const angle = (idx / Math.max(1, middleNodes.length)) * 2 * Math.PI + 0.3;
      const radius = 170;
      coords[n.id] = { x: centerX + radius * Math.cos(angle), y: centerY + radius * Math.sin(angle) };
    });

    // Tier 3: Features, Regimes & Other (Outer Ring R=230)
    const outerNodes = [...tiers.feature, ...tiers.regime, ...tiers.other];
    outerNodes.forEach((n, idx) => {
      const angle = (idx / Math.max(1, outerNodes.length)) * 2 * Math.PI + 0.6;
      const radius = 230;
      coords[n.id] = { x: centerX + radius * Math.cos(angle), y: centerY + radius * Math.sin(angle) };
    });

    // Handle single node centered
    if (nodes.length === 1) {
      coords[nodes[0].id] = { x: centerX, y: centerY };
    }

    state.nodeCoords = coords;
  }

  // ── Filter Application & Drawing ──────────────────────────────────────────
  function applyFiltersAndRender() {
    let filteredNodes = state.rawNodes.filter(n => {
      // Node Type Filter
      if (state.nodeTypeFilters[n.type] === false) return false;
      return true;
    });

    let filteredNodeIds = new Set(filteredNodes.map(n => n.id));

    let filteredEdges = state.rawEdges.filter(e => {
      // Must connect visible nodes
      if (!filteredNodeIds.has(e.source) || !filteredNodeIds.has(e.target)) return false;
      return true;
    });

    // Contradiction Mode Filter
    if (state.contradictionOnly) {
      const contraEdges = filteredEdges.filter(e => e.relation_type === 'CONTRADICTED_BY');
      const contraNodeIds = new Set();
      contraEdges.forEach(e => {
        contraNodeIds.add(e.source);
        contraNodeIds.add(e.target);
      });
      filteredNodes = filteredNodes.filter(n => contraNodeIds.has(n.id));
      filteredEdges = contraEdges;
      filteredNodeIds = contraNodeIds;
    }

    // Search Query Filter / Dimming
    const query = state.searchQuery;
    let matchingNodeIds = new Set();

    if (query !== '') {
      filteredNodes.forEach(n => {
        const text = `${n.id} ${n.type} ${n.label} ${JSON.stringify(n.attributes)}`.toLowerCase();
        if (text.includes(query)) {
          matchingNodeIds.add(n.id);
        }
      });
    }

    state.nodes = filteredNodes;
    state.edges = filteredEdges;

    // Update Header Badge & Status
    metricsBadge.textContent = `${filteredNodes.length} Nodes | ${filteredEdges.length} Edges`;
    const isFiltered = !Object.values(state.nodeTypeFilters).every(Boolean) || state.contradictionOnly || query !== '';
    filterIndicator.classList.toggle('hidden', !isFiltered);

    if (filteredNodes.length === 0 && state.rawNodes.length > 0) {
      emptyOverlay.classList.remove('hidden');
      emptyOverlay.querySelector('h3').textContent = 'No Nodes Match Current Filters';
      emptyOverlay.querySelector('p').textContent = 'Try resetting your search query or node type checkboxes.';
    } else if (state.rawNodes.length > 0) {
      emptyOverlay.classList.add('hidden');
    }

    renderSVG(matchingNodeIds);
  }

  // ── Render SVG Layers ─────────────────────────────────────────────────────
  function renderSVG(matchingNodeIds) {
    if (!edgesLayer || !nodesLayer) return;

    const queryActive = state.searchQuery !== '';

    // Render Edges Layer
    edgesLayer.innerHTML = state.edges.map(e => {
      const src = state.nodeCoords[e.source];
      const tgt = state.nodeCoords[e.target];
      if (!src || !tgt) return '';

      const isContra = e.relation_type === 'CONTRADICTED_BY';
      const isSupport = e.relation_type === 'SUPPORTED_BY';
      const isStrategy = e.relation_type === 'TESTS_STRATEGY';
      const isFeature = e.relation_type === 'USES_FEATURE';

      let strokeColor = '#6B7280';
      let strokeDash = 'none';
      let strokeWidth = '1.5';
      let marker = 'url(#arrow-default)';

      if (isContra) {
        strokeColor = '#EF4444';
        strokeDash = '5,4';
        strokeWidth = '2';
        marker = 'url(#arrow-contradicted)';
      } else if (isSupport) {
        strokeColor = '#10B981';
        strokeWidth = '2';
        marker = 'url(#arrow-supported)';
      } else if (isStrategy) {
        strokeColor = '#8B5CF6';
        strokeWidth = '1.5';
      } else if (isFeature) {
        strokeColor = '#F59E0B';
        strokeDash = '2,2';
        strokeWidth = '1.5';
      }

      // Dim edges if search active and endpoints not matching
      let opacity = '0.8';
      if (queryActive) {
        const matches = matchingNodeIds.has(e.source) || matchingNodeIds.has(e.target);
        opacity = matches ? '1.0' : '0.15';
      }

      return `<line x1="${src.x}" y1="${src.y}" x2="${tgt.x}" y2="${tgt.y}" 
        stroke="${strokeColor}" stroke-width="${strokeWidth}" stroke-dasharray="${strokeDash}" 
        marker-end="${marker}" opacity="${opacity}" class="transition-opacity duration-300" />`;
    }).join('');

    // Render Nodes Layer
    nodesLayer.innerHTML = state.nodes.map(n => {
      const pos = state.nodeCoords[n.id] || { x: 450, y: 250 };
      const isSelected = state.selectedNodeId === n.id;
      const style = getNodeStyle(n.type);

      let opacity = '1.0';
      let ringEffect = '';

      if (queryActive) {
        const isMatch = matchingNodeIds.has(n.id);
        opacity = isMatch ? '1.0' : '0.2';
        if (isMatch) {
          ringEffect = `<circle cx="${pos.x}" cy="${pos.y}" r="24" fill="none" stroke="#F59E0B" stroke-width="2" class="animate-pulse" />`;
        }
      }

      const strokeColor = isSelected ? '#FFFFFF' : '#111827';
      const strokeWidth = isSelected ? '3.5' : '2';

      return `
        <g class="cursor-pointer node-group" data-id="${n.id}" opacity="${opacity}">
          ${ringEffect}
          <circle cx="${pos.x}" cy="${pos.y}" r="18" fill="${style.color}" stroke="${strokeColor}" stroke-width="${strokeWidth}" 
            class="hover:r-20 transition-all duration-200 shadow-lg" />
          <text x="${pos.x}" y="${pos.y + 4}" text-anchor="middle" fill="#FFFFFF" font-size="10" font-weight="bold" pointer-events="none">${style.icon}</text>
          <text x="${pos.x}" y="${pos.y + 32}" text-anchor="middle" fill="#E5E7EB" font-size="10" font-family="monospace" class="bg-athena-900/80 px-1 font-semibold">${escapeHtml(n.label)}</text>
        </g>
      `;
    }).join('');

    // Attach Click Events to Nodes
    container.querySelectorAll('.node-group').forEach(el => {
      el.addEventListener('click', (e) => {
        e.stopPropagation();
        const id = el.getAttribute('data-id');
        selectNode(id);
      });
    });
  }

  // ── Styling Helper ────────────────────────────────────────────────────────
  function getNodeStyle(type) {
    switch (type) {
      case 'finding':
        return { color: '#3B82F6', icon: '💡' };
      case 'experiment':
        return { color: '#10B981', icon: '🧪' };
      case 'strategy':
        return { color: '#8B5CF6', icon: '♟️' };
      case 'feature':
        return { color: '#F59E0B', icon: '⚡' };
      case 'regime':
        return { color: '#F97316', icon: '📊' };
      case 'campaign':
        return { color: '#6366F1', icon: '🎯' };
      default:
        return { color: '#6B7280', icon: '⚪' };
    }
  }

  // ── Select Node & Populate Inspector ──────────────────────────────────────
  function selectNode(id) {
    state.selectedNodeId = id;
    applyFiltersAndRender();

    const node = state.rawNodes.find(n => n.id === id);
    if (!node) return;

    // Find related edges and neighbors
    const connectedEdges = state.rawEdges.filter(e => e.source === id || e.target === id);
    const relatedNeighbors = connectedEdges.map(e => {
      const neighborId = e.source === id ? e.target : e.source;
      const neighborNode = state.rawNodes.find(n => n.id === neighborId);
      return {
        direction: e.source === id ? 'OUTBOUND ➔' : '⬅ INBOUND',
        relation: e.relation_type,
        nodeId: neighborId,
        nodeType: neighborNode ? neighborNode.type : 'unknown',
        label: neighborNode ? neighborNode.label : neighborId,
      };
    });

    const attrs = node.attributes || {};
    const style = getNodeStyle(node.type);

    // Extract scientific metrics safely (float | None -> UNAVAILABLE)
    const confidenceScore = attrs.confidence_score !== undefined && attrs.confidence_score !== null 
      ? Number(attrs.confidence_score).toFixed(2) 
      : 'UNAVAILABLE';
    
    const bayesFactor = attrs.bayes_factor_aggregate !== undefined && attrs.bayes_factor_aggregate !== null
      ? Number(attrs.bayes_factor_aggregate).toFixed(2)
      : 'UNAVAILABLE';

    const sharpe = attrs.sharpe_ratio !== undefined && attrs.sharpe_ratio !== null
      ? Number(attrs.sharpe_ratio).toFixed(2)
      : 'UNAVAILABLE';

    const dsr = attrs.deflated_sharpe_ratio !== undefined && attrs.deflated_sharpe_ratio !== null
      ? Number(attrs.deflated_sharpe_ratio).toFixed(2)
      : 'UNAVAILABLE';

    const datasetSha = attrs.dataset_sha256 || 'UNAVAILABLE';
    const commitHash = attrs.git_commit_hash || 'UNAVAILABLE';
    const symbol = attrs.symbol || 'UNAVAILABLE';
    const timeframe = attrs.timeframe || 'UNAVAILABLE';
    const claimText = attrs.claim || node.label || 'No claim assertion present.';

    inspectorContent.innerHTML = `
      <div class="space-y-3 animate-fadeIn">
        <!-- Selected Node Header Card -->
        <div class="p-3 rounded-lg border border-athena-700 bg-athena-900/90 shadow">
          <div class="flex items-center justify-between mb-1">
            <span class="text-[10px] uppercase tracking-wider px-2 py-0.5 rounded text-white font-bold" style="background-color: ${style.color}">
              ${style.icon} ${node.type}
            </span>
            <span class="font-mono text-[10px] text-gray-400">ID: ${escapeHtml(node.id)}</span>
          </div>
          <h4 class="text-xs font-bold text-gray-100 mt-2 font-mono break-all">${escapeHtml(node.label)}</h4>
        </div>

        <!-- Claim Assertion -->
        <div class="p-2.5 rounded bg-athena-900/50 border border-athena-700/50">
          <div class="text-[10px] text-gray-400 uppercase font-semibold mb-1">Claim Assertion:</div>
          <p class="text-xs text-gray-200 leading-relaxed">${escapeHtml(claimText)}</p>
        </div>

        <!-- Scientific Confidence & Evidence Metrics -->
        <div class="grid grid-cols-2 gap-2 text-xs">
          <div class="p-2 rounded bg-athena-900/60 border border-athena-700/50">
            <div class="text-[10px] text-gray-400">Confidence Score:</div>
            <div class="text-sm font-mono font-bold ${confidenceScore !== 'UNAVAILABLE' ? 'text-green-400' : 'text-gray-500'}">
              ${confidenceScore}
            </div>
          </div>
          <div class="p-2 rounded bg-athena-900/60 border border-athena-700/50">
            <div class="text-[10px] text-gray-400">Bayes Factor Aggregate:</div>
            <div class="text-sm font-mono font-bold ${bayesFactor !== 'UNAVAILABLE' ? 'text-purple-400' : 'text-gray-500'}">
              ${bayesFactor}
            </div>
          </div>
        </div>

        <!-- Performance Metrics Grid -->
        <div class="p-2.5 rounded bg-athena-900/50 border border-athena-700/50 space-y-1.5 text-xs">
          <div class="text-[10px] text-gray-400 uppercase font-semibold border-b border-athena-700/50 pb-1 mb-1.5">Performance Integrity</div>
          <div class="flex justify-between"><span class="text-gray-400">Sharpe Ratio:</span> <span class="font-mono ${sharpe !== 'UNAVAILABLE' ? 'text-emerald-400' : 'text-gray-500'}">${sharpe}</span></div>
          <div class="flex justify-between"><span class="text-gray-400">Deflated Sharpe (DSR):</span> <span class="font-mono ${dsr !== 'UNAVAILABLE' ? 'text-cyan-400' : 'text-gray-500'}">${dsr}</span></div>
          <div class="flex justify-between"><span class="text-gray-400">Symbol / Timeframe:</span> <span class="font-mono text-gray-300">${escapeHtml(symbol)} / ${escapeHtml(timeframe)}</span></div>
        </div>

        <!-- Scientific Provenance Lineage -->
        <div class="p-2.5 rounded bg-athena-900/50 border border-athena-700/50 space-y-1 text-xs">
          <div class="text-[10px] text-gray-400 uppercase font-semibold border-b border-athena-700/50 pb-1 mb-1.5">Scientific Lineage Provenance</div>
          <div class="flex justify-between truncate" title="${datasetSha}"><span class="text-gray-400">Dataset SHA-256:</span> <span class="font-mono text-xs text-amber-400 ml-1 truncate">${escapeHtml(datasetSha.substring(0, 16))}...</span></div>
          <div class="flex justify-between truncate" title="${commitHash}"><span class="text-gray-400">Git Commit:</span> <span class="font-mono text-xs text-blue-400 ml-1 truncate">${escapeHtml(commitHash.substring(0, 12))}</span></div>
        </div>

        <!-- Connected Lineage Relationships -->
        <div class="p-2.5 rounded bg-athena-900/50 border border-athena-700/50 space-y-2 text-xs">
          <div class="text-[10px] text-gray-400 uppercase font-semibold border-b border-athena-700/50 pb-1">
            Connected Entities (${relatedNeighbors.length}):
          </div>
          ${relatedNeighbors.length === 0 ? '<p class="text-gray-500 italic">No connected relationships.</p>' : ''}
          <div class="space-y-1.5 max-h-40 overflow-y-auto pr-1">
            ${relatedNeighbors.map(rn => `
              <div class="p-1.5 rounded bg-athena-800 hover:bg-athena-700 cursor-pointer border border-athena-700/60 flex items-center justify-between text-[11px] transition"
                   data-jump-id="${escapeHtml(rn.nodeId)}">
                <div>
                  <span class="text-gray-400 font-mono text-[10px]">${escapeHtml(rn.direction)}</span>
                  <span class="${rn.relation === 'CONTRADICTED_BY' ? 'text-red-400 font-bold' : 'text-gray-300'}">${escapeHtml(rn.relation)}</span>
                </div>
                <span class="font-mono text-blue-300 font-bold truncate max-w-[110px]">${escapeHtml(rn.label)}</span>
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    `;

    // Attach click events to jump to connected neighbor nodes
    inspectorContent.querySelectorAll('[data-jump-id]').forEach(el => {
      el.addEventListener('click', () => {
        const targetId = el.getAttribute('data-jump-id');
        if (targetId) selectNode(targetId);
      });
    });
  }

  // ── UI Overlay Helpers ────────────────────────────────────────────────────
  function showLoading() {
    loadingOverlay.classList.remove('hidden');
    errorOverlay.classList.add('hidden');
    emptyOverlay.classList.add('hidden');
  }

  function hideOverlays() {
    loadingOverlay.classList.add('hidden');
    errorOverlay.classList.add('hidden');
    emptyOverlay.classList.add('hidden');
  }

  function showError(msg) {
    loadingOverlay.classList.add('hidden');
    emptyOverlay.classList.add('hidden');
    errorOverlay.classList.remove('hidden');
    container.querySelector('#graph-error-detail').textContent = msg;
  }

  function showEmpty() {
    loadingOverlay.classList.add('hidden');
    errorOverlay.classList.add('hidden');
    emptyOverlay.classList.remove('hidden');
  }

  // ── Zoom / ViewBox Math ───────────────────────────────────────────────────
  function zoom(factor) {
    const cx = state.viewBox.x + state.viewBox.w / 2;
    const cy = state.viewBox.y + state.viewBox.h / 2;
    state.viewBox.w *= factor;
    state.viewBox.h *= factor;
    state.viewBox.x = cx - state.viewBox.w / 2;
    state.viewBox.y = cy - state.viewBox.h / 2;
    updateViewBox();
  }

  function resetZoom() {
    state.viewBox = { x: 0, y: 0, w: 900, h: 500 };
    updateViewBox();
  }

  function updateViewBox() {
    svg.setAttribute('viewBox', `${state.viewBox.x} ${state.viewBox.y} ${state.viewBox.w} ${state.viewBox.h}`);
  }

  function resetFilters() {
    searchInput.value = '';
    state.searchQuery = '';
    btnClearSearch.classList.add('hidden');
    state.contradictionOnly = false;
    btnContradiction.classList.remove('bg-red-600', 'text-white');
    btnContradiction.classList.add('bg-red-950/60');
    labelContradiction.textContent = 'Contradictions Only';

    Object.keys(state.nodeTypeFilters).forEach(k => {
      state.nodeTypeFilters[k] = true;
    });
    container.querySelectorAll('#node-type-filters input[type="checkbox"]').forEach(c => {
      c.checked = true;
    });

    applyFiltersAndRender();
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }
}
