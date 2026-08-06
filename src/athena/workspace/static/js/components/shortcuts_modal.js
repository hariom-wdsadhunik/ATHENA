/**
 * Module 15: Keyboard Shortcuts & Accessibility Help Component (ENG-21).
 */

export function renderShortcutsView(container, store) {
  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-xl font-bold text-gray-100 flex items-center space-x-2">
            <span>⌨️</span> <span>Keyboard Shortcuts & Accessibility</span>
          </h2>
          <p class="text-xs text-gray-400 mt-1">Full keyboard navigation shortcuts and WCAG 2.2 AA accessibility map.</p>
        </div>
      </div>

      <div class="bg-athena-800 rounded-lg border border-athena-700 p-6 space-y-4">
        <h3 class="text-sm font-bold text-gray-200 border-b border-athena-700 pb-2">Global Keyboard Shortcuts</h3>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span>Command Palette & Search</span>
            <kbd class="bg-athena-700 px-2 py-0.5 rounded font-mono text-blue-300">Ctrl + K</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span>Close Modals / Overlays</span>
            <kbd class="bg-athena-700 px-2 py-0.5 rounded font-mono text-gray-300">ESC</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span>Go to Experiment Timeline</span>
            <kbd class="bg-athena-700 px-2 py-0.5 rounded font-mono text-purple-300">g e</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span>Go to Knowledge Graph</span>
            <kbd class="bg-athena-700 px-2 py-0.5 rounded font-mono text-purple-300">g k</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span>Go to Scientist Chat</span>
            <kbd class="bg-athena-700 px-2 py-0.5 rounded font-mono text-purple-300">g s</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span>Go to Director Dashboard</span>
            <kbd class="bg-athena-700 px-2 py-0.5 rounded font-mono text-purple-300">g d</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span>Go to Campaign Dashboard</span>
            <kbd class="bg-athena-700 px-2 py-0.5 rounded font-mono text-purple-300">g c</kbd>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-athena-900 rounded border border-athena-700">
            <span>Keyboard Shortcuts Help</span>
            <kbd class="bg-athena-700 px-2 py-0.5 rounded font-mono text-yellow-300">?</kbd>
          </div>
        </div>
      </div>
    </div>
  `;
}
