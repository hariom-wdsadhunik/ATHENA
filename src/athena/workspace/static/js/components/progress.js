/**
 * Module 13: Live Monitoring Component (ENG-21 / BLK-02).
 * Real-time WebSocket trial execution progress, FSM state transitions, and live logs.
 */

import { wsClient } from '../ws.js';

export function renderProgressView(container, store) {
  container.innerHTML = `
    <div class="space-y-6 max-w-7xl mx-auto">
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-4 border-b border-athena-700 gap-3">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>📈</span> <span>Live Progress & Event Stream</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Real-time WebSocket event ingestion, Director FSM state transitions, and execution telemetry.</p>
        </div>
        <div class="flex items-center space-x-2">
          <button id="btn-ping-ws" class="px-3 py-1.5 bg-athena-800 hover:bg-athena-700 text-gray-300 border border-athena-600 rounded text-xs transition flex items-center space-x-1.5">
            <span>📡</span> <span>Ping Server</span>
          </button>
          <button id="btn-clear-stream" class="px-3 py-1.5 bg-athena-700 hover:bg-athena-600 text-gray-200 rounded text-xs transition">
            Clear Log
          </button>
        </div>
      </div>

      <!-- WebSocket Health & FSM Status Banner -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4 font-mono text-xs">
        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 flex items-center justify-between">
          <div>
            <span class="text-gray-400 block text-[10px]">WebSocket Connection</span>
            <span id="progress-ws-status" class="font-bold text-gray-200">Checking...</span>
          </div>
          <div id="progress-ws-dot" class="w-3 h-3 rounded-full bg-gray-500"></div>
        </div>
        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 flex items-center justify-between">
          <div>
            <span class="text-gray-400 block text-[10px]">Director FSM State</span>
            <span id="progress-fsm-state" class="font-bold text-blue-400">${store.directorStatus?.state || 'IDLE'}</span>
          </div>
          <span class="text-xl">🤖</span>
        </div>
        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 flex items-center justify-between">
          <div>
            <span class="text-gray-400 block text-[10px]">Events Received (Session)</span>
            <span id="progress-event-count" class="font-bold text-purple-400">0</span>
          </div>
          <span class="text-xl">⚡</span>
        </div>
      </div>

      <!-- Live Log Stream Window -->
      <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 space-y-3">
        <div class="text-xs font-bold text-gray-200 flex items-center justify-between border-b border-athena-700 pb-2">
          <span class="flex items-center space-x-2">
            <span>Incoming Event Feed</span>
            <span class="text-[10px] text-gray-500 font-mono">(/ws/events)</span>
          </span>
          <span id="progress-stream-badge" class="text-emerald-400 font-mono text-[10px] uppercase">LISTENING</span>
        </div>
        <div id="live-log-stream" class="bg-athena-900 p-4 rounded border border-athena-700 font-mono text-xs text-gray-300 space-y-2 min-h-[350px] max-h-[550px] overflow-y-auto">
          <div id="stream-empty-notice" class="text-center py-20 text-gray-500 font-sans space-y-2">
            <span class="text-3xl block">📡</span>
            <p class="text-xs font-medium text-gray-400">Waiting for runtime events...</p>
            <p class="text-[11px] text-gray-500 max-w-sm mx-auto">Events stream dynamically when research pipelines, campaigns, or Autonomous Director tasks transition states.</p>
          </div>
        </div>
      </div>
    </div>
  `;

  const stream = container.querySelector('#live-log-stream');
  const emptyNotice = container.querySelector('#stream-empty-notice');
  const wsStatus = container.querySelector('#progress-ws-status');
  const wsDot = container.querySelector('#progress-ws-dot');
  const fsmState = container.querySelector('#progress-fsm-state');
  const eventCountEl = container.querySelector('#progress-event-count');
  const btnClear = container.querySelector('#btn-clear-stream');
  const btnPing = container.querySelector('#btn-ping-ws');

  let eventCounter = 0;

  const updateConnectionUI = () => {
    const isConn = wsClient.isConnected();
    if (isConn) {
      wsStatus.textContent = 'CONNECTED';
      wsStatus.className = 'font-bold text-emerald-400';
      wsDot.className = 'w-3 h-3 rounded-full bg-emerald-500 animate-pulse';
    } else {
      wsStatus.textContent = 'DISCONNECTED / RECONNECTING';
      wsStatus.className = 'font-bold text-amber-400';
      wsDot.className = 'w-3 h-3 rounded-full bg-amber-500';
    }
  };

  const appendEventLog = (event) => {
    if (emptyNotice && emptyNotice.parentNode) {
      emptyNotice.remove();
    }

    eventCounter++;
    eventCountEl.textContent = eventCounter;

    const time = new Date().toISOString().split('T')[1].slice(0, 8);
    const row = document.createElement('div');
    row.className = 'p-2 rounded bg-athena-950/60 border border-athena-800/80 hover:border-athena-700 transition flex items-start space-x-2 text-[11px]';

    let badgeColor = 'text-blue-400 border-blue-800 bg-blue-950/40';
    if (event.event_type === 'WS_CONNECTED') badgeColor = 'text-emerald-400 border-emerald-800 bg-emerald-950/40';
    else if (event.event_type === 'WS_DISCONNECTED') badgeColor = 'text-red-400 border-red-800 bg-red-950/40';
    else if (event.event_type === 'FSM_TRANSITION') badgeColor = 'text-purple-400 border-purple-800 bg-purple-950/40';
    else if (event.event_type === 'WS_RAW_MESSAGE') badgeColor = 'text-gray-400 border-gray-700 bg-gray-900';

    row.innerHTML = `
      <span class="text-gray-500 whitespace-nowrap font-mono">[${time}]</span>
      <span class="px-1.5 py-0.5 rounded border text-[10px] font-bold ${badgeColor}">${event.event_type || 'EVENT'}</span>
      <span class="text-gray-300 font-mono break-all flex-1">${escapeHtml(JSON.stringify(event.payload || {}))}</span>
    `;

    stream.appendChild(row);
    stream.scrollTop = stream.scrollHeight;

    if (event.event_type === 'FSM_TRANSITION' && event.payload?.state) {
      fsmState.textContent = event.payload.state;
    }
  };

  btnClear.addEventListener('click', () => {
    stream.innerHTML = `
      <div class="text-center py-10 text-gray-500 font-sans text-xs">
        Log cleared. Listening for incoming events...
      </div>
    `;
    eventCounter = 0;
    eventCountEl.textContent = '0';
  });

  btnPing.addEventListener('click', () => {
    const sent = wsClient.send('ping');
    if (sent) {
      appendEventLog({ event_type: 'PING_SENT', payload: { timestamp_utc: new Date().toISOString() } });
    } else {
      appendEventLog({ event_type: 'PING_FAILED', payload: { reason: 'WebSocket not connected' } });
    }
  });

  updateConnectionUI();

  // Initial connection state log
  if (wsClient.isConnected()) {
    appendEventLog({
      event_type: 'WS_CONNECTED',
      payload: { status: 'Active connection to /ws/events established' }
    });
  }

  // Subscribe to live events
  const unsub = wsClient.subscribe((evt) => {
    updateConnectionUI();
    appendEventLog(evt);
  });

  function escapeHtml(str) {
    return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
}
