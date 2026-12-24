// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';

const API_BASE = '/api/melodi_payment';

function unwrapData(res: any, fallback: any = []): any {
  if (!res) return fallback;
  if (typeof res === 'object' && 'data' in res && res.data !== undefined) return res.data;
  return res;
}

function extractError(err: any, fallback: string): string {
  return err?.data?.error?.message || err?.response?.error?.message || err?.message || fallback;
}

function buildFilterParams(state: any): URLSearchParams {
  const params = new URLSearchParams({ limit: '200' });
  if (state.activeTab === 'pending' || state.activeTab === 'completed' || state.activeTab === 'incidents') {
    params.set('status', state.activeTab);
  }
  if (state.search.trim()) params.set('search', state.search.trim());
  if (state.directionFilter) params.set('direction', state.directionFilter);
  if (state.providerFilter) params.set('provider_code', state.providerFilter);
  if (state.sourceModuleFilter.trim()) params.set('source_module', state.sourceModuleFilter.trim());
  if (state.currencyFilter) params.set('currency_code', state.currencyFilter);
  if (state.dateFrom) params.set('date_from', state.dateFrom);
  if (state.dateTo) params.set('date_to', state.dateTo);
  if (state.amountMin !== '' && state.amountMin !== null) params.set('amount_min', String(state.amountMin));
  if (state.amountMax !== '' && state.amountMax !== null) params.set('amount_max', String(state.amountMax));
  return params;
}

export const store = new MelodiStore({
  state: {
    activeTab: 'all', // all | pending | completed | incidents | providers
    stats: {
      total: 0,
      completed: 0,
      pending: 0,
      failed: 0,
      total_inbound: 0,
      total_outbound: 0,
      total_fees: 0,
      total_refunded: 0,
    },
    items: [] as any[],
    providers: [] as any[],
    filterOptions: { source_modules: [] as string[], currencies: [] as string[] },
    search: '',
    directionFilter: '',
    providerFilter: '',
    sourceModuleFilter: '',
    currencyFilter: '',
    dateFrom: '',
    dateTo: '',
    amountMin: '',
    amountMax: '',
    loading: false,
    error: null as string | null,
  },

  mutations: {
    SET_TAB(state, tab: string) {
      state.activeTab = ['all', 'pending', 'completed', 'incidents', 'providers'].includes(tab) ? tab : 'all';
    },
    SET_STATS(state, stats: any) {
      state.stats = {
        total: Number(stats?.total || 0),
        completed: Number(stats?.completed || 0),
        pending: Number(stats?.pending || 0),
        failed: Number(stats?.failed || 0),
        total_inbound: Number(stats?.total_inbound || 0),
        total_outbound: Number(stats?.total_outbound || 0),
        total_fees: Number(stats?.total_fees || 0),
        total_refunded: Number(stats?.total_refunded || 0),
      };
    },
    SET_ITEMS(state, items: any[]) {
      state.items = Array.isArray(items) ? items : [];
    },
    SET_PROVIDERS(state, items: any[]) {
      state.providers = Array.isArray(items) ? items : [];
    },
    SET_FILTER_OPTIONS(state, opts: any) {
      state.filterOptions = {
        source_modules: Array.isArray(opts?.source_modules) ? opts.source_modules : [],
        currencies: Array.isArray(opts?.currencies) ? opts.currencies : [],
      };
    },
    SET_FILTER(state, { key, value }: { key: string; value: any }) {
      if (key in state) {
        (state as any)[key] = value ?? '';
      }
    },
    RESET_FILTERS(state) {
      state.search = '';
      state.directionFilter = '';
      state.providerFilter = '';
      state.sourceModuleFilter = '';
      state.currencyFilter = '';
      state.dateFrom = '';
      state.dateTo = '';
      state.amountMin = '';
      state.amountMax = '';
    },
    SET_LOADING(state, flag: boolean) {
      state.loading = Boolean(flag);
    },
    SET_ERROR(state, err: string | null) {
      state.error = err;
    },
  },

  actions: {
    getExportUrl({ state }: any): string {
      const params = buildFilterParams(state);
      return `${API_BASE}/payments/export?${params.toString()}`;
    },

    async fetchAll({ state, commit }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return;
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const params = buildFilterParams(state);
        const qs = params.toString();

        const [statsRes, listRes, provRes, optsRes] = await Promise.all([
          api.get(`${API_BASE}/stats?${qs}`, { notifyOnError: false }),
          api.get(`${API_BASE}/payments?${qs}`, { notifyOnError: false }),
          api.get(`${API_BASE}/providers`, { notifyOnError: false }),
          api.get(`${API_BASE}/filters`, { notifyOnError: false }),
        ]);
        commit('SET_STATS', unwrapData(statsRes, {}));
        commit('SET_ITEMS', unwrapData(listRes, []));
        commit('SET_PROVIDERS', unwrapData(provRes, []));
        commit('SET_FILTER_OPTIONS', unwrapData(optsRes, {}));
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Erreur lors du chargement des paiements.'));
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async runAction({ commit, dispatch }: any, { action, payload, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      commit('SET_ERROR', null);
      try {
        await api.post(`${API_BASE}/payments/${action}`, payload, { notifyOnSuccess: successMessage });
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Action impossible.'));
        return false;
      }
    },

    async deletePayment({ commit, dispatch }: any, { id, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      commit('SET_ERROR', null);
      try {
        await api.delete(`${API_BASE}/payments/${encodeURIComponent(id)}`, { notifyOnSuccess: successMessage });
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Suppression impossible.'));
        return false;
      }
    },
  },
});
