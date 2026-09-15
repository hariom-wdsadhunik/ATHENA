/**
 * WebSocket Client Manager (ENG-21).
 * Subscribes to ws://localhost:8000/ws/events for real-time updates.
 */

import { store } from './store.js';

export class WorkspaceWSClient {
  constructor() {
    this.ws = null;
    this.reconnectTimer = null;
    this.listeners = [];
  }

  subscribe(fn) {
    this.listeners.push(fn);
    return () => {
      this.listeners = this.listeners.filter((l) => l !== fn);
    };
  }

  isConnected() {
    return this.ws !== null && this.ws.readyState === WebSocket.OPEN;
  }

  send(data) {
    if (this.isConnected()) {
      this.ws.send(typeof data === 'string' ? data : JSON.stringify(data));
      return true;
    }
    return false;
  }

  connect() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/events`;

    try {
      this.ws = new WebSocket(wsUrl);

      this.ws.onopen = () => {
        const wsIndicator = document.getElementById('header-ws-status');
        if (wsIndicator) wsIndicator.className = 'w-2.5 h-2.5 rounded-full bg-green-500';
        this.notifyListeners({ event_type: 'WS_CONNECTED', payload: { url: wsUrl } });
      };

      this.ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data);
          this.handleEvent(data);
        } catch (e) {
          // Handle text messages like pong
          this.notifyListeners({ event_type: 'WS_RAW_MESSAGE', payload: { message: evt.data } });
        }
      };

      this.ws.onclose = () => {
        const wsIndicator = document.getElementById('header-ws-status');
        if (wsIndicator) wsIndicator.className = 'w-2.5 h-2.5 rounded-full bg-red-500';
        this.notifyListeners({ event_type: 'WS_DISCONNECTED', payload: {} });
        this.scheduleReconnect();
      };

      this.ws.onerror = () => {
        if (this.ws) this.ws.close();
      };
    } catch (e) {
      this.scheduleReconnect();
    }
  }

  scheduleReconnect() {
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    this.reconnectTimer = setTimeout(() => this.connect(), 3000);
  }

  notifyListeners(event) {
    for (const listener of this.listeners) {
      try {
        listener(event);
      } catch (err) {
        console.error('WebSocket listener error:', err);
      }
    }
  }

  handleEvent(event) {
    if (event.event_type === 'FSM_TRANSITION') {
      store.setState({
        directorStatus: {
          ...store.directorStatus,
          state: event.payload?.state || store.directorStatus.state,
        }
      });
      const fsmElem = document.getElementById('header-fsm-state');
      if (fsmElem) fsmElem.textContent = event.payload?.state || 'IDLE';
    }

    this.notifyListeners(event);
  }
}

export const wsClient = new WorkspaceWSClient();
