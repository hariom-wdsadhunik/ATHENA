/**
 * Hash-based URL Router with Query Parameter Sync (ENG-16)
 */
class AthenaRouter {
    constructor(routes = {}) {
        this.routes = routes;
        window.addEventListener('hashchange', () => this.handleRoute());
    }

    init() {
        this.handleRoute();
    }

    navigate(view, params = {}) {
        const query = new URLSearchParams(params).toString();
        window.location.hash = query ? `#${view}?${query}` : `#${view}`;
    }

    handleRoute() {
        const hash = window.location.hash.substring(1) || 'explorer';
        const [view, queryString] = hash.split('?');
        const params = Object.fromEntries(new URLSearchParams(queryString || ''));

        window.store.setState({ currentView: view });

        if (this.routes[view]) {
            this.routes[view](params);
        } else if (this.routes['explorer']) {
            this.routes['explorer'](params);
        }
    }
}

window.router = new AthenaRouter();
