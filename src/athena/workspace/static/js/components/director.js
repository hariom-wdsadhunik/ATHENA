/**
 * Module 4: Director Dashboard Component (ENG-21).
 * Autonomous Research Director FSM lifecycle monitor & approval gate queue.
 */

import { shortcutManager } from '../shortcuts.js';

export function renderDirectorView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>🎯</span> <span>Autonomous Research Director Dashboard</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Level 10 supervisor managing research objectives, budget allocation, FSM lifecycle, and sign-offs.</p>
        </div>
        <div class="flex items-center space-x-2">
          <button id="btn-run-director" class="bg-blue-600 hover:bg-blue-500 text-white text-xs px-3 py-1.5 rounded transition">Trigger Director Lifecycle</button>
        </div>
      </div>

      <!-- FSM State Pipeline & Compute Gauge -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 space-y-2">
          <div class="text-xs text-gray-400">Current FSM State</div>
          <div class="text-2xl font-bold text-blue-400 font-mono" id="dir-fsm-state">IDLE</div>
          <div class="text-[11px] text-gray-500">8-State Deterministic Lifecycle Machine</div>
        </div>

        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 space-y-2">
          <div class="text-xs text-gray-400">Compute Budget Used</div>
          <div class="text-2xl font-bold text-green-400 font-mono" id="dir-budget-trials">0 / 100 Trials</div>
          <div class="w-full bg-athena-700 h-1.5 rounded-full overflow-hidden mt-1">
            <div class="bg-green-500 h-full w-[0%]" id="dir-budget-bar"></div>
          </div>
        </div>

        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 space-y-2">
          <div class="text-xs text-gray-400">Pending Sign-off Requests</div>
          <div class="text-2xl font-bold text-amber-400 font-mono" id="dir-pending-count">0 Pending</div>
          <div class="text-[11px] text-amber-400/80">Human Approval Gate Enforced</div>
        </div>
      </div>

      <!-- EVR Prioritized Objectives Table -->
      <div class="bg-athena-800 rounded-lg border border-athena-700 overflow-hidden">
        <div class="p-3 border-b border-athena-700 bg-athena-800/80 text-xs font-semibold text-gray-300 flex items-center justify-between">
          <span>Prioritized Research Objectives (EVR Ranking)</span>
          <span class="text-[11px] text-gray-500 font-mono">0-1 Knapsack Knapsack Allocated</span>
        </div>
        <div class="divide-y divide-athena-700" id="dir-objectives-feed">
          <div class="p-4 text-center text-xs text-gray-500">No active research objectives prioritized yet. Click 'Trigger Director Lifecycle'.</div>
        </div>
      </div>
    </div>
  `;

  fetchDirectorStatus();

  const btnRun = container.querySelector('#btn-run-director');
  if (btnRun) btnRun.addEventListener('click', runDirectorCycle);

  async function fetchDirectorStatus() {
    try {
      const res = await fetch('/api/v1/director/status');
      const data = await res.json();

      const fsmElem = container.querySelector('#dir-fsm-state');
      const trialsElem = container.querySelector('#dir-budget-trials');
      const barElem = container.querySelector('#dir-budget-bar');
      const pendingElem = container.querySelector('#dir-pending-count');

      if (fsmElem) fsmElem.textContent = data.state || 'IDLE';
      if (trialsElem) trialsElem.textContent = `${data.trials_used || 0} / ${data.max_trials || 100} Trials`;
      if (barElem) {
        const pct = Math.min(100, ((data.trials_used || 0) / (data.max_trials || 100)) * 100);
        barElem.style.width = `${pct}%`;
      }
      if (pendingElem) pendingElem.textContent = `${data.pending_approvals_count || 0} Pending`;
    } catch (e) {
      console.warn('Director status fetch failed', e);
    }
  }

  async function runDirectorCycle() {
    shortcutManager.toggleApprovalModal(true, {
      action: 'Run Autonomous Director Lifecycle Cycle',
      description: 'System audit, EVR objective prioritization, and Knapsack compute allocation.',
      token: 'DIR_' + Math.random().toString(36).substring(2, 8).toUpperCase()
    });

    const confirmBtn = document.getElementById('btn-approval-confirm');
    const cancelBtn = document.getElementById('btn-approval-cancel');

    const handleConfirm = async () => {
      shortcutManager.toggleApprovalModal(false);
      try {
        const res = await fetch('/api/v1/director/monitor', { method: 'POST' });
        const data = await res.json();
        fetchDirectorStatus();
      } catch (e) {
        alert('Failed to trigger director lifecycle: ' + e.message);
      }
      cleanup();
    };

    const handleCancel = () => {
      shortcutManager.toggleApprovalModal(false);
      cleanup();
    };

    const cleanup = () => {
      confirmBtn.removeEventListener('click', handleConfirm);
      cancelBtn.removeEventListener('click', handleCancel);
    };

    confirmBtn.addEventListener('click', handleConfirm);
    cancelBtn.addEventListener('click', handleCancel);
  }
}
