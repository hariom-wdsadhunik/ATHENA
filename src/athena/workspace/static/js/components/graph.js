/**
 * Module 2: Knowledge Graph Explorer Component (ENG-21).
 * Interactive network graph visualizer for research findings and evidence.
 */

export function renderGraphView(container, store) {
  container.innerHTML = `
    <div class="space-y-6 h-full flex flex-col">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>🕸️</span> <span>Knowledge Graph Explorer</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Interactive network topology linking strategies, findings, evidence, and contradictions.</p>
        </div>
        <div class="flex items-center space-x-2">
          <button id="btn-build-graph" class="bg-blue-600 hover:bg-blue-500 text-white text-xs px-3 py-1 rounded transition">Rebuild Knowledge Graph</button>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-4 gap-4 flex-1">
        <!-- Canvas Graph Container -->
        <div class="md:col-span-3 bg-athena-800 rounded-lg border border-athena-700 p-4 relative flex flex-col justify-between min-h-[450px]" id="graph-viewport">
          <div class="flex items-center justify-between text-xs text-gray-400 mb-2">
            <span>Network Graph Canvas View</span>
            <span class="font-mono text-purple-400" id="graph-node-count">0 Nodes | 0 Edges</span>
          </div>

          <!-- SVG Simulated Graph -->
          <div class="flex-1 flex items-center justify-center border border-athena-700/50 rounded bg-athena-900/60 p-6 relative overflow-hidden" id="svg-graph-container">
            <svg class="w-full h-full min-h-[350px]" viewBox="0 0 800 400" id="graph-svg">
              <defs>
                <marker id="arrow" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#4B5563" />
                </marker>
              </defs>
              <g id="graph-edges"></g>
              <g id="graph-nodes"></g>
            </svg>
          </div>
        </div>

        <!-- Node Inspector Sidebar -->
        <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 flex flex-col justify-between">
          <div>
            <h3 class="text-xs font-bold text-gray-200 border-b border-athena-700 pb-2 mb-3">Node Inspector</h3>
            <div id="node-inspector-content" class="text-xs text-gray-400 space-y-2">
              <p class="italic text-gray-500">Click any node on the graph canvas to inspect findings, confidence scores, and citations.</p>
            </div>
          </div>

          <div class="border-t border-athena-700 pt-3 text-[11px] text-gray-500 space-y-1">
            <div class="flex items-center space-x-2"><span class="w-2.5 h-2.5 rounded-full bg-blue-500"></span> <span>Finding Node</span></div>
            <div class="flex items-center space-x-2"><span class="w-2.5 h-2.5 rounded-full bg-purple-500"></span> <span>Strategy Node</span></div>
            <div class="flex items-center space-x-2"><span class="w-2.5 h-2.5 rounded-full bg-red-500"></span> <span>Contradiction Link</span></div>
          </div>
        </div>
      </div>
    </div>
  `;

  fetchGraphData();

  const btnBuild = container.querySelector('#btn-build-graph');
  if (btnBuild) btnBuild.addEventListener('click', fetchGraphData);

  async function fetchGraphData() {
    try {
      const res = await fetch('/api/v1/knowledge/graph');
      const data = await res.json();

      const nodes = data.nodes || [];
      const edges = data.edges || [];

      const nodeCountElem = container.querySelector('#graph-node-count');
      if (nodeCountElem) nodeCountElem.textContent = `${nodes.length} Nodes | ${edges.length} Edges`;

      renderSVGGraph(nodes, edges);
    } catch (e) {
      console.warn('Graph API fallback', e);
      renderMockGraph();
    }
  }

  function renderSVGGraph(nodes, edges) {
    const nodesGroup = container.querySelector('#graph-nodes');
    const edgesGroup = container.querySelector('#graph-edges');
    const inspector = container.querySelector('#node-inspector-content');

    if (!nodesGroup || !edgesGroup) return;

    if (nodes.length === 0) {
      renderMockGraph();
      return;
    }

    // Positions layout
    const coords = {};
    nodes.forEach((n, idx) => {
      const angle = (idx / nodes.length) * 2 * Math.PI;
      const radius = 140;
      coords[n.id] = {
        x: 400 + radius * Math.cos(angle),
        y: 200 + radius * Math.sin(angle),
      };
    });

    edgesGroup.innerHTML = edges.map(e => {
      const src = coords[e.source];
      const tgt = coords[e.target];
      if (!src || !tgt) return '';
      const color = e.relationship === 'CONTRADICTS' ? '#EF4444' : '#4B5563';
      return `<line x1="${src.x}" y1="${src.y}" x2="${tgt.x}" y2="${tgt.y}" stroke="${color}" stroke-width="1.5" stroke-dasharray="${e.relationship === 'CONTRADICTS' ? '4' : 'none'}" />`;
    }).join('');

    nodesGroup.innerHTML = nodes.map(n => {
      const pos = coords[n.id] || { x: 400, y: 200 };
      const color = n.type === 'strategy' ? '#8B5CF6' : '#3B82F6';
      return `
        <g class="cursor-pointer node-group" data-id="${n.id}">
          <circle cx="${pos.x}" cy="${pos.y}" r="16" fill="${color}" stroke="#1F2937" stroke-width="2" class="hover:r-18 transition-all" />
          <text x="${pos.x}" y="${pos.y + 28}" text-anchor="middle" fill="#D1D5DB" font-size="10" font-family="monospace">${n.label || n.id}</text>
        </g>
      `;
    }).join('');

    container.querySelectorAll('.node-group').forEach(el => {
      el.addEventListener('click', () => {
        const id = el.getAttribute('data-id');
        const targetNode = nodes.find(n => n.id === id);
        if (inspector && targetNode) {
          inspector.innerHTML = `
            <div class="space-y-2">
              <div class="font-bold text-gray-200 font-mono">${targetNode.id}</div>
              <div><span class="text-gray-500">Label:</span> <span class="text-gray-300">${targetNode.label || 'N/A'}</span></div>
              <div><span class="text-gray-500">Type:</span> <span class="text-blue-400">${targetNode.type}</span></div>
              <div><span class="text-gray-500">Confidence:</span> <span class="text-green-400 font-mono">${(targetNode.confidence || 0.85).toFixed(2)}</span></div>
            </div>
          `;
        }
      });
    });
  }

  function renderMockGraph() {
    const mockNodes = [
      { id: 'FND_01', label: 'MeanReversion BTC 1m', type: 'finding', confidence: 0.95 },
      { id: 'FND_02', label: 'TrendFollowing SOL 5m', type: 'finding', confidence: 0.88 },
      { id: 'STR_MR', label: 'MeanReversionStrategy', type: 'strategy', confidence: 0.90 },
    ];
    const mockEdges = [
      { source: 'FND_01', target: 'STR_MR', relationship: 'SUPPORTS' },
      { source: 'FND_02', target: 'FND_01', relationship: 'CONTRADICTS' },
    ];
    renderSVGGraph(mockNodes, mockEdges);
  }
}
