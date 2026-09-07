/**
 * Module 3: Scientist Workspace Component (ENG-21 / ENG-29 / Task 21.8).
 * AI Research Scientist Q&A chat interface, evidence grounding inspector,
 * citation validator, proposal builder, and human approval dispatch workflow.
 */

export function renderScientistView(container, store) {
  container.innerHTML = `
    <div class="space-y-6 h-full flex flex-col">
      <!-- Header Bar & Provider Settings Banner -->
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-athena-700 pb-4">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>🤖</span> <span>AI Research Scientist Workspace</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Zero-hallucination quantitative research reasoning engine with empirical citation validation.</p>
        </div>

        <!-- Provider Status Badge -->
        <div class="flex items-center space-x-3 bg-athena-800 border border-athena-700 p-2.5 rounded-lg text-xs" id="scientist-settings-badge">
          <div class="flex items-center space-x-2">
            <span class="text-gray-400">Provider:</span>
            <span id="stg-provider" class="font-mono text-blue-400 font-semibold">NVIDIA</span>
          </div>
          <span class="text-athena-600">|</span>
          <div class="flex items-center space-x-2">
            <span class="text-gray-400">Key:</span>
            <span id="stg-key-status" class="px-2 py-0.5 rounded font-mono text-[10px] font-bold bg-amber-900/50 text-amber-300 border border-amber-700/50">
              Checking...
            </span>
          </div>
        </div>
      </div>

      <!-- Research Input Panel -->
      <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 space-y-4 shadow-lg">
        <div class="text-xs font-semibold text-gray-300 uppercase tracking-wider">Formulate Quantitative Hypothesis</div>
        
        <div class="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div class="md:col-span-2">
            <label class="block text-[11px] text-gray-400 mb-1">Target Research Question</label>
            <input type="text" id="sci-question" placeholder="e.g. Evaluate MeanReversionStrategy robustness on EURUSD M15" class="w-full bg-athena-900 border border-athena-700 rounded px-3 py-2 text-xs text-gray-200 focus:outline-none focus:border-blue-500">
          </div>
          <div>
            <label class="block text-[11px] text-gray-400 mb-1">Target Strategy</label>
            <select id="sci-strategy" class="w-full bg-athena-900 border border-athena-700 rounded px-3 py-2 text-xs text-gray-200 focus:outline-none">
              <option value="MeanReversionStrategy">MeanReversionStrategy</option>
              <option value="TrendFollowingStrategy">TrendFollowingStrategy</option>
            </select>
          </div>
          <div>
            <label class="block text-[11px] text-gray-400 mb-1">Asset Symbol & Timeframe</label>
            <div class="flex space-x-2">
              <input type="text" id="sci-symbol" value="EURUSD" placeholder="Symbol" class="w-1/2 bg-athena-900 border border-athena-700 rounded px-2 py-2 text-xs text-gray-200 focus:outline-none">
              <input type="text" id="sci-timeframe" value="M15" placeholder="TF" class="w-1/2 bg-athena-900 border border-athena-700 rounded px-2 py-2 text-xs text-gray-200 focus:outline-none">
            </div>
          </div>
        </div>

        <div class="flex justify-end space-x-3 pt-2">
          <button id="btn-sci-reason" class="bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs px-5 py-2 rounded transition flex items-center space-x-2">
            <span>⚡</span>
            <span>Execute Grounded Reasoning & Proposal</span>
          </button>
        </div>
      </div>

      <!-- Pipeline Execution Output Container -->
      <div id="sci-pipeline-output" class="hidden space-y-6">
        
        <!-- Evidence Grounding & Citation Validation Grid -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <!-- Evidence Bundle Card -->
          <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 space-y-3">
            <div class="flex items-center justify-between border-b border-athena-700 pb-2">
              <span class="text-xs font-bold text-gray-300 flex items-center space-x-1">
                <span>📦</span> <span>Evidence Grounding Bundle</span>
              </span>
              <span id="out-bundle-id" class="text-[10px] font-mono text-blue-400 bg-athena-900 px-2 py-0.5 rounded">
                BUNDLE_ID
              </span>
            </div>
            <div class="text-xs space-y-1.5 text-gray-300">
              <div><span class="text-gray-500">Question:</span> <span id="out-evidence-q" class="italic text-gray-200"></span></div>
              <div><span class="text-gray-500">Empirical Records:</span> <span id="out-evidence-records" class="font-mono text-green-400"></span></div>
              <div><span class="text-gray-500">Resolved Dataset:</span> <span id="out-evidence-ds" class="font-mono text-amber-400"></span></div>
            </div>
          </div>

          <!-- Citation Validation Card -->
          <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 space-y-3">
            <div class="flex items-center justify-between border-b border-athena-700 pb-2">
              <span class="text-xs font-bold text-gray-300 flex items-center space-x-1">
                <span>🛡️</span> <span>Deterministic Citation Validator</span>
              </span>
              <span id="out-validation-badge" class="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-green-900/50 text-green-300 border border-green-700/50">
                VALIDATED
              </span>
            </div>
            <div class="text-xs space-y-1.5 text-gray-300">
              <div><span class="text-gray-500">Verified Citations:</span> <span id="out-citations-count" class="font-mono text-blue-300"></span></div>
              <div><span class="text-gray-500">Reasoning Source:</span> <span id="out-reasoning-source" class="font-mono text-purple-300"></span></div>
            </div>
          </div>
        </div>

        <!-- Scientist Response Text Box -->
        <div class="bg-athena-800 p-4 rounded-lg border border-athena-700 space-y-2">
          <div class="text-xs font-bold text-blue-400 flex items-center space-x-2">
            <span>🤖 Scientist Synthesis & Conclusions</span>
          </div>
          <p id="out-scientist-text" class="text-xs text-gray-200 leading-relaxed bg-athena-900/60 p-3 rounded border border-athena-700/50 font-mono"></p>
        </div>

        <!-- Validated Research Proposal & Approval Sign-off Panel -->
        <div id="out-proposal-panel" class="bg-athena-800 p-5 rounded-lg border border-athena-700 space-y-4 shadow-xl">
          <div class="flex items-center justify-between border-b border-athena-700 pb-3">
            <div>
              <div class="text-sm font-bold text-gray-100 flex items-center space-x-2">
                <span>📑</span> <span>Validated Research Proposal</span>
              </div>
              <p class="text-[11px] text-gray-400 mt-0.5">Automated proposal generated by ScientistProposalBuilder ready for Human Approval.</p>
            </div>
            <span id="out-approval-status" class="text-xs font-mono font-bold px-3 py-1 rounded bg-amber-900/50 text-amber-300 border border-amber-700/50">
              PENDING APPROVAL
            </span>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <div class="bg-athena-900 p-3 rounded border border-athena-700 space-y-1">
              <span class="text-gray-500 text-[10px]">PROPOSAL ID</span>
              <div id="prop-id" class="font-mono text-blue-300 font-semibold">PROP_...</div>
            </div>
            <div class="bg-athena-900 p-3 rounded border border-athena-700 space-y-1">
              <span class="text-gray-500 text-[10px]">TARGET STRATEGY</span>
              <div id="prop-strategy" class="font-mono text-green-300 font-semibold">MeanReversionStrategy</div>
            </div>
            <div class="bg-athena-900 p-3 rounded border border-athena-700 space-y-1">
              <span class="text-gray-500 text-[10px]">TARGET DATASET</span>
              <div id="prop-dataset" class="font-mono text-amber-300 font-semibold">DS_000001</div>
            </div>
          </div>

          <!-- Human Approval & Campaign Dispatch Buttons -->
          <div class="flex items-center justify-between pt-3 border-t border-athena-700">
            <div class="text-[11px] text-gray-400">
              <span>Human Authorization Gate Enforced</span>
            </div>
            <div class="flex items-center space-x-3">
              <button id="btn-prop-reject" class="bg-red-900/50 hover:bg-red-800 text-red-200 border border-red-700/50 text-xs px-3 py-1.5 rounded transition">
                Reject Proposal
              </button>
              <button id="btn-prop-approve" class="bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs px-4 py-1.5 rounded transition">
                Approve Proposal
              </button>
              <button id="btn-prop-dispatch" disabled class="bg-blue-600/40 text-gray-400 border border-blue-800 cursor-not-allowed font-semibold text-xs px-4 py-1.5 rounded transition">
                Dispatch Campaign
              </button>
            </div>
          </div>
        </div>

      </div>
    </div>
  `;

  // Fetch settings on mount
  fetchSettings();

  const btnReason = container.querySelector('#btn-sci-reason');
  if (btnReason) {
    btnReason.addEventListener('click', handleReasoning);
  }

  async function fetchSettings() {
    try {
      const data = await window.apiClient.getScientistSettings();
      const elemProvider = container.querySelector('#stg-provider');
      const elemKeyStatus = container.querySelector('#stg-key-status');

      if (elemProvider) elemProvider.textContent = data.provider_name.toUpperCase() + ` (${data.default_model})`;
      if (elemKeyStatus) {
        if (data.api_key_configured) {
          elemKeyStatus.className = 'px-2 py-0.5 rounded font-mono text-[10px] font-bold bg-green-900/50 text-green-300 border border-green-700/50';
          elemKeyStatus.textContent = 'API Key Active (NVIDIA NIM)';
        } else {
          elemKeyStatus.className = 'px-2 py-0.5 rounded font-mono text-[10px] font-bold bg-amber-900/50 text-amber-300 border border-amber-700/50';
          elemKeyStatus.textContent = 'Offline Fallback Active';
        }
      }
    } catch (e) {
      console.warn('Failed to fetch Scientist settings', e);
    }
  }

  async function handleReasoning() {
    const question = container.querySelector('#sci-question').value.trim();
    const strategy = container.querySelector('#sci-strategy').value;
    const symbol = container.querySelector('#sci-symbol').value.trim();
    const timeframe = container.querySelector('#sci-timeframe').value.trim();

    if (!question) {
      alert('Please enter a research question.');
      return;
    }

    const outputContainer = container.querySelector('#sci-pipeline-output');
    outputContainer.classList.remove('hidden');

    try {
      const data = await window.apiClient.executeScientistReasoning({
        question: question,
        strategy_names: [strategy],
        dataset_id: "DS_000001",
        submit_for_approval: true
      });

      renderPipelineResults(data);
    } catch (e) {
      alert(`Scientist pipeline error: ${e.message}`);
    }
  }

  function renderPipelineResults(data) {
    const bundle = data.evidence_bundle || {};
    const resp = data.scientist_response || {};
    const val = data.citation_validation || {};
    const propBuild = data.proposal_build || {};
    const req = data.approval_request || {};

    // Render Evidence Card
    container.querySelector('#out-bundle-id').textContent = bundle.bundle_id || 'N/A';
    container.querySelector('#out-evidence-q').textContent = bundle.question || '';
    container.querySelector('#out-evidence-records').textContent = `${(bundle.experiments || []).length} Records`;
    container.querySelector('#out-evidence-ds').textContent = bundle.target_dataset_id || 'DS_000001';

    // Render Validation Card
    const valBadge = container.querySelector('#out-validation-badge');
    valBadge.textContent = val.status || 'VALID';
    container.querySelector('#out-citations-count').textContent = `${(val.validated_citation_ids || []).length} Verified`;
    container.querySelector('#out-reasoning-source').textContent = data.reasoning_source || 'deterministic_fallback';

    // Render Scientist Text
    container.querySelector('#out-scientist-text').textContent = resp.summary_conclusion || resp.findings_summary || 'Analysis complete.';

    // Render Proposal & Approval Request
    if (propBuild.proposal && req) {
      const prop = propBuild.proposal;
      container.querySelector('#prop-id').textContent = prop.proposal_id;
      container.querySelector('#prop-strategy').textContent = prop.target_strategy;
      container.querySelector('#prop-dataset').textContent = prop.target_dataset_id;

      const appStatus = container.querySelector('#out-approval-status');
      appStatus.textContent = req.status;

      const btnApprove = container.querySelector('#btn-prop-approve');
      const btnReject = container.querySelector('#btn-prop-reject');
      const btnDispatch = container.querySelector('#btn-prop-dispatch');

      btnApprove.onclick = async () => {
        try {
          const res = await window.apiClient.approveProposal(prop.proposal_id);
          appStatus.textContent = res.status;
          appStatus.className = 'text-xs font-mono font-bold px-3 py-1 rounded bg-green-900/50 text-green-300 border border-green-700/50';
          btnDispatch.disabled = false;
          btnDispatch.className = 'bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs px-4 py-1.5 rounded transition cursor-pointer';
        } catch (err) {
          alert(`Approval failed: ${err.message}`);
        }
      };

      btnReject.onclick = async () => {
        try {
          const res = await window.apiClient.rejectProposal(prop.proposal_id, 'Rejected via Scientist UI');
          appStatus.textContent = res.status;
          appStatus.className = 'text-xs font-mono font-bold px-3 py-1 rounded bg-red-900/50 text-red-300 border border-red-700/50';
          btnDispatch.disabled = true;
          btnDispatch.className = 'bg-blue-600/40 text-gray-400 border border-blue-800 cursor-not-allowed font-semibold text-xs px-4 py-1.5 rounded transition';
        } catch (err) {
          alert(`Rejection failed: ${err.message}`);
        }
      };

      btnDispatch.onclick = async () => {
        try {
          const camp = await window.apiClient.dispatchProposal(prop.proposal_id);
          alert(`Campaign successfully created and dispatched!\nCampaign ID: ${camp.campaign_id}`);
        } catch (err) {
          alert(`Dispatch failed: ${err.message}`);
        }
      };
    }
  }
}
