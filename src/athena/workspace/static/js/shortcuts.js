/**
 * Keyboard Shortcuts & Command Palette Manager (ENG-21).
 * Handles Ctrl+K, ESC, g e, g k, g s, g d, g c, ? keys.
 */

import { router } from './router.js';

export class ShortcutManager {
  constructor() {
    this.keyBuffer = '';
    this.bufferTimeout = null;
  }

  init() {
    document.addEventListener('keydown', (e) => this.handleKeyDown(e));

    const btnCmd = document.getElementById('btn-cmd-palette');
    if (btnCmd) {
      btnCmd.addEventListener('click', () => this.toggleCmdPalette(true));
    }

    const modalCmd = document.getElementById('cmd-palette-modal');
    if (modalCmd) {
      modalCmd.addEventListener('click', (e) => {
        if (e.target === modalCmd) this.toggleCmdPalette(false);
      });
    }

    const btnShortcuts = document.getElementById('btn-shortcuts-help');
    if (btnShortcuts) {
      btnShortcuts.addEventListener('click', () => router.navigate('shortcuts'));
    }
  }

  handleKeyDown(e) {
    // Ctrl+K -> Command Palette
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      this.toggleCmdPalette(true);
      return;
    }

    // ESC -> Close Modals
    if (e.key === 'Escape') {
      this.toggleCmdPalette(false);
      this.toggleApprovalModal(false);
      return;
    }

    // Ignore single key navigation shortcuts if user is typing in input/textarea
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) {
      return;
    }

    // '?' -> Shortcuts help view
    if (e.key === '?') {
      e.preventDefault();
      router.navigate('shortcuts');
      return;
    }

    // Quick navigation sequences (g e, g k, g s, g d, g c)
    const char = e.key.toLowerCase();
    this.keyBuffer += char;

    if (this.bufferTimeout) clearTimeout(this.bufferTimeout);
    this.bufferTimeout = setTimeout(() => { this.keyBuffer = ''; }, 600);

    if (this.keyBuffer === 'gh') {
      router.navigate('dashboard');
      this.keyBuffer = '';
    } else if (this.keyBuffer === 'gr') {
      router.navigate('research');
      this.keyBuffer = '';
    } else if (this.keyBuffer === 'ga') {
      router.navigate('datasets');
      this.keyBuffer = '';
    } else if (this.keyBuffer === 'ge') {
      router.navigate('experiments');
      this.keyBuffer = '';
    } else if (this.keyBuffer === 'gk') {
      router.navigate('graph');
      this.keyBuffer = '';
    } else if (this.keyBuffer === 'gs') {
      router.navigate('scientist');
      this.keyBuffer = '';
    } else if (this.keyBuffer === 'gd') {
      router.navigate('director');
      this.keyBuffer = '';
    } else if (this.keyBuffer === 'gc') {
      router.navigate('campaigns');
      this.keyBuffer = '';
    }
  }

  toggleCmdPalette(show) {
    const modal = document.getElementById('cmd-palette-modal');
    const input = document.getElementById('cmd-input');
    if (!modal) return;
    if (show) {
      modal.classList.remove('hidden');
      if (input) {
        input.value = '';
        input.focus();
      }
    } else {
      modal.classList.add('hidden');
    }
  }

  toggleApprovalModal(show, details = null) {
    const modal = document.getElementById('human-approval-modal');
    const body = document.getElementById('approval-modal-body');
    if (!modal) return;
    if (show) {
      modal.classList.remove('hidden');
      if (body && details) {
        body.innerHTML = `
          <div><strong>Action:</strong> ${details.action}</div>
          <div><strong>Details:</strong> ${details.description}</div>
          <div><strong>Token:</strong> <span class="font-mono text-blue-400">${details.token || 'AUTO_GEN'}</span></div>
        `;
      }
    } else {
      modal.classList.add('hidden');
    }
  }
}

export const shortcutManager = new ShortcutManager();
