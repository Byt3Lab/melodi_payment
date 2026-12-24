// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';

const EmptyView = { template: '<div></div>' };

export const router = new MelodiRouter({
  mode: 'hash',
  routes: [
    { path: '/', name: 'pay-root', component: EmptyView },
    { path: '/all', name: 'pay-all', component: EmptyView },
    { path: '/pending', name: 'pay-pending', component: EmptyView },
    { path: '/completed', name: 'pay-completed', component: EmptyView },
    { path: '/incidents', name: 'pay-incidents', component: EmptyView },
    { path: '/providers', name: 'pay-providers', component: EmptyView },
    { path: '*', name: 'pay-fallback', component: EmptyView },
  ],
});
