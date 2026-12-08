// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { store } from './store.js';
import { router } from './router.js';

function loadLabels(): Record<string, string> {
  const el = document.getElementById('melodi-payment-i18n');
  if (!el) return {};
  try {
    return JSON.parse(el.textContent || '{}');
  } catch (_err) {
    return {};
  }
}

function iconUrl(name: string, fill?: string): string {
  const fn = (window as any)._url;
  if (typeof fn === 'function') return fn('icons', fill ? { name, fill } : { name });
  const q = new URLSearchParams({ name });
  if (fill) q.set('fill', fill);
  return `/static_base_icons?${q.toString()}`;
}

function mountPaymentSpa() {
  const host = document.getElementById('melodi-payment-app');
  if (!host) return;

  const labels = loadLabels();
  let searchTimer: any = null;

  const app = createApp({
    store,
    router,
    data() {
      return {
        labels,
        modalOpen: false,
        form: {
          direction: 'inbound',
          provider_code: 'CASH',
          payer_name: '',
          amount: '',
          currency_code: 'XAF',
          external_reference: '',
          auto_complete: true,
        },
      };
    },
    template: `
      <div>
        <div class="d-flex flex-column flex-md-row justify-content-between align-items-stretch align-items-md-center gap-3 mb-3">
          <div>
            <h1 class="h4 fw-bold mb-1">[[ labels.title ]]</h1>
            <p class="text-muted small mb-0">[[ labels.subtitle ]]</p>
          </div>
          <div class="d-flex flex-column flex-sm-row gap-2">
            <button type="button" class="ds-btn ds-btn-outline ds-btn-sm" :disabled="$store.state.seeding" @click="onSeed">
              <img :src="icon('auto_fix_high')" alt="" width="16" height="16">
              <span>[[ labels.seedDefaults ]]</span>
            </button>
            <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="$store.state.loading" @click="$store.dispatch('fetchAll')">
              <img :src="icon('refresh')" alt="" width="16" height="16">
              <span>[[ labels.refresh ]]</span>
            </button>
            <button type="button" class="ds-btn ds-btn-primary ds-btn-sm" @click="openCreate">
              <img :src="icon('add', 'white')" alt="" width="16" height="16">
              <span>[[ labels.newPayment ]]</span>
            </button>
          </div>
        </div>

        <div v-if="$store.state.error" class="ds-alert ds-alert-danger mb-3 d-flex justify-content-between align-items-center">
          <span>[[ $store.state.error ]]</span>
          <button type="button" class="ds-close-btn" @click="$store.commit('SET_ERROR', null)">✕</button>
        </div>

        <!-- KPIs -->
        <div class="row g-2 g-md-3 mb-3">
          <div class="col-6 col-md-3">
            <div class="pay-kpi-card">
              <div class="pay-kpi-icon"><img :src="icon('payments', '#4f46e5')" alt="" width="20" height="20"></div>
              <div>
                <div class="pay-kpi-value">[[ $store.state.stats.total ]]</div>
                <div class="pay-kpi-label">[[ labels.kpiTotal ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="pay-kpi-card">
              <div class="pay-kpi-icon"><img :src="icon('south_west', '#10b981')" alt="" width="20" height="20"></div>
              <div>
                <div class="pay-kpi-value">[[ $store.state.stats.total_inbound ]]</div>
                <div class="pay-kpi-label">[[ labels.kpiInbound ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="pay-kpi-card">
              <div class="pay-kpi-icon"><img :src="icon('north_east', '#ef4444')" alt="" width="20" height="20"></div>
              <div>
                <div class="pay-kpi-value">[[ $store.state.stats.total_outbound ]]</div>
                <div class="pay-kpi-label">[[ labels.kpiOutbound ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="pay-kpi-card">
              <div class="pay-kpi-icon"><img :src="icon('schedule', '#f59e0b')" alt="" width="20" height="20"></div>
              <div>
                <div class="pay-kpi-value">[[ $store.state.stats.pending ]]</div>
                <div class="pay-kpi-label">[[ labels.kpiPending ]]</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Filtres -->
        <div class="ds-card p-3 mb-3">
          <div class="pay-tabs-scroll mb-3">
            <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'all' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('all')">[[ labels.tabAll ]]</button>
            <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'pending' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('pending')">[[ labels.tabPending ]]</button>
            <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'completed' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('completed')">[[ labels.tabCompleted ]]</button>
            <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'providers' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('providers')">[[ labels.tabProviders ]]</button>
          </div>
          <div v-if="$store.state.activeTab !== 'providers'" class="row g-2">
            <div class="col-12 col-md-7">
              <input type="search" class="ds-input w-100" :value="$store.state.search" :placeholder="labels.searchPlaceholder" @input="onSearch($event.target.value)" />
            </div>
            <div class="col-12 col-md-5">
              <input type="text" class="ds-input w-100" :value="$store.state.sourceModuleFilter" :placeholder="labels.filterSourcePlaceholder" @input="onSourceFilter($event.target.value)" />
            </div>
          </div>
        </div>

        <div v-if="$store.state.loading" class="ds-card p-3">
          <div class="ds-skeleton-line mb-2" style="height: 44px;"></div>
          <div class="ds-skeleton-line" style="height: 44px;"></div>
        </div>

        <!-- PROVIDERS -->
        <div v-else-if="$store.state.activeTab === 'providers'" class="ds-card p-0 overflow-hidden">
          <div class="table-responsive">
            <table class="ds-table w-100 mb-0">
              <thead>
                <tr>
                  <th>Code</th>
                  <th>[[ labels.colProvider ]]</th>
                  <th>Type</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in $store.state.providers" :key="p.id">
                  <td><span class="ds-badge ds-badge-neutral pay-code-chip">[[ p.code ]]</span></td>
                  <td class="fw-semibold">[[ p.name ]]</td>
                  <td><span class="ds-badge ds-badge-info">[[ p.provider_type ]]</span></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- PAIEMENTS -->
        <div v-else-if="$store.state.items.length === 0" class="ds-card p-4 text-center">
          <h2 class="h6 fw-bold mb-1">[[ labels.emptyTitle ]]</h2>
          <p class="text-muted small mb-0">[[ labels.emptyDesc ]]</p>
        </div>

        <div v-else class="ds-card p-0 overflow-hidden">
          <div class="table-responsive">
            <table class="ds-table w-100 mb-0">
              <thead>
                <tr>
                  <th>[[ labels.colNumber ]]</th>
                  <th>[[ labels.colPayer ]]</th>
                  <th class="d-none d-sm-table-cell">[[ labels.colProvider ]]</th>
                  <th>[[ labels.colAmount ]]</th>
                  <th class="d-none d-md-table-cell">[[ labels.colSource ]]</th>
                  <th>[[ labels.colStatus ]]</th>
                  <th class="text-end">[[ labels.colActions ]]</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="pay in $store.state.items" :key="pay.id">
                  <td>
                    <span class="ds-badge ds-badge-neutral pay-code-chip">[[ pay.payment_number ]]</span>
                    <div v-if="pay.source_reference" class="small text-muted">[[ pay.source_reference ]]</div>
                  </td>
                  <td class="fw-semibold">[[ pay.payer_name ]]</td>
                  <td class="d-none d-sm-table-cell"><span class="ds-badge ds-badge-neutral">[[ pay.provider_code ]]</span></td>
                  <td class="fw-semibold">[[ pay.direction === 'outbound' ? '-' : '+' ]][[ pay.amount ]] [[ pay.currency_code ]]</td>
                  <td class="d-none d-md-table-cell">
                    <a v-if="pay.source_url" :href="pay.source_url" class="ds-badge ds-badge-info ds-badge-pill text-decoration-none">[[ pay.source_module ]]</a>
                    <span v-else class="ds-badge ds-badge-info ds-badge-pill">[[ pay.source_module ]]</span>
                  </td>
                  <td><span class="ds-badge ds-badge-pill" :class="statusBadge(pay.status)">[[ pay.status ]]</span></td>
                  <td class="text-end text-nowrap">
                    <button v-if="pay.status === 'pending'" type="button" class="ds-btn ds-btn-primary ds-btn-sm" @click="onComplete(pay.id)">[[ labels.actionComplete ]]</button>
                    <button v-if="pay.status === 'completed' || pay.status === 'partially_refunded'" type="button" class="ds-btn ds-btn-outline ds-btn-sm" @click="onRefund(pay)">[[ labels.actionRefund ]]</button>
                    <button v-if="pay.status === 'pending' || pay.status === 'cancelled'" type="button" class="ds-btn ds-btn-ghost ds-btn-sm" @click="onDelete(pay.id)">
                      <img :src="icon('delete', '#dc2626')" alt="" width="16" height="16">
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- MODALE -->
        <div v-if="modalOpen" class="pay-modal-backdrop" @click.self="modalOpen = false">
          <div class="pay-modal-dialog">
            <div class="d-flex justify-content-between align-items-center mb-3">
              <h2 class="h5 fw-bold mb-0">[[ labels.newPayment ]]</h2>
              <button type="button" class="ds-close-btn" @click="modalOpen = false">✕</button>
            </div>
            <form @submit.prevent="submitCreate" class="row g-3">
              <div class="col-12 col-sm-6">
                <label class="ds-label mb-1">[[ labels.fieldDirection ]]</label>
                <select class="ds-input w-100" v-model="form.direction">
                  <option value="inbound">[[ labels.dirInbound ]]</option>
                  <option value="outbound">[[ labels.dirOutbound ]]</option>
                </select>
              </div>
              <div class="col-12 col-sm-6">
                <label class="ds-label mb-1">[[ labels.fieldProvider ]]</label>
                <input type="text" class="ds-input w-100" v-model="form.provider_code" placeholder="CASH / MOBILE_MONEY" required />
              </div>
              <div class="col-12">
                <label class="ds-label mb-1">[[ labels.fieldPayer ]] *</label>
                <input type="text" class="ds-input w-100" v-model="form.payer_name" required />
              </div>
              <div class="col-8">
                <label class="ds-label mb-1">[[ labels.fieldAmount ]] *</label>
                <input type="number" step="any" min="0.01" class="ds-input w-100" v-model="form.amount" required />
              </div>
              <div class="col-4">
                <label class="ds-label mb-1">[[ labels.fieldCurrency ]]</label>
                <input type="text" maxlength="3" class="ds-input w-100" v-model="form.currency_code" />
              </div>
              <div class="col-12">
                <label class="ds-label mb-1">[[ labels.fieldReference ]]</label>
                <input type="text" class="ds-input w-100" v-model="form.external_reference" />
              </div>
              <div class="col-12">
                <label class="d-flex align-items-center gap-2 small mb-0"><input type="checkbox" v-model="form.auto_complete" /> [[ labels.autoComplete ]]</label>
              </div>
              <div class="col-12 d-flex flex-column-reverse flex-sm-row justify-content-end gap-2 mt-2">
                <button type="button" class="ds-btn ds-btn-secondary" @click="modalOpen = false">[[ labels.cancel ]]</button>
                <button type="submit" class="ds-btn ds-btn-primary" :disabled="$store.state.saving">[[ labels.save ]]</button>
              </div>
            </form>
          </div>
        </div>
      </div>
    `,
    methods: {
      icon(name: string, fill?: string) {
        return iconUrl(name, fill);
      },
      statusBadge(st: string) {
        if (st === 'completed') return 'ds-badge-success';
        if (st === 'pending' || st === 'partially_refunded') return 'ds-badge-warning';
        if (st === 'failed' || st === 'cancelled' || st === 'refunded') return 'ds-badge-danger';
        return 'ds-badge-neutral';
      },
      setTab(tab: string) {
        this.$store.commit('SET_TAB', tab);
        this.$router.push('/' + tab);
        this.$store.dispatch('fetchAll');
      },
      onSearch(val: string) {
        this.$store.commit('SET_SEARCH', val);
        if (searchTimer) clearTimeout(searchTimer);
        searchTimer = setTimeout(() => this.$store.dispatch('fetchAll'), 250);
      },
      onSourceFilter(val: string) {
        this.$store.commit('SET_SOURCE_FILTER', val);
        if (searchTimer) clearTimeout(searchTimer);
        searchTimer = setTimeout(() => this.$store.dispatch('fetchAll'), 250);
      },
      openCreate() {
        this.form = { direction: 'inbound', provider_code: 'CASH', payer_name: '', amount: '', currency_code: 'XAF', external_reference: '', auto_complete: true };
        this.modalOpen = true;
      },
      async submitCreate() {
        const ok = await this.$store.dispatch('createPayment', { payload: this.form, successMessage: this.labels.savedSuccess });
        if (ok) this.modalOpen = false;
      },
      async onComplete(id: string) {
        await this.$store.dispatch('runAction', { action: 'complete', payload: { payment_id: id }, successMessage: this.labels.completedSuccess });
      },
      async onRefund(pay: any) {
        const raw = window.prompt(this.labels.refundPrompt || 'Montant à rembourser :', String(pay.net_amount));
        if (!raw) return;
        await this.$store.dispatch('runAction', { action: 'refund', payload: { payment_id: pay.id, amount: raw }, successMessage: this.labels.refundedSuccess });
      },
      async onDelete(id: string) {
        if (!window.confirm(this.labels.deleteConfirm || 'Confirmer ?')) return;
        await this.$store.dispatch('deletePayment', { id, successMessage: this.labels.deletedSuccess });
      },
      async onSeed() {
        if (!window.confirm(this.labels.seedConfirm || 'Initialiser ?')) return;
        await this.$store.dispatch('seedDefaults', this.labels.seedSuccess);
      },
    },
    mounted() {
      const hash = (window.location.hash || '').replace(/^#\/?/, '').split('?')[0];
      if (['all', 'pending', 'completed', 'providers'].includes(hash)) {
        this.$store.commit('SET_TAB', hash);
      }
      this.$store.dispatch('fetchAll');
    },
  });

  app.use(store);
  app.use(router);
  app.mount('#melodi-payment-app');
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', mountPaymentSpa);
} else {
  mountPaymentSpa();
}
