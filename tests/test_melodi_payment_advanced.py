import asyncio
import unittest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from modules.melodi_payment.models.payment_model import PaymentModel, PaymentProviderModel
from modules.melodi_payment.services.gateway_registry import BasePaymentGateway
from modules.melodi_payment.services.payment_service import (
    DEFAULT_PROVIDERS,
    PaymentError,
    PaymentService,
)


class _DummyGateway(BasePaymentGateway):
    provider_code = "MOBILE_MONEY"

    async def initiate_checkout(self, payment, provider_config):
        return {
            "checkout_url": f"https://pay.example.test/checkout/{payment['id']}",
            "external_reference": f"gw_ref_{payment['id']}",
        }

    async def verify_webhook(self, headers, raw_body, provider_config):
        return headers.get("X-Signature") == "valid-sig"

    async def parse_webhook(self, payload, provider_config):
        return {
            "event": payload.get("event"),
            "payment_id": payload.get("payment_id"),
            "external_reference": payload.get("external_reference"),
            "fee_amount": payload.get("fee_amount"),
            "failure_code": payload.get("failure_code"),
            "failure_reason": payload.get("failure_reason"),
        }


class TestMelodiPaymentAdvanced(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.mock_module = MagicMock()
        self.mock_module.dirname = "melodi_payment"
        self.mock_module.notify_event_listener = AsyncMock()
        self.mock_module.app = MagicMock()
        self.mock_module.app.event_bus = MagicMock()
        self.mock_module.app.event_bus.publish = AsyncMock()
        self.svc = PaymentService(self.mock_module)

    def tearDown(self):
        self.loop.close()

    def test_melodi_payment_is_neutral_with_no_hardcoded_default_providers(self):
        self.assertEqual(DEFAULT_PROVIDERS, [])

    def test_create_payment_idempotency_returns_existing_without_duplicate(self):
        async def run():
            existing = PaymentModel(
                id="pay_existing",
                payment_number="PAY-2026-00001",
                idempotency_key="idem-123",
                direction="inbound",
                status="pending",
                provider_code="MOBILE_MONEY",
                amount=Decimal("25000.00"),
                fee_amount=Decimal("500.00"),
                refunded_amount=Decimal("0.00"),
                currency_code="XAF",
                payer_name="Alice",
                source_module="melodi_hub",
            )
            self.svc.repo.get_payment_by_idempotency_key = AsyncMock(return_value=existing)
            self.svc.repo.create_payment = AsyncMock()

            res = await self.svc.create_payment(
                {
                    "idempotency_key": "idem-123",
                    "payer_name": "Alice",
                    "amount": 25000,
                    "provider_code": "MOBILE_MONEY",
                }
            )
            self.assertEqual(res["id"], "pay_existing")
            self.assertEqual(res["settled_amount"], 24500.0)
            self.svc.repo.create_payment.assert_not_awaited()

        self.loop.run_until_complete(run())

    def test_fail_payment_transitions_and_emits_event(self):
        async def run():
            pay = PaymentModel(
                id="pay_1",
                payment_number="PAY-2026-00002",
                direction="inbound",
                status="pending",
                provider_code="MOBILE_MONEY",
                amount=Decimal("10000.00"),
                fee_amount=Decimal("0.00"),
                refunded_amount=Decimal("0.00"),
                currency_code="XAF",
                payer_name="Bob",
                source_module="melodi_hub",
            )
            failed_pay = PaymentModel(
                id="pay_1",
                payment_number="PAY-2026-00002",
                direction="inbound",
                status="failed",
                provider_code="MOBILE_MONEY",
                amount=Decimal("10000.00"),
                fee_amount=Decimal("0.00"),
                refunded_amount=Decimal("0.00"),
                currency_code="XAF",
                payer_name="Bob",
                failure_code="INSUFFICIENT_FUNDS",
                failure_reason="Solde MoMo insuffisant",
                source_module="melodi_hub",
            )
            self.svc.repo.get_payment = AsyncMock(return_value=pay)
            self.svc.repo.update_payment = AsyncMock(return_value=failed_pay)

            res = await self.svc.fail_payment(
                "pay_1", failure_code="INSUFFICIENT_FUNDS", failure_reason="Solde MoMo insuffisant"
            )
            self.assertEqual(res["status"], "failed")
            self.assertEqual(res["failure_code"], "INSUFFICIENT_FUNDS")
            self.mock_module.app.event_bus.publish.assert_awaited()

        self.loop.run_until_complete(run())

    def test_gateway_checkout_and_signed_webhook_completion(self):
        async def run():
            self.svc.register_gateway("MOBILE_MONEY", _DummyGateway())
            pay = PaymentModel(
                id="pay_gw_1",
                payment_number="PAY-2026-00003",
                direction="inbound",
                status="pending",
                provider_code="MOBILE_MONEY",
                amount=Decimal("50000.00"),
                fee_amount=Decimal("0.00"),
                refunded_amount=Decimal("0.00"),
                currency_code="XAF",
                payer_name="Claire",
                source_module="melodi_hub",
            )
            updated_checkout = PaymentModel(
                id="pay_gw_1",
                payment_number="PAY-2026-00003",
                direction="inbound",
                status="pending",
                provider_code="MOBILE_MONEY",
                checkout_url="https://pay.example.test/checkout/pay_gw_1",
                external_reference="gw_ref_pay_gw_1",
                amount=Decimal("50000.00"),
                fee_amount=Decimal("0.00"),
                refunded_amount=Decimal("0.00"),
                currency_code="XAF",
                payer_name="Claire",
                source_module="melodi_hub",
            )
            completed_pay = PaymentModel(
                id="pay_gw_1",
                payment_number="PAY-2026-00003",
                direction="inbound",
                status="completed",
                provider_code="MOBILE_MONEY",
                external_reference="gw_ref_pay_gw_1",
                amount=Decimal("50000.00"),
                fee_amount=Decimal("750.00"),
                refunded_amount=Decimal("0.00"),
                currency_code="XAF",
                payer_name="Claire",
                source_module="melodi_hub",
            )
            prov = PaymentProviderModel(id=1, code="MOBILE_MONEY", name="MoMo", provider_type="gateway", is_active=True)

            self.svc.repo.get_provider_by_code = AsyncMock(return_value=prov)
            self.svc.repo.get_payment = AsyncMock(return_value=pay)
            self.svc.repo.update_payment = AsyncMock(return_value=updated_checkout)

            co = await self.svc.initiate_checkout("pay_gw_1")
            self.assertEqual(co["checkout_url"], "https://pay.example.test/checkout/pay_gw_1")

            # Invalid signature must raise 401
            with self.assertRaises(PaymentError) as ctx:
                await self.svc.handle_webhook(
                    "MOBILE_MONEY",
                    headers={"X-Signature": "bad"},
                    raw_body=b"{}",
                    payload={"event": "completed", "payment_id": "pay_gw_1"},
                )
            self.assertEqual(ctx.exception.status_code, 401)

            # Valid signature completes payment with fee_amount
            self.svc.repo.update_payment = AsyncMock(return_value=completed_pay)
            wh = await self.svc.handle_webhook(
                "MOBILE_MONEY",
                headers={"X-Signature": "valid-sig"},
                raw_body=b"{}",
                payload={"event": "completed", "payment_id": "pay_gw_1", "fee_amount": 750},
            )
            self.assertEqual(wh["status"], "completed")
            self.assertEqual(wh["fee_amount"], 750.0)
            self.assertEqual(wh["settled_amount"], 49250.0)

        self.loop.run_until_complete(run())

    def test_items_ttc_sender_recipient_and_csv_export(self):
        async def run():
            import json
            pay_obj = PaymentModel(
                id="pay_items_1",
                payment_number="PAY-2026-00050",
                direction="inbound",
                status="completed",
                provider_code="MOBILE_MONEY",
                external_reference="MOMO-555",
                amount=Decimal("35000.00"),
                fee_amount=Decimal("525.00"),
                refunded_amount=Decimal("0.00"),
                currency_code="XAF",
                payer_name="Alice",
                sender_name="Alice",
                recipient_name="MELODI Hub",
                items_json=json.dumps([
                    {"name": "Abonnement Suite École Pro", "quantity": 1, "unit_price": 35000.0, "total_ttc": 35000.0}
                ]),
                source_module="melodi_hub",
                source_entity_type="subscription",
            )
            d = pay_obj.to_dict()
            self.assertEqual(d["sender_name"], "Alice")
            self.assertEqual(d["recipient_name"], "MELODI Hub")
            self.assertEqual(d["items_count"], 1)
            self.assertEqual(d["items"][0]["total_ttc"], 35000.0)

            self.svc.repo.list_payments = AsyncMock(return_value=([pay_obj], 1))
            csv_text = await self.svc.export_payments_csv(
                direction="inbound",
                currency_code="XAF",
                source_module="melodi_hub",
                date_from="2026-01-01",
                date_to="2026-12-31",
                amount_min="10000",
                amount_max="50000",
            )
            self.assertIn("PAY-2026-00050", csv_text)
            self.assertIn("Encaissement", csv_text)
            self.assertIn("Alice", csv_text)
            self.assertIn("MELODI Hub", csv_text)
            self.assertIn("Abonnement Suite École Pro", csv_text)

        self.loop.run_until_complete(run())


if __name__ == "__main__":
    unittest.main()
