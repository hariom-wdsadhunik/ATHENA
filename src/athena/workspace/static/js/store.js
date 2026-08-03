/**
 * Reactive State Store for ATHENA Workspace UI (ENG-16)
 */
class AthenaStore {
    constructor() {
        this.state = {
            currentView: 'explorer',
            selectedExperimentIds: [],
            records: [],
            leaderboard: [],
            timeline: [],
            pareto: null,
            activeRecord: null,
        };
        this.listeners = [];
    }

    getState() {
        return this.state;
    }

    setState(newState) {
        this.state = { ...this.state, ...newState };
        this.notify();
    }

    subscribe(listener) {
        this.listeners.push(listener);
        return () => {
            this.listeners = this.listeners.filter(l => l !== listener);
        };
    }

    notify() {
        this.listeners.forEach(l => l(this.state));
    }
}

window.store = new AthenaStore();
