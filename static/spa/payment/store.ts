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

export const store = new MelodiStore({
  state: {
    activeTab: 'all', // all | pending | completed | providers
    stats: { total: 0, completed: 0, pending: 0, total_inbound: 0, total_outbound: 0 },
    items: [] as any[],
    providers: [] as any[],
    search: '',
    sourceModuleFilter: '',
    loading: false,
    saving: false,
    seeding: false,
    error: null as string | null,
  },

  mutations: {
    SET_TAB(state, tab: string) {
      state.activeTab = ['all', 'pending', 'completed', 'providers'].includes(tab) ? tab : 'all';
    },
    SET_STATS(state, stats: any) {
      state.stats = {
        total: Number(stats?.total || 0),
        completed: Number(stats?.completed || 0),
        pending: Number(stats?.pending || 0),
        total_inbound: Number(stats?.total_inbound || 0),
        total_outbound: Number(stats?.total_outbound || 0),
      };
    },
    SET_ITEMS(state, items: any[]) {
      state.items = Array.isArray(items) ? items : [];
    },
    SET_PROVIDERS(state, items: any[]) {
      state.providers = Array.isArray(items) ? items : [];
    },
    SET_SEARCH(state, val: string) {
      state.search = val || '';
    },
    SET_SOURCE_FILTER(state, val: string) {
      state.sourceModuleFilter = val || '';
    },
    SET_LOADING(state, flag: boolean) {
      state.loading = Boolean(flag);
    },
    SET_SAVING(state, flag: boolean) {
      state.saving = Boolean(flag);
    },
    SET_SEEDING(state, flag: boolean) {
      state.seeding = Boolean(flag);
    },
    SET_ERROR(state, err: string | null) {
      state.error = err;
    },
  },

  actions: {
    async fetchAll({ state, commit }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return;
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const params = new URLSearchParams({ limit: '200' });
        if (state.activeTab === 'pending' || state.activeTab === 'completed') {
          params.set('status', state.activeTab);
        }
        if (state.search.trim()) params.set('search', state.search.trim());
        if (state.sourceModuleFilter.trim()) params.set('source_module', state.sourceModuleFilter.trim());

        const statsQs = state.sourceModuleFilter.trim()
          ? `?source_module=${encodeURIComponent(state.sourceModuleFilter.trim())}`
          : '';

        const [statsRes, listRes, provRes] = await Promise.all([
          api.get(`${API_BASE}/stats${statsQs}`, { notifyOnError: false }),
          api.get(`${API_BASE}/payments?${params.toString()}`, { notifyOnError: false }),
          api.get(`${API_BASE}/providers`, { notifyOnError: false }),
        ]);
        commit('SET_STATS', unwrapData(statsRes, {}));
        commit('SET_ITEMS', unwrapData(listRes, []));
        commit('SET_PROVIDERS', unwrapData(provRes, []));
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Erreur lors du chargement des paiements.'));
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async createPayment({ commit, dispatch }: any, { payload, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      commit('SET_SAVING', true);
      commit('SET_ERROR', null);
      try {
        await api.post(`${API_BASE}/payments`, payload, { notifyOnSuccess: successMessage });
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Enregistrement impossible.'));
        return false;
      } finally {
        commit('SET_SAVING', false);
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

    async seedDefaults({ commit, dispatch }: any, successMessage: string) {
      const api = (window as any).melodi?.api;
      if (!api) return;
      commit('SET_SEEDING', true);
      commit('SET_ERROR', null);
      try {
        await api.post(`${API_BASE}/seed`, {}, { notifyOnSuccess: successMessage });
        await dispatch('fetchAll');
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Initialisation impossible.'));
      } finally {
        commit('SET_SEEDING', false);
      }
    },
  },
});
