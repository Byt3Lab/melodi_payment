import{createApp as r}from"/static/base/melodiJS/index.js";import{store as p}from"./store.js";import{router as m}from"./router.js";function u(){const s=document.getElementById("melodi-payment-i18n");if(!s)return{};try{return JSON.parse(s.textContent||"{}")}catch{return{}}}function b(s,a){const n=window._url;return typeof n=="function"?n("icons",a?{name:s,fill:a}:{name:s}):`/static_base_icons?name=${encodeURIComponent(s)}${a?`&fill=${encodeURIComponent(a)}`:""}`}function o(s){if(!s)return"\u2014";try{const a=new Date(s);return Number.isNaN(a.getTime())?s:a.toLocaleString("fr-FR",{day:"2-digit",month:"2-digit",year:"numeric",hour:"2-digit",minute:"2-digit"})}catch{return s}}function c(){if(!document.getElementById("melodi-payment-app"))return;const a=u();let n=null;const i=r({delimiters:["[[","]]"],data(){return{labels:a,selectedPayment:null,showAdvancedFilters:!1,provPage:1,provPerPage:20}},computed:{paginatedProviders(){const e=this.$store.state.providers||[],t=window.melodi?.pagination;if(t&&typeof t.slice=="function")return t.slice(e,this.provPage,this.provPerPage);const d=(this.provPage-1)*this.provPerPage;return e.slice(d,d+this.provPerPage)}},template:`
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
          <button type="button" class="ds-close-btn" @click="$store.commit('SET_ERROR', null)">\u2715</button>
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

        <!-- ONGLETS + BARRE DE FILTRES AVANC\xC9S -->
        <div class="ds-card p-3 mb-3">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
            <div class="d-flex flex-wrap gap-2">
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'all' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('all')">[[ labels.tabAll ]]</button>
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'pending' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('pending')">[[ labels.tabPending ]]</button>
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'completed' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('completed')">[[ labels.tabCompleted ]]</button>
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'incidents' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('incidents')">[[ labels.tabIncidents || '\xC9chou\xE9s / Rembours\xE9s' ]]</button>
              <button type="button" class="ds-btn ds-btn-sm pay-tab-btn" :class="$store.state.activeTab === 'providers' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('providers')">[[ labels.tabProviders ]]</button>
            </div>
            <div v-if="$store.state.activeTab !== 'providers'" class="d-flex gap-2">
              <button type="button" class="ds-btn ds-btn-outline ds-btn-sm" @click="showAdvancedFilters = !showAdvancedFilters">
                [[ showAdvancedFilters ? 'Masquer filtres' : 'Filtres avanc\xE9s' ]]
              </button>
              <button type="button" class="ds-btn ds-btn-ghost ds-btn-sm" @click="resetFilters">R\xE9initialiser</button>
            </div>
          </div>

          <div v-if="$store.state.activeTab !== 'providers'" class="row g-2">
            <div class="col-12 col-md-4">
              <input type="search" class="ds-input w-100" :placeholder="labels.searchPlaceholder" :value="$store.state.search" @input="onFilterDebounced('search', $event.target.value)" />
            </div>
            <div class="col-6 col-md-2">
              <select class="ds-input w-100" :value="$store.state.directionFilter" @change="onFilterImmediate('directionFilter', $event.target.value)">
                <option value="">Sens : Tous</option>
                <option value="inbound">\u2193 Encaissement</option>
                <option value="outbound">\u2191 D\xE9caissement</option>
              </select>
            </div>
            <div class="col-6 col-md-3">
              <select class="ds-input w-100" :value="$store.state.providerFilter" @change="onFilterImmediate('providerFilter', $event.target.value)">
                <option value="">Moyen : Tous</option>
                <option v-for="p in $store.state.providers" :key="p.code" :value="p.code">[[ p.code ]] \u2014 [[ p.name ]]</option>
              </select>
            </div>
            <div class="col-12 col-md-3">
              <select class="ds-input w-100" :value="$store.state.sourceModuleFilter" @change="onFilterImmediate('sourceModuleFilter', $event.target.value)">
                <option value="">Module initiateur : Tous</option>
                <option v-for="m in $store.state.filterOptions.source_modules" :key="m" :value="m">[[ m ]]</option>
              </select>
            </div>
          </div>

          <!-- Ligne de filtres avanc\xE9s (Date, Devise, Montant min/max) -->
          <div v-if="$store.state.activeTab !== 'providers' && showAdvancedFilters" class="row g-2 mt-2 pt-2 border-top">
            <div class="col-6 col-md-2">
              <label class="small text-muted d-block mb-1">Devise</label>
              <select class="ds-input w-100" :value="$store.state.currencyFilter" @change="onFilterImmediate('currencyFilter', $event.target.value)">
                <option value="">Toutes</option>
                <option v-for="c in $store.state.filterOptions.currencies" :key="c" :value="c">[[ c ]]</option>
              </select>
            </div>
            <div class="col-6 col-md-2">
              <label class="small text-muted d-block mb-1">Date d\xE9but</label>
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
              <input type="number" step="any" min="0" class="ds-input w-100" placeholder="\u221E" :value="$store.state.amountMax" @input="onFilterDebounced('amountMax', $event.target.value)" />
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
            <h2 class="h6 fw-bold mb-1">Aucun moyen de paiement enregistr\xE9</h2>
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
                    <span v-if="p.has_gateway_adapter" class="ds-badge ds-badge-success">[[ labels.gatewayConnected || 'Connect\xE9e' ]]</span>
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
                  <th>Exp\xE9diteur \u2192 Destinataire</th>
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
                      R\xE9f: [[ pay.external_reference || pay.source_reference ]]
                    </div>
                  </td>
                  <td>
                    <span v-if="pay.direction === 'inbound'" class="ds-badge ds-badge-success">\u2193 Encaissement</span>
                    <span v-else class="ds-badge ds-badge-danger">\u2191 D\xE9caissement</span>
                  </td>
                  <td>
                    <div class="fw-semibold small">[[ pay.sender_name || pay.payer_name ]]</div>
                    <div class="small text-muted">\u2192 [[ pay.recipient_name || 'Organisation' ]]</div>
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
                      <button type="button" class="ds-btn ds-btn-outline ds-btn-sm" @click="openDetail(pay)">D\xE9tail</button>
                      <a v-if="pay.status === 'pending' && pay.checkout_url" :href="pay.checkout_url" target="_blank" class="ds-btn ds-btn-secondary ds-btn-sm text-decoration-none">Checkout</a>
                      <button v-if="pay.status === 'pending'" type="button" class="ds-btn ds-btn-primary ds-btn-sm" @click="onComplete(pay.id)">[[ labels.actionComplete ]]</button>
                      <button v-if="pay.status === 'pending'" type="button" class="ds-btn ds-btn-danger ds-btn-sm" @click="onFail(pay.id)">\xC9chec</button>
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

        <!-- MODALE D\xC9TAIL DE TRANSACTION (Articles TTC, Exp\xE9diteur/Destinataire, Re\xE7u) -->
        <div v-if="selectedPayment" class="pay-modal-backdrop" @click.self="selectedPayment = null">
          <div class="pay-modal-dialog" style="max-width: 720px; width: 95%;">
            <div class="d-flex justify-content-between align-items-start gap-2 mb-3 pb-2 border-bottom">
              <div>
                <div class="d-flex align-items-center flex-wrap gap-2 mb-1">
                  <h2 class="h5 fw-bold mb-0 font-monospace">[[ selectedPayment.payment_number ]]</h2>
                  <span v-if="selectedPayment.direction === 'inbound'" class="ds-badge ds-badge-success">\u2193 Encaissement</span>
                  <span v-else class="ds-badge ds-badge-danger">\u2191 D\xE9caissement</span>
                  <span class="ds-badge ds-badge-pill" :class="statusBadge(selectedPayment.status)">[[ selectedPayment.status ]]</span>
                </div>
                <div class="small text-muted">Cr\xE9\xE9 le [[ formatDate(selectedPayment.created_at) ]] \u2022 Moyen : <strong>[[ selectedPayment.provider_code ]]</strong></div>
              </div>
              <button type="button" class="ds-close-btn" @click="selectedPayment = null">\u2715</button>
            </div>

            <!-- Exp\xE9diteur & Destinataire -->
            <div class="row g-2 mb-3">
              <div class="col-12 col-md-6">
                <div class="p-3 rounded border bg-light h-100">
                  <div class="small text-muted text-uppercase fw-bold mb-1">Exp\xE9diteur</div>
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

            <!-- Origine & Tra\xE7abilit\xE9 -->
            <div class="p-3 rounded border mb-3 small">
              <div class="row g-2">
                <div class="col-6 col-md-4"><strong>Module initiateur :</strong><br><span class="ds-badge ds-badge-info font-monospace">[[ selectedPayment.source_module ]]</span></div>
                <div class="col-6 col-md-4"><strong>Type d'entit\xE9 :</strong><br>[[ selectedPayment.source_entity_type || '\u2014' ]]</div>
                <div class="col-12 col-md-4"><strong>R\xE9f\xE9rence externe :</strong><br><code>[[ selectedPayment.external_reference || '\u2014' ]]</code></div>
                <div class="col-6 col-md-4"><strong>R\xE9f\xE9rence source :</strong><br><code>[[ selectedPayment.source_reference || '\u2014' ]]</code></div>
                <div class="col-6 col-md-4"><strong>Pay\xE9 le :</strong><br>[[ formatDate(selectedPayment.paid_at) ]]</div>
                <div class="col-12 col-md-4"><strong>Cl\xE9 d'idempotence :</strong><br><code>[[ selectedPayment.idempotency_key || '\u2014' ]]</code></div>
                <div v-if="selectedPayment.failure_code || selectedPayment.failure_reason" class="col-12 text-danger">
                  <strong>Motif d'\xE9chec :</strong> [[ selectedPayment.failure_code ]] \u2014 [[ selectedPayment.failure_reason ]]
                </div>
              </div>
            </div>

            <!-- Articles command\xE9s TTC -->
            <div class="mb-3">
              <h3 class="h6 fw-bold mb-2">Articles / Lignes command\xE9s (TTC)</h3>
              <div v-if="selectedPayment.items && selectedPayment.items.length" class="table-responsive border rounded">
                <table class="ds-table w-100 mb-0 small">
                  <thead>
                    <tr>
                      <th>D\xE9signation</th>
                      <th class="text-end">Qt\xE9</th>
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
              <p v-else class="small text-muted mb-0">Aucune ligne d'article d\xE9taill\xE9e fournie par le module initiateur.</p>
            </div>

            <!-- R\xE9capitulatif Financier -->
            <div class="p-3 rounded border bg-light mb-3 small">
              <div class="d-flex justify-content-between mb-1"><span>Montant TTC</span><strong>[[ selectedPayment.amount ]] [[ selectedPayment.currency_code ]]</strong></div>
              <div class="d-flex justify-content-between mb-1"><span>Frais passerelle</span><span>-[[ selectedPayment.fee_amount || 0 ]] [[ selectedPayment.currency_code ]]</span></div>
              <div v-if="selectedPayment.refunded_amount > 0" class="d-flex justify-content-between mb-1 text-danger"><span>Rembours\xE9</span><span>-[[ selectedPayment.refunded_amount ]] [[ selectedPayment.currency_code ]]</span></div>
              <div class="d-flex justify-content-between pt-2 mt-2 border-top fs-6">
                <strong>Net r\xE9gl\xE9</strong>
                <strong class="text-primary">[[ selectedPayment.settled_amount ]] [[ selectedPayment.currency_code ]]</strong>
              </div>
            </div>

            <!-- Remboursements -->
            <div v-if="selectedPayment.refunds && selectedPayment.refunds.length" class="mb-3">
              <h3 class="h6 fw-bold mb-2">Historique des remboursements</h3>
              <div class="d-flex flex-column gap-1 small">
                <div v-for="rf in selectedPayment.refunds" :key="rf.id" class="p-2 rounded border d-flex justify-content-between">
                  <span>[[ formatDate(rf.refunded_at) ]] \u2014 [[ rf.reason || 'Remboursement' ]]</span>
                  <strong class="text-danger">-[[ rf.amount ]] [[ selectedPayment.currency_code ]]</strong>
                </div>
              </div>
            </div>

            <div class="d-flex justify-content-between flex-wrap gap-2">
              <button v-if="selectedPayment.status === 'completed' || selectedPayment.status === 'partially_refunded'" type="button" class="ds-btn ds-btn-outline ds-btn-sm" @click="printReceipt(selectedPayment)">
                Imprimer le re\xE7u
              </button>
              <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm ms-auto" @click="selectedPayment = null">Fermer</button>
            </div>
          </div>
        </div>
      </div>
    `,methods:{icon(e,t){return b(e,t)},formatDate:o,statusBadge(e){return e==="completed"?"ds-badge-success":e==="pending"||e==="partially_refunded"?"ds-badge-warning":e==="failed"||e==="cancelled"||e==="refunded"?"ds-badge-danger":"ds-badge-neutral"},setTab(e){this.$store.commit("SET_TAB",e),this.$router.push("/"+e),this.$store.dispatch("fetchAll")},onFilterImmediate(e,t){this.$store.commit("SET_FILTER",{key:e,value:t}),this.$store.dispatch("fetchAll")},onFilterDebounced(e,t){this.$store.commit("SET_FILTER",{key:e,value:t}),n&&clearTimeout(n),n=setTimeout(()=>this.$store.dispatch("fetchAll"),250)},resetFilters(){this.$store.commit("RESET_FILTERS"),this.$store.dispatch("fetchAll")},onPaymentsPageChange(e){this.$store.commit("SET_PAGE",Number(e?.detail?.page)||1),this.$store.dispatch("fetchAll")},onPaymentsPerPageChange(e){this.$store.commit("SET_PER_PAGE",Number(e?.detail?.perPage)||20),this.$store.dispatch("fetchAll")},onProvidersPageChange(e){this.provPage=Number(e?.detail?.page)||1},onProvidersPerPageChange(e){this.provPerPage=Number(e?.detail?.perPage)||20,this.provPage=1},async exportCsv(){const e=await this.$store.dispatch("getExportUrl");e&&window.open(e,"_blank")},openDetail(e){this.selectedPayment=e},printReceipt(e){const t=window.open("","_blank","width=720,height=800");if(!t)return;const d=(e.items||[]).map(l=>`<tr><td>${l.name}</td><td style="text-align:right">${l.quantity}</td><td style="text-align:right">${l.total_ttc} ${e.currency_code}</td></tr>`).join("");t.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>Re\xE7u ${e.payment_number}</title>
          <style>body{font-family:system-ui,sans-serif;padding:32px;color:#0f172a}table{width:100%;border-collapse:collapse;margin:16px 0}th,td{border:1px solid #cbd5e1;padding:8px;font-size:13px}.head{display:flex;justify-content:space-between;border-bottom:2px solid #0f172a;padding-bottom:12px;margin-bottom:16px}</style>
          </head><body>
          <div class="head"><div><h2 style="margin:0">RE\xC7U DE PAIEMENT</h2><div>${e.payment_number}</div></div><div style="text-align:right"><strong>${e.direction==="inbound"?"ENCAISSEMENT":"D\xC9CAISSEMENT"}</strong><div>${o(e.paid_at||e.created_at)}</div></div></div>
          <p><strong>Exp\xE9diteur :</strong> ${e.sender_name||e.payer_name}<br><strong>Destinataire :</strong> ${e.recipient_name||"Organisation"}<br><strong>Moyen :</strong> ${e.provider_code} \u2022 <strong>Module :</strong> ${e.source_module}<br><strong>R\xE9f\xE9rence :</strong> ${e.external_reference||e.source_reference||"\u2014"}</p>
          ${d?`<table><thead><tr><th>Article</th><th style="text-align:right">Qt\xE9</th><th style="text-align:right">Total TTC</th></tr></thead><tbody>${d}</tbody></table>`:""}
          <h3>Total TTC : ${e.amount} ${e.currency_code}</h3>
          <p>Frais : ${e.fee_amount||0} ${e.currency_code} \u2022 Net r\xE9gl\xE9 : ${e.settled_amount} ${e.currency_code}</p>
          </body></html>`),t.document.close(),t.print()},async onComplete(e){await this.$store.dispatch("runAction",{action:"complete",payload:{payment_id:e},successMessage:this.labels.completedSuccess})},async onFail(e){const t=window.prompt("Motif de l'\xE9chec du paiement :","Transaction non v\xE9rifi\xE9e");t!==null&&await this.$store.dispatch("runAction",{action:"fail",payload:{payment_id:e,failure_code:"MANUAL_FAIL",failure_reason:t},successMessage:"Paiement marqu\xE9 comme \xE9chou\xE9."})},async onRefund(e){const t=window.prompt(this.labels.refundPrompt||"Montant \xE0 rembourser :",String(e.net_amount));t&&await this.$store.dispatch("runAction",{action:"refund",payload:{payment_id:e.id,amount:t},successMessage:this.labels.refundedSuccess})},async onDelete(e){window.confirm(this.labels.deleteConfirm||"Confirmer ?")&&await this.$store.dispatch("deletePayment",{id:e,successMessage:this.labels.deletedSuccess})}},mounted(){const e=(window.location.hash||"").replace(/^#\/?/,"").split("?")[0];["all","pending","completed","incidents","providers"].includes(e)&&this.$store.commit("SET_TAB",e),this.$store.dispatch("fetchAll")}});i.use(p),i.use(m),i.mount("#melodi-payment-app")}document.readyState==="loading"?document.addEventListener("DOMContentLoaded",c):c();
//# sourceMappingURL=app.js.map
