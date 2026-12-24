from __future__ import annotations

from typing import Any

from core.module import ApplicationModule, Permission
from modules.melodi_payment.config import PaymentTables
from modules.melodi_payment.controllers.api import PaymentAPIController
from modules.melodi_payment.controllers.web import PaymentWebController
from modules.melodi_payment.services import PaymentService


class PaymentModule(ApplicationModule):
    """Module de base autonome de gestion des paiements et remboursements."""

    def __init__(self) -> None:
        super().__init__(name="melodi_payment", router_name="melodi_payment")
        self.payment_service: PaymentService | None = None

    def _get_permissions(self) -> list[Permission]:
        return [
            Permission(self, "payment:read", description="Consulter les paiements, remboursements et moyens de paiement"),
            Permission(self, "payment:write", description="Enregistrer, valider, rembourser et annuler des paiements"),
        ]

    async def run_dev_migrations(self) -> None:
        from modules.melodi_payment.models import PaymentModel, PaymentProviderModel, RefundModel

        await self.app.db.create_all([PaymentProviderModel])
        if getattr(self.app, "db", None) is not None and self.app.db.is_postgresql():
            import importlib
            from core.db.partitioning import ensure_partitioned_table_pg
            from modules.melodi_payment.config import PaymentTables
            mig_mod = importlib.import_module("modules.melodi_payment.migrations.001_partition_payments")
            async with self.app.db.get_session() as session:
                await ensure_partitioned_table_pg(
                    session,
                    PaymentTables.PAYMENTS,
                    mig_mod.build_payment_payments_pg_ddl(),
                    index_sqls=mig_mod.PAYMENT_PAYMENTS_PG_INDEXES,
                    drop_incoming_fks=True,
                )
                await session.commit()
        await self.app.db.create_all([PaymentModel, RefundModel])
        for col, col_type in [
            ("idempotency_key", "VARCHAR(120)"),
            ("checkout_url", "VARCHAR(500)"),
            ("fee_amount", "NUMERIC(15, 2) DEFAULT 0.00"),
            ("failed_at", "TIMESTAMP"),
            ("failure_code", "VARCHAR(80)"),
            ("failure_reason", "TEXT"),
            ("sender_name", "VARCHAR(180)"),
            ("sender_email", "VARCHAR(160)"),
            ("recipient_name", "VARCHAR(180)"),
            ("recipient_email", "VARCHAR(160)"),
            ("items_json", "TEXT"),
        ]:
            try:
                await self.app.db.execute(
                    f"ALTER TABLE {PaymentTables.PAYMENTS} ADD COLUMN IF NOT EXISTS {col} {col_type};",
                    query_type="write",
                )
            except Exception:
                pass

    def _register_actions(self) -> None:
        self.add_action("payment.list", self.action_list_payments)
        self.add_action("payment.get", self.action_get_payment)
        self.add_action("payment.create", self.action_create_payment)
        self.add_action("payment.complete", self.action_complete_payment)
        self.add_action("payment.fail", self.action_fail_payment)
        self.add_action("payment.refund", self.action_refund_payment)
        self.add_action("payment.cancel", self.action_cancel_payment)
        self.add_action("payment.checkout", self.action_initiate_checkout)
        self.add_action("payment.gateway.register", self.action_register_gateway)
        self.add_action("payment.webhook.handle", self.action_handle_webhook)
        self.add_action("payment.providers.list", self.action_list_providers)
        self.add_action("payment.providers.upsert", self.action_upsert_provider)
        self.add_action("payment.stats", self.action_stats)
        self.add_action("payment.seed", self.action_seed)

    def _register_routes(self) -> None:
        for router in (self.api_router, self.api_admin_router):
            router.add_route("/stats", PaymentAPIController.stats, methods=["GET"])
            router.add_route("/filters", PaymentAPIController.filter_options, methods=["GET"])
            router.add_route("/providers", PaymentAPIController.list_providers, methods=["GET"])
            router.add_route("/providers", PaymentAPIController.upsert_provider, methods=["POST"])
            router.add_route("/providers/<code>", PaymentAPIController.upsert_provider, methods=["PUT", "POST"])
            router.add_route("/payments", PaymentAPIController.list_payments, methods=["GET"])
            router.add_route("/payments", PaymentAPIController.create_payment, methods=["POST"])
            # Routes d'actions fixes (§8.1)
            router.add_route("/payments/export", PaymentAPIController.export_csv, methods=["GET"])
            router.add_route("/payments/complete", PaymentAPIController.complete_payment, methods=["POST"])
            router.add_route("/payments/fail", PaymentAPIController.fail_payment, methods=["POST"])
            router.add_route("/payments/checkout", PaymentAPIController.initiate_checkout, methods=["POST"])
            router.add_route("/payments/refund", PaymentAPIController.refund_payment, methods=["POST"])
            router.add_route("/payments/cancel", PaymentAPIController.cancel_payment, methods=["POST"])
            router.add_route("/payments/<payment_id>", PaymentAPIController.get_payment, methods=["GET"])
            router.add_route("/payments/<payment_id>", PaymentAPIController.delete_payment, methods=["DELETE"])
            router.add_route("/seed", PaymentAPIController.seed_defaults, methods=["POST"])

        self.api_router.add_route("/webhooks/<provider_code>", PaymentAPIController.handle_webhook, methods=["POST"])

        self.admin_router.add_route("", PaymentWebController.index, methods=["GET"])
        self.admin_router.add_route("/", PaymentWebController.index, methods=["GET"])

    def _register_navigation(self) -> None:
        perm_read = "melodi_payment.payment:read"
        self.register_navigation(
            id="melodi_payment_root",
            label="Paiements",
            icon="name=payments&fill=white",
            url="/admin/melodi_payment/#/all",
            priority=44,
            required_permission=perm_read,
            children=[
                {
                    "id": "melodi_payment_all",
                    "label": "Tous les paiements",
                    "icon": "name=account_balance_wallet&fill=white",
                    "url": "/admin/melodi_payment/#/all",
                    "required_permission": perm_read,
                },
                {
                    "id": "melodi_payment_pending",
                    "label": "En attente",
                    "icon": "name=schedule&fill=white",
                    "url": "/admin/melodi_payment/#/pending",
                    "required_permission": perm_read,
                },
                {
                    "id": "melodi_payment_completed",
                    "label": "Validés",
                    "icon": "name=check_circle&fill=white",
                    "url": "/admin/melodi_payment/#/completed",
                    "required_permission": perm_read,
                },
                {
                    "id": "melodi_payment_providers",
                    "label": "Moyens de paiement",
                    "icon": "name=credit_card&fill=white",
                    "url": "/admin/melodi_payment/#/providers",
                    "required_permission": perm_read,
                },
            ],
        )

    async def _integrate_with_invoicing(self) -> None:
        await self.register_virtual_fk(
            target_module="melodi_invoicing",
            hook_name="invoice.before_delete",
            source_table=PaymentTables.PAYMENTS,
            source_column="invoice_id",
            target_table="ml_inv_invoices",
            target_column="id",
            on_delete="RESTRICT",
            description="Empêche la suppression d'une facture liée à des paiements.",
        )

    async def _integrate_with_contacts(self) -> None:
        await self.register_virtual_fk(
            target_module="melodi_contacts",
            hook_name="contact.before_delete",
            source_table=PaymentTables.PAYMENTS,
            source_column="contact_id",
            target_table="ml_melodi_contacts_contacts",
            target_column="id",
            on_delete="SET_NULL",
            description="Détache contact_id sur les paiements si le contact est supprimé.",
        )

    async def _integrate_with_branches(self) -> None:
        await self.register_virtual_fk(
            target_module="melodi_branches",
            hook_name="branch.before_delete",
            source_table=PaymentTables.PAYMENTS,
            source_column="branch_id",
            target_table="ml_melodi_branches_branches",
            target_column="id",
            on_delete="SET_NULL",
            description="Détache branch_id sur les paiements si l'agence est supprimée.",
        )

    async def load(self) -> None:
        self.permissions = self._get_permissions()
        self.payment_service = PaymentService(self)

        if getattr(getattr(self.app, "server", None), "app", None) and self.app.server.app.debug:
            await self.run_dev_migrations()

        self._register_actions()
        self._register_routes()
        self._register_navigation()

        try:
            from modules.melodi_payment.config import PaymentTables
            self.register_partitioned_table(
                table_name=PaymentTables.PAYMENTS,
                column="created_at",
                interval="yearly",
                precreate=2,
                create_default=True,
                retention_periods=None,
                retention_action="detach",
                description="Transactions de paiement (conservation légale)",
            )
        except Exception:
            pass

        # Intégrations 100 % optionnelles
        await self.integration_with_module("melodi_invoicing", self._integrate_with_invoicing)
        await self.integration_with_module("melodi_contacts", self._integrate_with_contacts)
        await self.integration_with_module("melodi_branches", self._integrate_with_branches)

    # ─── Handlers d'Actions Inter-Modules ──────────────────────────────────────

    async def action_list_payments(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        p = payload or {}
        assert self.payment_service is not None
        return await self.payment_service.list_payments(
            search=p.get("search"),
            status=p.get("status"),
            direction=p.get("direction"),
            provider_code=p.get("provider_code"),
            invoice_id=p.get("invoice_id"),
            contact_id=p.get("contact_id"),
            source_module=p.get("source_module"),
            limit=p.get("limit"),
            offset=p.get("offset"),
        )

    async def action_get_payment(self, payload: dict[str, Any] | str | None = None) -> dict[str, Any] | None:
        pid = payload.get("payment_id") or payload.get("id") if isinstance(payload, dict) else payload
        if not pid:
            return None
        assert self.payment_service is not None
        try:
            return await self.payment_service.get_payment(str(pid))
        except Exception:
            return None

    async def action_create_payment(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert self.payment_service is not None
        return await self.payment_service.create_payment(payload or {})

    async def action_complete_payment(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.payment_service is not None
        return await self.payment_service.complete_payment(
            str(p.get("payment_id") or p.get("id") or ""),
            external_reference=p.get("external_reference"),
            fee_amount=p.get("fee_amount"),
        )

    async def action_fail_payment(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.payment_service is not None
        return await self.payment_service.fail_payment(
            str(p.get("payment_id") or p.get("id") or ""),
            failure_code=p.get("failure_code"),
            failure_reason=p.get("failure_reason"),
        )

    async def action_initiate_checkout(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.payment_service is not None
        return await self.payment_service.initiate_checkout(
            str(p.get("payment_id") or p.get("id") or "")
        )

    async def action_register_gateway(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.payment_service is not None
        code = str(p.get("provider_code") or "").strip().upper()
        gateway = p.get("gateway")
        if not code or gateway is None:
            raise ValueError("provider_code et gateway sont requis.")
        self.payment_service.register_gateway(code, gateway)
        return {"registered": True, "provider_code": code}

    async def action_handle_webhook(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.payment_service is not None
        return await self.payment_service.handle_webhook(
            str(p.get("provider_code") or "").strip().upper(),
            headers=dict(p.get("headers") or {}),
            raw_body=p.get("raw_body") or b"{}",
            payload=dict(p.get("payload") or {}),
        )

    async def action_refund_payment(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.payment_service is not None
        return await self.payment_service.refund_payment(
            str(p.get("payment_id") or p.get("id") or ""),
            p.get("amount", 0),
            reason=p.get("reason"),
            source_module=p.get("source_module"),
        )

    async def action_cancel_payment(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.payment_service is not None
        return await self.payment_service.cancel_payment(str(p.get("payment_id") or p.get("id") or ""))

    async def action_list_providers(self, payload: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        assert self.payment_service is not None
        return await self.payment_service.list_providers()

    async def action_upsert_provider(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert self.payment_service is not None
        return await self.payment_service.upsert_provider(payload or {})

    async def action_stats(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        p = payload or {}
        assert self.payment_service is not None
        return await self.payment_service.get_stats(source_module=p.get("source_module"))

    async def action_seed(self, payload: dict[str, Any] | None = None) -> dict[str, int]:
        assert self.payment_service is not None
        return await self.payment_service.seed_defaults()


module = PaymentModule()
