/**
 * URL Hash Router (ENG-21).
 * Maps location hash (#/timeline, #/graph, etc.) to store activeModule.
 */

import { store } from './store.js';

export class WorkspaceRouter {
  init() {
    window.addEventListener('hashchange', () => this.handleRoute());
    this.handleRoute();
  }

  handleRoute() {
    const hash = window.location.hash || '#/timeline';
    const moduleName = hash.replace('#/', '').split('?')[0];

    // Update active nav styling
    const navItems = document.querySelectorAll('.nav-item');
    navItems.forEach(item => {
      if (item.getAttribute('data-module') === moduleName) {
        item.classList.add('active');
      } else {
        item.classList.remove('active');
      }
    });

    store.setState({ activeModule: moduleName });
  }

  navigate(moduleName) {
    window.location.hash = `#/${moduleName}`;
  }
}

export const router = new WorkspaceRouter();
