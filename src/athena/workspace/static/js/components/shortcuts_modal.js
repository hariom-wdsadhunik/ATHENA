/**
 * Module 15: Keyboard Shortcuts & Accessibility Help Component (ENG-21).
 */

export function renderShortcutsView(container, store) {
  container.innerHTML = `
    <div class="space-y-6 max-w-4xl">
      <div class="flex items-center justify-between border-b border-athena-700 pb-3">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2 font-mono">
            <span class="text-gray-400 font-bold">[//]</span> <span>Keyboard Shortcuts & System Navigation</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Full terminal keystroke navigation and command bindings.</p>
        </div>
      </div>

      <div class="bg-athena-800 rounded border border-athena-700 p-6 space-y-4">
        <h3 class="text-xs font-bold text-gray-200 uppercase tracking-wider font-mono border-b border-athena-700 pb-2">[GLOBAL NAVIGATION KEYSTROKES]</h3>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs font-mono">
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Dashboard Home</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">g h</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Research Workspace</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">g r</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Experiment Explorer</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">g e</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Campaign Manager</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">g c</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Dataset Management</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">g a</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Knowledge Graph</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">g k</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Scientist Chat</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">g s</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Director Dashboard</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">g d</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Command Palette</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">Ctrl + K</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span class="text-gray-300">Close Modals / Overlays</span>
            <kbd class="bg-athena-800 px-2 py-0.5 rounded font-mono text-gray-100 border border-athena-600">ESC</kbd>
          </div>
        </div>
      </div>
    </div>
  `;
}
