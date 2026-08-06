/**
 * Module 13: Live Monitoring Component (ENG-21).
 * Live trial execution progress, WebSocket event stream, and log output.
 */

export function renderProgressView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>📈</span> <span>Live Progress & Log Streaming</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Real-time WebSocket trial execution progress, FSM state transitions, and live logs.</p>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 p-4 space-y-3">
        <div class="text-xs font-bold text-gray-200 flex items-center justify-between border-b border-athena-700 pb-2">
          <span>WebSocket Event Stream (`/ws/events`)</span>
          <span class="text-green-400 font-mono text-[11px]">STREAMING</span>
        </div>
        <div class="bg-athena-900 p-4 rounded border border-athena-700 font-mono text-xs text-gray-300 space-y-1 max-h-64 overflow-y-auto" id="live-log-stream">
          <div class="text-gray-500">[INFO] Subscribed to ws://localhost:8000/ws/events</div>
          <div class="text-gray-400">[SYSTEM] Director FSM State: IDLE</div>
        </div>
      </div>
    </div>
  `;
}
