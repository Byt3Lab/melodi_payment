"""Définitions des permissions RBAC fines pour ``melodi_payment``."""

from __future__ import annotations

from core.module import Perm

PAYMENT_PERMISSIONS: list[Perm] = [
    Perm("payment:read", "Consulter les paiements et le tableau de bord"),
    Perm("payment:create", "Créer des demandes de paiement"),
    Perm("payment:process", "Exécuter ou relancer des tentatives de paiement"),
    Perm("payment:cancel", "Annuler des demandes de paiement en attente"),
    Perm("payment:refund", "Initier et exécuter des remboursements"),
    Perm("payment:reconcile", "Effectuer le rapprochement et la synchronisation externe"),
    Perm("payment:attempts:read", "Consulter l'historique technique des tentatives"),
    Perm("payment:refunds:read", "Consulter les remboursements"),
    Perm("payment:providers:read", "Consulter les connecteurs providers et méthodes"),
    Perm("payment:logs:read", "Consulter les journaux d'audit et callbacks"),
    Perm("payment:settings:read", "Consulter les paramètres du module de paiement"),
    Perm("payment:admin", "Administration complète de l'infrastructure de paiement"),
]
