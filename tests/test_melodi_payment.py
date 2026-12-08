import json
import os
import unittest
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.module.module_manager import ModuleManager
from modules.melodi_payment.config import MODULE_NAME, PREFIX_TABLE, PaymentTables
from modules.melodi_payment.models import PaymentModel, PaymentProviderModel, RefundModel
from modules.melodi_payment.module import PaymentModule
from modules.melodi_payment.services import PaymentService, PaymentValidationError, PaymentVetoError


class _InMemoryDB:
    def __init__(self) -> None:
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
        self.session_factory = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

    async def create_tables(self) -> None:
        tables = [PaymentProviderModel.__table__, PaymentModel.__table__, RefundModel.__table__]
        async with self.engine.begin() as conn:
            await conn.run_sync(lambda sc: PaymentModel.metadata.create_all(sc, tables=tables))

    @asynccontextmanager
    async def get_session(self):
        async with self.session_factory() as session:
            yield session

    async def close(self) -> None:
        await self.engine.dispose()


class TestMelodiPaymentModule(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = _InMemoryDB()
        await self.db.create_tables()
        self.filters: dict[str, list] = {}
        self.events: list[tuple[str, dict]] = []

        self.app = MagicMock()
        self.app.db = self.db
        self.app.server = MagicMock()
        self.app.server.app = MagicMock()
        self.app.server.app.debug = False
        self.app.event_bus = None

        self.mod = PaymentModule()
        self.mod.app = self.app
        self.mod.dirname = MODULE_NAME
        self.mod.t = lambda key, default=None, context=None: default or key

        async def _exec_filter(hook_name, payload=None):
            current = payload
            for fn in self.filters.get(hook_name, []):
                current = await fn(current)
            return current

        async def _notify_event(event_name, data=None):
            self.events.append((event_name, data))

        self.mod.execute_filter = _exec_filter
        self.mod.notify_event_listener = _notify_event
        self.service = PaymentService(self.mod)
        self.mod.payment_service = self.service

    async def asyncTearDown(self):
        await self.db.close()

    def test_01_standalone_manifest_prefix_and_no_inter_module_fks(self):
        mm = ModuleManager.__new__(ModuleManager)
        self.assertTrue(mm.is_valid_module_name("melodi_payment"))
        self.assertTrue(PREFIX_TABLE.endswith("_"))
        self.assertTrue(PaymentTables.PAYMENTS.startswith(PREFIX_TABLE))

        with open("modules/melodi_payment/infos.json", encoding="utf-8") as fh:
            info = json.load(fh)
        self.assertEqual(info["depends"], ["base"])

        own_tables = {PaymentTables.PROVIDERS, PaymentTables.PAYMENTS, PaymentTables.REFUNDS}
        for model in (PaymentProviderModel, PaymentModel, RefundModel):
            for fk in model.__table__.foreign_keys:
                self.assertIn(fk.column.table.name, own_tables)

    async def test_02_module_load_rbac_nav_and_optional_integrations(self):
        mod = PaymentModule()
        mod.app = self.app
        mod.api_router = MagicMock()
        mod.api_admin_router = MagicMock()
        mod.admin_router = MagicMock()
        mod.add_action = MagicMock()
        mod.register_navigation = MagicMock()
        mod.integration_with_module = AsyncMock()

        await mod.load()

        self.assertEqual(mod.integration_with_module.await_count, 3)
        nav_kwargs = mod.register_navigation.call_args.kwargs
        self.assertEqual(nav_kwargs["required_permission"], "melodi_payment.payment:read")
        for child in nav_kwargs["children"]:
            self.assertEqual(child["required_permission"], "melodi_payment.payment:read")

        for lang in ("fr", "en"):
            self.assertTrue(os.path.exists(f"modules/melodi_payment/langs/{lang}/messages.json"))

    async def test_03_payment_lifecycle_refunds_and_source_traceability(self):
        await self.service.seed_defaults()

        # Paiement initié par byt3lab_asso
        pay = await self.service.create_payment(
            {
                "direction": "inbound",
                "provider_code": "MOBILE_MONEY",
                "payer_name": "Amina Ndiaye",
                "amount": 25000,
                "currency_code": "XAF",
                "source_module": "byt3lab_asso",
                "source_entity_type": "membership_fee",
                "source_entity_id": "fee_42",
                "source_reference": "COT-2026-0042",
            }
        )
        self.assertEqual(pay["status"], "pending")
        self.assertEqual(pay["source_module"], "byt3lab_asso")

        completed = await self.service.complete_payment(pay["id"], external_reference="OM-998877")
        self.assertEqual(completed["status"], "completed")

        # Remboursement partiel puis solde
        r1 = await self.service.refund_payment(pay["id"], 10000, reason="Trop-perçu", source_module="byt3lab_asso")
        self.assertEqual(r1["status"], "partially_refunded")
        self.assertEqual(r1["net_amount"], 15000.0)

        with self.assertRaises(PaymentValidationError):
            await self.service.refund_payment(pay["id"], 20000)

        r2 = await self.service.refund_payment(pay["id"], 15000, reason="Annulation adhésion")
        self.assertEqual(r2["status"], "refunded")
        self.assertEqual(r2["net_amount"], 0.0)

    async def test_04_before_delete_virtual_fk_veto(self):
        p = await self.service.create_payment({"payer_name": "Test", "amount": 5000})

        async def veto_pay(payload):
            if payload["entity_id"] == p["id"]:
                payload["allowed"] = False
                payload["reason"] = "Paiement verrouillé par melodi_treasury"
            return payload

        self.filters["payment.before_delete"] = [veto_pay]
        with self.assertRaises(PaymentVetoError):
            await self.service.delete_payment(p["id"])

        self.filters.clear()
        deleted = await self.service.delete_payment(p["id"])
        self.assertTrue(deleted["deleted"])


if __name__ == "__main__":
    unittest.main()
