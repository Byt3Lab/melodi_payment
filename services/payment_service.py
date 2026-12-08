from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from modules.melodi_payment.config import PaymentConfig
from modules.melodi_payment.repositories.payment_repository import PaymentRepository


DEFAULT_PROVIDERS: list[dict[str, str]] = [
    {"code": "CASH", "name": "Espèces", "provider_type": "manual"},
    {"code": "MOBILE_MONEY", "name": "Mobile Money (OM / MoMo)", "provider_type": "gateway"},
    {"code": "BANK_TRANSFER", "name": "Virement Bancaire", "provider_type": "manual"},
    {"code": "CARD", "name": "Carte Bancaire", "provider_type": "gateway"},
    {"code": "CHECK", "name": "Chèque", "provider_type": "manual"},
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class PaymentError(Exception):
    status_code = 400
    code = "PAYMENT_ERROR"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None, details: dict | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.details = details or {}


class PaymentValidationError(PaymentError):
    status_code = 400
    code = "VALIDATION_FAILED"


class PaymentNotFoundError(PaymentError):
    status_code = 404
    code = "NOT_FOUND"


class PaymentStateError(PaymentError):
    status_code = 409
    code = "INVALID_STATE_TRANSITION"


class PaymentVetoError(PaymentError):
    status_code = 409
    code = "DELETE_RESTRICTED"


class PaymentService:
    def __init__(self, module: Any) -> None:
        self.module = module
        self.repo = PaymentRepository(module)

    async def _emit_event(self, event_name: str, payload: dict[str, Any]) -> None:
        try:
            await self.module.notify_event_listener(event_name, payload)
        except Exception:
            pass
        event_bus = getattr(getattr(self.module, "app", None), "event_bus", None)
        if event_bus and hasattr(event_bus, "publish"):
            try:
                await event_bus.publish(self.module.dirname, event_name, payload)
            except Exception:
                pass

    async def _run_before_delete(self, entity: Any, payment_id: str, session: Any) -> None:
        payload = {
            "entity": entity,
            "entity_id": payment_id,
            "session": session,
            "allowed": True,
            "reason": None,
        }
        result = await self.module.execute_filter("payment.before_delete", payload)
        if isinstance(result, dict) and result.get("allowed", True) is False:
            raise PaymentVetoError(
                result.get("reason")
                or "Suppression refusée : ce paiement est référencé par un autre module."
            )

    def _dec(self, value: Any, default: str = "0") -> Decimal:
        try:
            return Decimal(str(default if value in (None, "") else value))
        except (InvalidOperation, TypeError, ValueError):
            raise PaymentValidationError(f"Montant invalide : {value}")

    async def _generate_number(self) -> str:
        prefix = f"PAY-{_utcnow().year}-"
        count = await self.repo.count_by_prefix(prefix)
        return f"{prefix}{count + 1:05d}"

    async def get_stats(self, *, source_module: str | None = None) -> dict[str, Any]:
        return await self.repo.get_stats(source_module=source_module)

    async def list_providers(self, *, active_only: bool = False) -> list[dict[str, Any]]:
        return [p.to_dict() for p in await self.repo.list_providers(active_only=active_only)]

    async def list_payments(self, **kwargs: Any) -> dict[str, Any]:
        items, total = await self.repo.list_payments(**kwargs)
        return {"items": [p.to_dict() for p in items], "total": total}

    async def get_payment(self, payment_id: str) -> dict[str, Any]:
        pid = str(payment_id or "").strip()
        if not pid:
            raise PaymentValidationError("payment_id requis.")
        obj = await self.repo.get_payment(pid)
        if not obj:
            raise PaymentNotFoundError(f"Paiement introuvable : {pid}")
        return obj.to_dict(include_refunds=True)

    async def create_payment(self, payload: dict[str, Any], *, created_by: str | None = None) -> dict[str, Any]:
        direction = str(payload.get("direction") or "inbound").strip().lower()
        if direction not in PaymentConfig.VALID_DIRECTIONS:
            raise PaymentValidationError(f"direction invalide ({PaymentConfig.VALID_DIRECTIONS}).")

        payer_name = str(payload.get("payer_name") or "").strip()
        if not payer_name:
            raise PaymentValidationError("payer_name est requis.")

        amount = self._dec(payload.get("amount"), "0").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if amount <= 0:
            raise PaymentValidationError("amount doit être strictement supérieur à 0.")

        auto_complete = bool(payload.get("auto_complete", False))
        status = "completed" if auto_complete else "pending"
        metadata = payload.get("metadata")

        data = {
            "id": f"pay_{uuid.uuid4().hex[:12]}",
            "payment_number": str(payload.get("payment_number") or "").strip().upper() or await self._generate_number(),
            "direction": direction,
            "status": status,
            "provider_code": str(payload.get("provider_code") or "CASH").strip().upper(),
            "external_reference": str(payload.get("external_reference") or "").strip() or None,
            "amount": amount,
            "refunded_amount": Decimal("0.00"),
            "currency_code": str(payload.get("currency_code") or PaymentConfig.DEFAULT_CURRENCY).strip().upper(),
            "payer_name": payer_name,
            "payer_email": str(payload.get("payer_email") or "").strip().lower() or None,
            "contact_id": str(payload.get("contact_id") or "").strip() or None,
            "invoice_id": str(payload.get("invoice_id") or "").strip() or None,
            "branch_id": str(payload.get("branch_id") or "").strip() or None,
            "paid_at": _utcnow() if auto_complete else None,
            "notes": str(payload.get("notes") or "").strip() or None,
            "source_module": str(payload.get("source_module") or PaymentConfig.DEFAULT_SOURCE_MODULE).strip(),
            "source_entity_type": str(payload.get("source_entity_type") or "").strip() or None,
            "source_entity_id": str(payload.get("source_entity_id") or "").strip() or None,
            "source_reference": str(payload.get("source_reference") or "").strip() or None,
            "source_url": str(payload.get("source_url") or "").strip() or None,
            "metadata_json": json.dumps(metadata, ensure_ascii=False) if isinstance(metadata, (dict, list)) else None,
            "created_by": str(created_by).strip() if created_by else None,
        }

        created = await self.repo.create_payment(data)
        result = created.to_dict(include_refunds=True)
        await self._emit_event("payment.created", result)
        if auto_complete:
            await self._emit_event("payment.completed", result)
        return result

    async def complete_payment(self, payment_id: str, *, external_reference: str | None = None) -> dict[str, Any]:
        pay = await self.repo.get_payment(str(payment_id or "").strip())
        if not pay:
            raise PaymentNotFoundError(f"Paiement introuvable : {payment_id}")
        if pay.status != "pending":
            raise PaymentStateError(f"Seul un paiement en attente peut être validé (statut actuel : {pay.status}).")

        updates: dict[str, Any] = {"status": "completed", "paid_at": _utcnow()}
        if external_reference:
            updates["external_reference"] = external_reference.strip()
        updated = await self.repo.update_payment(pay.id, updates)
        result = updated.to_dict(include_refunds=True)
        await self._emit_event("payment.completed", result)
        return result

    async def refund_payment(
        self,
        payment_id: str,
        amount: float | str | Decimal,
        *,
        reason: str | None = None,
        source_module: str | None = None,
    ) -> dict[str, Any]:
        pid = str(payment_id or "").strip()
        ref_amt = self._dec(amount, "0").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if ref_amt <= 0:
            raise PaymentValidationError("Le montant du remboursement doit être > 0.")

        async with self.module.app.db.get_session() as session:
            async with session.begin():
                pay = await self.repo.get_payment(pid, session=session)
                if not pay:
                    raise PaymentNotFoundError(f"Paiement introuvable : {pid}")
                if pay.status not in ("completed", "partially_refunded"):
                    raise PaymentStateError(f"Impossible de rembourser un paiement en statut '{pay.status}'.")

                available = (Decimal(str(pay.amount)) - Decimal(str(pay.refunded_amount))).quantize(Decimal("0.01"))
                if ref_amt > available:
                    raise PaymentValidationError(f"Remboursement ({ref_amt}) supérieur au solde remboursable ({available}).")

                new_refunded = (Decimal(str(pay.refunded_amount)) + ref_amt).quantize(Decimal("0.01"))
                new_status = "refunded" if new_refunded == Decimal(str(pay.amount)) else "partially_refunded"

                await self.repo.create_refund(
                    {
                        "id": f"ref_{uuid.uuid4().hex[:12]}",
                        "payment_id": pay.id,
                        "amount": ref_amt,
                        "reason": str(reason or "").strip() or None,
                        "status": "completed",
                        "source_module": str(source_module or PaymentConfig.DEFAULT_SOURCE_MODULE).strip(),
                    },
                    session=session,
                )
                updated = await self.repo.update_payment(
                    pay.id,
                    {"refunded_amount": new_refunded, "status": new_status},
                    session=session,
                )
                result = updated.to_dict(include_refunds=True)

        await self._emit_event("payment.refunded", result)
        return result

    async def cancel_payment(self, payment_id: str) -> dict[str, Any]:
        pay = await self.repo.get_payment(str(payment_id or "").strip())
        if not pay:
            raise PaymentNotFoundError(f"Paiement introuvable : {payment_id}")
        if pay.status != "pending":
            raise PaymentStateError("Seul un paiement en attente peut être annulé.")
        updated = await self.repo.update_payment(pay.id, {"status": "cancelled"})
        result = updated.to_dict()
        await self._emit_event("payment.cancelled", result)
        return result

    async def delete_payment(self, payment_id: str) -> dict[str, Any]:
        pid = str(payment_id or "").strip()
        async with self.module.app.db.get_session() as session:
            async with session.begin():
                entity = await self.repo.get_payment(pid, session=session)
                if not entity:
                    raise PaymentNotFoundError(f"Paiement introuvable : {pid}")
                if entity.status not in ("pending", "failed", "cancelled"):
                    raise PaymentStateError("Impossible de supprimer un paiement déjà validé ou remboursé.")
                await self._run_before_delete(entity, pid, session)
                await self.repo.delete_payment(pid, session=session)
        await self._emit_event("payment.deleted", {"id": pid})
        return {"id": pid, "deleted": True}

    async def seed_defaults(self) -> dict[str, int]:
        created = {"providers": 0}
        for item in DEFAULT_PROVIDERS:
            if not await self.repo.get_provider_by_code(item["code"]):
                await self.repo.create_provider(
                    {**item, "is_active": True, "source_module": PaymentConfig.DEFAULT_SOURCE_MODULE}
                )
                created["providers"] += 1
        return created
