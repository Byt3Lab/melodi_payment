// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { store } from './store.js';
import { router } from './router.js';

function getLabels(): Record<string, string> {
  const el = document.getElementById('melodi-payment-i18n');
  if (!el) return {};
  try {
    return JSON.parse(el.textContent || '{}');
  } catch {
    return {};
  }
}

function iconUrl(name: string, fill?: string): string {
  const u = (window as any)._url;
  if (typeof u === 'function') return u('icons', fill ? { name, fill } : { name });
  return `/static_base_icons?name=${encodeURIComponent(name)}${fill ? `&fill=${encodeURIComponent(fill)}` : ''}`;
}

function formatDate(iso?: string | null): string {
  if (!iso) return '—';
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleString('fr-FR', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

function mountPaymentSpa() {
  const host = document.getElementById('melodi-payment-app');
  if (!host) return;
  const labels = getLabels();
  let searchTimer: any = null;

  const app = createApp({
    delimiters: ['[[', ']]'],
    data() {
      return {
        labels,
        selectedPayment: null as any,
        showAdvancedFilters: false,
        provPage: 1,
        provPerPage: 20,
      };
    },
    computed: {
      paginatedProviders(): any[] {
        const list = this.$store.state.providers || [];
        const helper = (window as any).melodi?.pagination;
        if (helper && typeof helper.slice === 'function') {
          return helper.slice(list, this.provPage, this.provPerPage);
        }
        const start = (this.provPage - 1) * this.provPerPage;
        return list.slice(start, start + this.provPerPage);
      },
    },
    template: `
      <div>
        <div class="d-flex flex-column flex-md-row justify-content-between align-items-stretch align-items-md-center gap-3 mb-3">
          <div>
            <h1 class="h4 fw-bold mb-1">[[ labels.title ]]</h1>
            <p class="text-muted small mb-0">[[ labels.subtitle ]]</p>
          </div>
          <div class="d-flex flex-wrap gap-2">
            <button type="button" class="ds-btn ds-btn-outline ds-btn-sm" @click="exportCsv">
              <img :src="icon('download')" alt="" width="16" height="16">
              <span>[[ labels.exportCsv || 'Exporter CSV' ]]</span>
            </button>
            <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="$store.state.loading" @click="$store.dispatch('fetchAll')">
              <img :src="icon('refresh')" alt="" width="16" height="16">
              <span>[[ labels.refresh ]]</span>
            </button>
          </div>
        </div>

        <div v-if="$store.state.error" class="ds-alert ds-alert-danger mb-3 d-flex justify-content-between align-items-center">
          <span>[[ $store.state.error ]]</span>
          <button type="button" class="ds-close-btn" @click="$store.commit('SET_ERROR', null)">✕</button>
        </div>

        <!-- KPIs -->
        <div class="row g-2 g-md-3 mb-3">
          <div class="col-6 col-lg-3">
            <div class="pay-kpi-card">
              <div class="pay-kpi-icon"><img :src="icon('payments', '#4f46e5')" alt="" width="20" height="20"></div>
              <div>
                <div class="pay-kpi-value">[[ $store.state.stats.total ]]</div>
                <div class="pay-kpi-label">[[ labels.kpiTotal ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-lg-3">
            <div class="pay-kpi-card">
              <div class="pay-kpi-icon"><img :src="icon('south_west', '#10b981')" alt="" width="20" height="20"></div>
              <div>
                <div class="pay-kpi-value">[[ $store.state.stats.total_inbound ]]</div>
                <div class="pay-kpi-label">[[ labels.kpiInbound ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-lg-3">
            <div class="pay-kpi-card">
              <div class="pay-kpi-icon"><img :src="icon('north_east', '#ef4444')" alt="" width="20" height="20"></div>
              <div>
                <div class="pay-kpi-value">[[ $store.state.stats.total_outbound ]]</div>
                <div class="pay-kpi-label">[[ labels.kpiOutbound ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-lg-3">
            <div class="pay-kpi-card">
              <div class="pay-kpi-icon"><img :src="icon('schedule', '#f59e0b')" alt="" width="20" height="20"></div>
              <div>
                <div class="pay-kpi-value">[[ $store.state.stats.pending ]] <span v-if="$store.state.stats.total_fees > 0" class="small text-muted fw-normal">(Frais: [[ $store.state.stats.total_fees ]])</span></div>
                <div class="pay-kpi-label">[[ labels.kpiPending ]]</div>
              </div>
            </div>
          </div>
        </div>

        <!-- ONGLETS + BARRE DE FILTRES AVANCÉS -->
        <div class="ds-card p-3 mb-3">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
            <div class="d-flex flex-wrap gap-2">
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'all' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('all')">[[ labels.tabAll ]]</button>
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'pending' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('pending')">[[ labels.tabPending ]]</button>
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'completed' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('completed')">[[ labels.tabCompleted ]]</button>
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'incidents' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('incidents')">[[ labels.tabIncidents || 'Échoués / Remboursés' ]]</button>
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'providers' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('providers')">[[ labels.tabProviders ]]</button>
            </div>
            <div v-if="$store.state.activeTab !== 'providers'" class="d-flex gap-2">
              <button type="button" class="ds-btn ds-btn-outline ds-btn-sm" @click="showAdvancedFilters = !showAdvancedFilters">
                [[ showAdvancedFilters ? 'Masquer filtres' : 'Filtres avancés' ]]
              </button>
              <button type="button" class="ds-btn ds-btn-ghost ds-btn-sm" @click="resetFilters">Réinitialiser</button>
            </div>
          </div>

          <div v-if="$store.state.activeTab !== 'providers'" class="row g-2">
            <div class="col-12 col-md-4">
              <input type="search" class="ds-input w-100" :placeholder="labels.searchPlaceholder" :value="$store.state.search" @input="onFilterDebounced('search', $event.target.value)" />
            </div>
            <div class="col-6 col-md-2">
              <select class="ds-input w-100" :value="$store.state.directionFilter" @change="onFilterImmediate('directionFilter', $event.target.value)">
                <option value="">Sens : Tous</option>
                <option value="inbound">↓ Encaissement</option>
                <option value="outbound">↑ Décaissement</option>
              </select>
            </div>
            <div class="col-6 col-md-3">
              <select class="ds-input w-100" :value="$store.state.providerFilter" @change="onFilterImmediate('providerFilter', $event.target.value)">
                <option value="">Moyen : Tous</option>
                <option v-for="p in $store.state.providers" :key="p.code" :value="p.code">[[ p.code ]] — [[ p.name ]]</option>
              </select>
            </div>
            <div class="col-12 col-md-3">
              <select class="ds-input w-100" :value="$store.state.sourceModuleFilter" @change="onFilterImmediate('sourceModuleFilter', $event.target.value)">
                <option value="">Module initiateur : Tous</option>
                <option v-for="m in $store.state.filterOptions.source_modules" :key="m" :value="m">[[ m ]]</option>
              </select>
            </div>
          </div>

          <!-- Ligne de filtres avancés (Date, Devise, Montant min/max) -->
          <div v-if="$store.state.activeTab !== 'providers' && showAdvancedFilters" class="row g-2 mt-2 pt-2 border-top">
            <div class="col-6 col-md-2">
              <label class="small text-muted d-block mb-1">Devise</label>
              <select class="ds-input w-100" :value="$store.state.currencyFilter" @change="onFilterImmediate('currencyFilter', $event.target.value)">
                <option value="">Toutes</option>
                <option v-for="c in $store.state.filterOptions.currencies" :key="c" :value="c">[[ c ]]</option>
              </select>
            </div>
            <div class="col-6 col-md-2">
              <label class="small text-muted d-block mb-1">Date début</label>
              <input type="date" class="ds-input w-100" :value="$store.state.dateFrom" @change="onFilterImmediate('dateFrom', $event.target.value)" />
            </div>
            <div class="col-6 col-md-2">
              <label class="small text-muted d-block mb-1">Date fin</label>
              <input type="date" class="ds-input w-100" :value="$store.state.dateTo" @change="onFilterImmediate('dateTo', $event.target.value)" />
            </div>
            <div class="col-6 col-md-3">
              <label class="small text-muted d-block mb-1">Montant min</label>
              <input type="number" step="any" min="0" class="ds-input w-100" placeholder="0" :value="$store.state.amountMin" @input="onFilterDebounced('amountMin', $event.target.value)" />
            </div>
            <div class="col-6 col-md-3">
              <label class="small text-muted d-block mb-1">Montant max</label>
              <input type="number" step="any" min="0" class="ds-input w-100" placeholder="∞" :value="$store.state.amountMax" @input="onFilterDebounced('amountMax', $event.target.value)" />
            </div>
          </div>
        </div>

        <div v-if="$store.state.loading" class="ds-card p-3">
          <div class="ds-skeleton-line mb-2" style="height: 44px;"></div>
          <div class="ds-skeleton-line" style="height: 44px;"></div>
        </div>

        <!-- PROVIDERS -->
        <div v-else-if="$store.state.activeTab === 'providers'" class="ds-card p-0 overflow-hidden">
          <div v-if="$store.state.providers.length === 0" class="p-4 text-center">
            <h2 class="h6 fw-bold mb-1">Aucun moyen de paiement enregistré</h2>
            <p class="text-muted small mb-0">
              <code>melodi_payment</code> est un hub neutre. Activez un module fournisseur (ex. <code>melodi_treasury</code>, <code>melodi_wallet</code>, <code>melodi_payment_sandbox</code>, <code>melodi_hub</code>) pour enregistrer des moyens de paiement.
            </p>
          </div>
          <div v-else class="table-responsive">
            <table class="ds-table w-100 mb-0">
              <thead>
                <tr>
                  <th>Code</th>
                  <th>[[ labels.colProvider ]]</th>
                  <th>Type</th>
                  <th>[[ labels.colProviderModule || 'Module source' ]]</th>
                  <th>[[ labels.colGatewayStatus || 'Passerelle' ]]</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in paginatedProviders" :key="p.id">
                  <td><span class="ds-badge ds-badge-neutral pay-code-chip">[[ p.code ]]</span></td>
                  <td class="fw-semibold">[[ p.name ]]</td>
                  <td><span class="ds-badge ds-badge-info">[[ p.provider_type ]]</span></td>
                  <td>
                    <span class="ds-badge ds-badge-neutral font-monospace">[[ p.source_module || 'melodi_payment' ]]</span>
                  </td>
                  <td>
                    <span v-if="p.has_gateway_adapter" class="ds-badge ds-badge-success">[[ labels.gatewayConnected || 'Connectée' ]]</span>
                    <span v-else class="ds-badge ds-badge-secondary">[[ labels.gatewayManual || 'Manuelle' ]]</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="$store.state.providers.length > 0" class="px-3 pb-2">
            <ds-pagination
              :page="provPage"
              :per-page="provPerPage"
              :total="$store.state.providers.length"
              @page-change="onProvidersPageChange"
              @per-page-change="onProvidersPerPageChange"
            ></ds-pagination>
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
                  <th>[[ labels.colNumber ]] / Date</th>
                  <th>Sens</th>
                  <th>Expéditeur → Destinataire</th>
                  <th>[[ labels.colProvider ]]</th>
                  <th>Module initiateur</th>
                  <th>[[ labels.colAmount ]] TTC</th>
                  <th>[[ labels.colStatus ]]</th>
                  <th class="text-end">[[ labels.colActions ]]</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="pay in $store.state.items" :key="pay.id">
                  <td>
                    <button type="button" class="btn btn-link p-0 text-decoration-none fw-bold font-monospace small" @click="openDetail(pay)">
                      [[ pay.payment_number ]]
                    </button>
                    <div class="small text-muted">[[ formatDate(pay.created_at) ]]</div>
                    <div v-if="pay.external_reference || pay.source_reference" class="small text-muted font-monospace">
                      Réf: [[ pay.external_reference || pay.source_reference ]]
                    </div>
                  </td>
                  <td>
                    <span v-if="pay.direction === 'inbound'" class="ds-badge ds-badge-success">↓ Encaissement</span>
                    <span v-else class="ds-badge ds-badge-danger">↑ Décaissement</span>
                  </td>
                  <td>
                    <div class="fw-semibold small">[[ pay.sender_name || pay.payer_name ]]</div>
                    <div class="small text-muted">→ [[ pay.recipient_name || 'Organisation' ]]</div>
                    <div v-if="pay.items && pay.items.length" class="small text-primary">
                      [[ pay.items.length ]] article(s) TTC
                    </div>
                  </td>
                  <td>
                    <span class="ds-badge ds-badge-neutral font-monospace">[[ pay.provider_code ]]</span>
                  </td>
                  <td>
                    <a v-if="pay.source_url" :href="pay.source_url" class="ds-badge ds-badge-info ds-badge-pill text-decoration-none font-monospace">[[ pay.source_module ]]</a>
                    <span v-else class="ds-badge ds-badge-info ds-badge-pill font-monospace">[[ pay.source_module ]]</span>
                    <div v-if="pay.source_entity_type" class="small text-muted">[[ pay.source_entity_type ]]</div>
                  </td>
                  <td class="text-nowrap">
                    <div class="fw-bold">[[ pay.direction === 'outbound' ? '-' : '+' ]][[ pay.amount ]] [[ pay.currency_code ]]</div>
                    <div v-if="pay.fee_amount > 0" class="small text-muted">Frais: [[ pay.fee_amount ]] [[ pay.currency_code ]]</div>
                    <div v-if="pay.refunded_amount > 0" class="small text-danger">Remb.: [[ pay.refunded_amount ]] [[ pay.currency_code ]]</div>
                  </td>
                  <td><span class="ds-badge ds-badge-pill" :class="statusBadge(pay.status)">[[ pay.status ]]</span></td>
                  <td class="text-end text-nowrap">
                    <div class="d-inline-flex gap-1 align-items-center">
                      <button type="button" class="ds-btn ds-btn-outline ds-btn-sm" @click="openDetail(pay)">Détail</button>
                      <a v-if="pay.status === 'pending' && pay.checkout_url" :href="pay.checkout_url" target="_blank" class="ds-btn ds-btn-secondary ds-btn-sm text-decoration-none">Checkout</a>
                      <button v-if="pay.status === 'pending'" type="button" class="ds-btn ds-btn-primary ds-btn-sm" @click="onComplete(pay.id)">[[ labels.actionComplete ]]</button>
                      <button v-if="pay.status === 'pending'" type="button" class="ds-btn ds-btn-danger ds-btn-sm" @click="onFail(pay.id)">Échec</button>
                      <button v-if="pay.status === 'completed' || pay.status === 'partially_refunded'" type="button" class="ds-btn ds-btn-outline ds-btn-sm" @click="onRefund(pay)">[[ labels.actionRefund ]]</button>
                      <button v-if="pay.status === 'pending' || pay.status === 'cancelled' || pay.status === 'failed'" type="button" class="ds-btn ds-btn-ghost ds-btn-sm" @click="onDelete(pay.id)">
                        <img :src="icon('delete', '#dc2626')" alt="" width="16" height="16">
                      </button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="px-3 pb-2">
            <ds-pagination
              :page="$store.state.page"
              :per-page="$store.state.perPage"
              :total="$store.state.total"
              @page-change="onPaymentsPageChange"
              @per-page-change="onPaymentsPerPageChange"
            ></ds-pagination>
          </div>
        </div>

        <!-- MODALE DÉTAIL DE TRANSACTION (Articles TTC, Expéditeur/Destinataire, Reçu) -->
        <div v-if="selectedPayment" class="pay-modal-backdrop" @click.self="selectedPayment = null">
          <div class="pay-modal-dialog" style="max-width: 720px; width: 95%;">
            <div class="d-flex justify-content-between align-items-start gap-2 mb-3 pb-2 border-bottom">
              <div>
                <div class="d-flex align-items-center flex-wrap gap-2 mb-1">
                  <h2 class="h5 fw-bold mb-0 font-monospace">[[ selectedPayment.payment_number ]]</h2>
                  <span v-if="selectedPayment.direction === 'inbound'" class="ds-badge ds-badge-success">↓ Encaissement</span>
                  <span v-else class="ds-badge ds-badge-danger">↑ Décaissement</span>
                  <span class="ds-badge ds-badge-pill" :class="statusBadge(selectedPayment.status)">[[ selectedPayment.status ]]</span>
                </div>
                <div class="small text-muted">Créé le [[ formatDate(selectedPayment.created_at) ]] • Moyen : <strong>[[ selectedPayment.provider_code ]]</strong></div>
              </div>
              <button type="button" class="ds-close-btn" @click="selectedPayment = null">✕</button>
            </div>

            <!-- Expéditeur & Destinataire -->
            <div class="row g-2 mb-3">
              <div class="col-12 col-md-6">
                <div class="p-3 rounded border bg-light h-100">
                  <div class="small text-muted text-uppercase fw-bold mb-1">Expéditeur</div>
                  <div class="fw-bold">[[ selectedPayment.sender_name || selectedPayment.payer_name ]]</div>
                  <div v-if="selectedPayment.sender_email" class="small text-muted">[[ selectedPayment.sender_email ]]</div>
                </div>
              </div>
              <div class="col-12 col-md-6">
                <div class="p-3 rounded border bg-light h-100">
                  <div class="small text-muted text-uppercase fw-bold mb-1">Destinataire</div>
                  <div class="fw-bold">[[ selectedPayment.recipient_name || 'Organisation' ]]</div>
                  <div v-if="selectedPayment.recipient_email" class="small text-muted">[[ selectedPayment.recipient_email ]]</div>
                </div>
              </div>
            </div>

            <!-- Origine & Traçabilité -->
            <div class="p-3 rounded border mb-3 small">
              <div class="row g-2">
                <div class="col-6 col-md-4"><strong>Module initiateur :</strong><br><span class="ds-badge ds-badge-info font-monospace">[[ selectedPayment.source_module ]]</span></div>
                <div class="col-6 col-md-4"><strong>Type d'entité :</strong><br>[[ selectedPayment.source_entity_type || '—' ]]</div>
                <div class="col-12 col-md-4"><strong>Référence externe :</strong><br><code>[[ selectedPayment.external_reference || '—' ]]</code></div>
                <div class="col-6 col-md-4"><strong>Référence source :</strong><br><code>[[ selectedPayment.source_reference || '—' ]]</code></div>
                <div class="col-6 col-md-4"><strong>Payé le :</strong><br>[[ formatDate(selectedPayment.paid_at) ]]</div>
                <div class="col-12 col-md-4"><strong>Clé d'idempotence :</strong><br><code>[[ selectedPayment.idempotency_key || '—' ]]</code></div>
                <div v-if="selectedPayment.failure_code || selectedPayment.failure_reason" class="col-12 text-danger">
                  <strong>Motif d'échec :</strong> [[ selectedPayment.failure_code ]] — [[ selectedPayment.failure_reason ]]
                </div>
              </div>
            </div>

            <!-- Articles commandés TTC -->
            <div class="mb-3">
              <h3 class="h6 fw-bold mb-2">Articles / Lignes commandés (TTC)</h3>
              <div v-if="selectedPayment.items && selectedPayment.items.length" class="table-responsive border rounded">
                <table class="ds-table w-100 mb-0 small">
                  <thead>
                    <tr>
                      <th>Désignation</th>
                      <th class="text-end">Qté</th>
                      <th class="text-end">PU</th>
                      <th class="text-end">Total TTC</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(it, idx) in selectedPayment.items" :key="idx">
                      <td class="fw-semibold">[[ it.name ]]</td>
                      <td class="text-end">[[ it.quantity ]]</td>
                      <td class="text-end">[[ it.unit_price ]] [[ selectedPayment.currency_code ]]</td>
                      <td class="text-end fw-bold">[[ it.total_ttc ]] [[ selectedPayment.currency_code ]]</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p v-else class="small text-muted mb-0">Aucune ligne d'article détaillée fournie par le module initiateur.</p>
            </div>

            <!-- Récapitulatif Financier -->
            <div class="p-3 rounded border bg-light mb-3 small">
              <div class="d-flex justify-content-between mb-1"><span>Montant TTC</span><strong>[[ selectedPayment.amount ]] [[ selectedPayment.currency_code ]]</strong></div>
              <div class="d-flex justify-content-between mb-1"><span>Frais passerelle</span><span>-[[ selectedPayment.fee_amount || 0 ]] [[ selectedPayment.currency_code ]]</span></div>
              <div v-if="selectedPayment.refunded_amount > 0" class="d-flex justify-content-between mb-1 text-danger"><span>Remboursé</span><span>-[[ selectedPayment.refunded_amount ]] [[ selectedPayment.currency_code ]]</span></div>
              <div class="d-flex justify-content-between pt-2 mt-2 border-top fs-6">
                <strong>Net réglé</strong>
                <strong class="text-primary">[[ selectedPayment.settled_amount ]] [[ selectedPayment.currency_code ]]</strong>
              </div>
            </div>

            <!-- Remboursements -->
            <div v-if="selectedPayment.refunds && selectedPayment.refunds.length" class="mb-3">
              <h3 class="h6 fw-bold mb-2">Historique des remboursements</h3>
              <div class="d-flex flex-column gap-1 small">
                <div v-for="rf in selectedPayment.refunds" :key="rf.id" class="p-2 rounded border d-flex justify-content-between">
                  <span>[[ formatDate(rf.refunded_at) ]] — [[ rf.reason || 'Remboursement' ]]</span>
                  <strong class="text-danger">-[[ rf.amount ]] [[ selectedPayment.currency_code ]]</strong>
                </div>
              </div>
            </div>

            <div class="d-flex justify-content-between flex-wrap gap-2">
              <button v-if="selectedPayment.status === 'completed' || selectedPayment.status === 'partially_refunded'" type="button" class="ds-btn ds-btn-outline ds-btn-sm" @click="printReceipt(selectedPayment)">
                Imprimer le reçu
              </button>
              <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm ms-auto" @click="selectedPayment = null">Fermer</button>
            </div>
          </div>
        </div>
      </div>
    `,
    methods: {
      icon(name: string, fill?: string) {
        return iconUrl(name, fill);
      },
      formatDate,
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
      onFilterImmediate(key: string, value: any) {
        this.$store.commit('SET_FILTER', { key, value });
        this.$store.dispatch('fetchAll');
      },
      onFilterDebounced(key: string, value: any) {
        this.$store.commit('SET_FILTER', { key, value });
        if (searchTimer) clearTimeout(searchTimer);
        searchTimer = setTimeout(() => this.$store.dispatch('fetchAll'), 250);
      },
      resetFilters() {
        this.$store.commit('RESET_FILTERS');
        this.$store.dispatch('fetchAll');
      },
      onPaymentsPageChange(e: CustomEvent) {
        this.$store.commit('SET_PAGE', Number(e?.detail?.page) || 1);
        this.$store.dispatch('fetchAll');
      },
      onPaymentsPerPageChange(e: CustomEvent) {
        this.$store.commit('SET_PER_PAGE', Number(e?.detail?.perPage) || 20);
        this.$store.dispatch('fetchAll');
      },
      onProvidersPageChange(e: CustomEvent) {
        this.provPage = Number(e?.detail?.page) || 1;
      },
      onProvidersPerPageChange(e: CustomEvent) {
        this.provPerPage = Number(e?.detail?.perPage) || 20;
        this.provPage = 1;
      },
      async exportCsv() {
        const url = await this.$store.dispatch('getExportUrl');
        if (url) window.open(url, '_blank');
      },
      openDetail(pay: any) {
        this.selectedPayment = pay;
      },
      printReceipt(pay: any) {
        const w = window.open('', '_blank', 'width=720,height=800');
        if (!w) return;
        const rows = (pay.items || [])
          .map((it: any) => `<tr><td>${it.name}</td><td style="text-align:right">${it.quantity}</td><td style="text-align:right">${it.total_ttc} ${pay.currency_code}</td></tr>`)
          .join('');
        w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>Reçu ${pay.payment_number}</title>
          <style>body{font-family:system-ui,sans-serif;padding:32px;color:#0f172a}table{width:100%;border-collapse:collapse;margin:16px 0}th,td{border:1px solid #cbd5e1;padding:8px;font-size:13px}.head{display:flex;justify-content:space-between;border-bottom:2px solid #0f172a;padding-bottom:12px;margin-bottom:16px}</style>
          </head><body>
          <div class="head"><div><h2 style="margin:0">REÇU DE PAIEMENT</h2><div>${pay.payment_number}</div></div><div style="text-align:right"><strong>${pay.direction === 'inbound' ? 'ENCAISSEMENT' : 'DÉCAISSEMENT'}</strong><div>${formatDate(pay.paid_at || pay.created_at)}</div></div></div>
          <p><strong>Expéditeur :</strong> ${pay.sender_name || pay.payer_name}<br><strong>Destinataire :</strong> ${pay.recipient_name || 'Organisation'}<br><strong>Moyen :</strong> ${pay.provider_code} • <strong>Module :</strong> ${pay.source_module}<br><strong>Référence :</strong> ${pay.external_reference || pay.source_reference || '—'}</p>
          ${rows ? `<table><thead><tr><th>Article</th><th style="text-align:right">Qté</th><th style="text-align:right">Total TTC</th></tr></thead><tbody>${rows}</tbody></table>` : ''}
          <h3>Total TTC : ${pay.amount} ${pay.currency_code}</h3>
          <p>Frais : ${pay.fee_amount || 0} ${pay.currency_code} • Net réglé : ${pay.settled_amount} ${pay.currency_code}</p>
          </body></html>`);
        w.document.close();
        w.print();
      },
      async onComplete(id: string) {
        await this.$store.dispatch('runAction', { action: 'complete', payload: { payment_id: id }, successMessage: this.labels.completedSuccess });
      },
      async onFail(id: string) {
        const reason = window.prompt('Motif de l\'échec du paiement :', 'Transaction non vérifiée');
        if (reason === null) return;
        await this.$store.dispatch('runAction', {
          action: 'fail',
          payload: { payment_id: id, failure_code: 'MANUAL_FAIL', failure_reason: reason },
          successMessage: 'Paiement marqué comme échoué.',
        });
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
    },
    mounted() {
      const hash = (window.location.hash || '').replace(/^#\/?/, '').split('?')[0];
      if (['all', 'pending', 'completed', 'incidents', 'providers'].includes(hash)) {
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
