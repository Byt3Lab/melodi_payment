from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from modules.melodi_payment.config import PaymentConfig
from modules.melodi_payment.repositories.payment_repository import PaymentRepository
from modules.melodi_payment.services.gateway_registry import BasePaymentGateway, PaymentGatewayRegistry


# melodi_payment est un hub neutre : il n'impose aucun moyen de paiement par défaut.
# Chaque module spécialisé (melodi_treasury, melodi_wallet, melodi_payment_sandbox, passerelles PSP...)
# enregistre ses propres moyens via l'action `payment.providers.upsert`.
DEFAULT_PROVIDERS: list[dict[str, str]] = []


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
        self.gateway_registry = PaymentGatewayRegistry()

    def register_gateway(self, provider_code: str, gateway: BasePaymentGateway) -> None:
        self.gateway_registry.register(provider_code, gateway)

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

    def _parse_filter_kwargs(self, kwargs: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k in ("search", "status", "direction", "provider_code", "currency_code", "invoice_id", "contact_id", "source_module", "reference"):
            val = kwargs.get(k)
            if val is not None and str(val).strip() != "":
                out[k] = str(val).strip()

        for dk, end_of_day in (("date_from", False), ("date_to", True)):
            raw_d = kwargs.get(dk)
            if raw_d:
                if isinstance(raw_d, datetime):
                    out[dk] = raw_d.replace(tzinfo=None)
                else:
                    s = str(raw_d).strip()
                    try:
                        if len(s) == 10:
                            dt = datetime.fromisoformat(s)
                            out[dk] = dt.replace(hour=23, minute=59, second=59) if end_of_day else dt.replace(hour=0, minute=0, second=0)
                        else:
                            out[dk] = datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
                    except ValueError:
                        pass

        for ak in ("amount_min", "amount_max"):
            raw_a = kwargs.get(ak)
            if raw_a not in (None, ""):
                try:
                    out[ak] = Decimal(str(raw_a))
                except (InvalidOperation, TypeError, ValueError):
                    pass

        return out

    def _normalize_items(self, raw_items: Any) -> list[dict[str, Any]]:
        if isinstance(raw_items, str):
            try:
                raw_items = json.loads(raw_items)
            except Exception:
                raw_items = []
        if not isinstance(raw_items, list):
            return []
        normalized: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or item.get("label") or item.get("description") or "").strip()
            if not name:
                continue
            qty = float(item.get("quantity") or item.get("qty") or 1)
            unit_price = float(item.get("unit_price") or item.get("price") or 0)
            tax_rate = float(item.get("tax_rate") or 0)
            tax_amount = float(item.get("tax_amount") or 0)
            if "total_ttc" in item and item["total_ttc"] is not None:
                total_ttc = float(item["total_ttc"])
            elif "total" in item and item["total"] is not None:
                total_ttc = float(item["total"])
            else:
                subtotal = qty * unit_price
                total_ttc = round(subtotal + (tax_amount if tax_amount else subtotal * tax_rate / 100.0), 2)
            normalized.append(
                {
                    "name": name,
                    "quantity": qty,
                    "unit_price": round(unit_price, 2),
                    "tax_rate": round(tax_rate, 2),
                    "tax_amount": round(tax_amount, 2),
                    "total_ttc": round(total_ttc, 2),
                    "sku": str(item.get("sku") or item.get("code") or "").strip() or None,
                }
            )
        return normalized

    async def get_stats(self, **kwargs: Any) -> dict[str, Any]:
        return await self.repo.get_stats(**self._parse_filter_kwargs(kwargs))

    async def get_filter_options(self) -> dict[str, list[str]]:
        return await self.repo.get_filter_options()

    async def export_payments_csv(self, **kwargs: Any) -> str:
        import csv
        import io
        parsed = self._parse_filter_kwargs(kwargs)
        items, _ = await self.repo.list_payments(**parsed, limit=PaymentConfig.MAX_LIMIT, offset=0)
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=";")
        writer.writerow([
            "Numero", "Date", "Sens", "Expediteur", "Destinataire",
            "Moyen", "Module_Initiateur", "Reference_Externe", "Reference_Source",
            "Montant_TTC", "Frais", "Rembourse", "Net_Regle", "Devise", "Statut", "Articles_TTC",
        ])
        for obj in items:
            d = obj.to_dict(include_refunds=False)
            items_summary = " | ".join(
                f"{it['name']} (x{it['quantity']}: {it['total_ttc']} {d['currency_code']})"
                for it in (d.get("items") or [])
            )
            writer.writerow([
                d["payment_number"],
                d["created_at"] or "",
                "Encaissement" if d["direction"] == "inbound" else "Decaissement",
                d["sender_name"] or "",
                d["recipient_name"] or "",
                d["provider_code"],
                d["source_module"],
                d["external_reference"] or "",
                d["source_reference"] or "",
                d["amount"],
                d["fee_amount"],
                d["refunded_amount"],
                d["settled_amount"],
                d["currency_code"],
                d["status"],
                items_summary,
            ])
        return "\ufeff" + buf.getvalue()

    async def list_providers(self, *, active_only: bool = False) -> list[dict[str, Any]]:
        items = [p.to_dict() for p in await self.repo.list_providers(active_only=active_only)]
        registered = set(self.gateway_registry.list_codes())
        for item in items:
            item["has_gateway_adapter"] = item["code"] in registered
        return items

    async def upsert_provider(self, payload: dict[str, Any]) -> dict[str, Any]:
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        if not code or not name:
            raise PaymentValidationError("code et name sont requis pour un moyen de paiement.")
        provider_type = str(payload.get("provider_type") or "manual").strip().lower()
        if provider_type not in ("manual", "gateway", "wallet"):
            raise PaymentValidationError("provider_type doit être 'manual', 'gateway' ou 'wallet'.")
        is_active = bool(payload.get("is_active", True))
        cfg = payload.get("config")
        config_json = json.dumps(cfg, ensure_ascii=False) if isinstance(cfg, dict) else None

        existing = await self.repo.get_provider_by_code(code)
        if existing:
            updates: dict[str, Any] = {
                "name": name,
                "provider_type": provider_type,
                "is_active": is_active,
            }
            if payload.get("source_module"):
                updates["source_module"] = str(payload["source_module"]).strip()
            if config_json is not None:
                updates["config_json"] = config_json
            updated = await self.repo.update_provider(code, updates)
            return updated.to_dict() if updated else existing.to_dict()

        created = await self.repo.create_provider(
            {
                "code": code,
                "name": name,
                "provider_type": provider_type,
                "is_active": is_active,
                "config_json": config_json,
                "source_module": str(payload.get("source_module") or PaymentConfig.DEFAULT_SOURCE_MODULE).strip(),
            }
        )
        return created.to_dict()

    async def list_payments(self, **kwargs: Any) -> dict[str, Any]:
        parsed = self._parse_filter_kwargs(kwargs)
        items, total = await self.repo.list_payments(
            **parsed,
            limit=kwargs.get("limit"),
            offset=kwargs.get("offset"),
        )
        return {"items": [p.to_dict(include_refunds=True) for p in items], "total": total}

    async def get_payment(self, payment_id: str) -> dict[str, Any]:
        pid = str(payment_id or "").strip()
        if not pid:
            raise PaymentValidationError("payment_id requis.")
        obj = await self.repo.get_payment(pid)
        if not obj:
            raise PaymentNotFoundError(f"Paiement introuvable : {pid}")
        return obj.to_dict(include_refunds=True)

    async def create_payment(self, payload: dict[str, Any], *, created_by: str | None = None) -> dict[str, Any]:
        idempotency_key = str(payload.get("idempotency_key") or "").strip() or None
        if idempotency_key:
            existing = await self.repo.get_payment_by_idempotency_key(idempotency_key)
            if existing:
                return existing.to_dict(include_refunds=True)

        direction = str(payload.get("direction") or "inbound").strip().lower()
        if direction not in PaymentConfig.VALID_DIRECTIONS:
            raise PaymentValidationError(f"direction invalide ({PaymentConfig.VALID_DIRECTIONS}).")

        payer_name = str(payload.get("payer_name") or "").strip()
        if not payer_name:
            raise PaymentValidationError("payer_name est requis.")

        amount = self._dec(payload.get("amount"), "0").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if amount <= 0:
            raise PaymentValidationError("amount doit être strictement supérieur à 0.")

        fee_amount = self._dec(payload.get("fee_amount"), "0").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if fee_amount < 0:
            raise PaymentValidationError("fee_amount ne peut pas être négatif.")

        auto_complete = bool(payload.get("auto_complete", False))
        status = "completed" if auto_complete else "pending"
        metadata = payload.get("metadata")

        items_norm = self._normalize_items(payload.get("items"))
        sender_name = str(payload.get("sender_name") or "").strip() or (
            payer_name if direction == "inbound" else None
        )
        recipient_name = str(payload.get("recipient_name") or "").strip() or (
            payer_name if direction == "outbound" else None
        )

        data = {
            "id": f"pay_{uuid.uuid4().hex[:12]}",
            "payment_number": str(payload.get("payment_number") or "").strip().upper() or await self._generate_number(),
            "idempotency_key": idempotency_key,
            "direction": direction,
            "status": status,
            "provider_code": str(payload.get("provider_code") or "CASH").strip().upper(),
            "external_reference": str(payload.get("external_reference") or "").strip() or None,
            "checkout_url": str(payload.get("checkout_url") or "").strip() or None,
            "amount": amount,
            "fee_amount": fee_amount,
            "refunded_amount": Decimal("0.00"),
            "currency_code": str(payload.get("currency_code") or PaymentConfig.DEFAULT_CURRENCY).strip().upper(),
            "payer_name": payer_name,
            "payer_email": str(payload.get("payer_email") or "").strip().lower() or None,
            "sender_name": sender_name,
            "sender_email": str(payload.get("sender_email") or "").strip().lower() or None,
            "recipient_name": recipient_name,
            "recipient_email": str(payload.get("recipient_email") or "").strip().lower() or None,
            "items_json": json.dumps(items_norm, ensure_ascii=False) if items_norm else None,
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

    async def complete_payment(
        self,
        payment_id: str,
        *,
        external_reference: str | None = None,
        fee_amount: float | str | Decimal | None = None,
    ) -> dict[str, Any]:
        pay = await self.repo.get_payment(str(payment_id or "").strip())
        if not pay:
            raise PaymentNotFoundError(f"Paiement introuvable : {payment_id}")
        if pay.status != "pending":
            raise PaymentStateError(f"Seul un paiement en attente peut être validé (statut actuel : {pay.status}).")

        updates: dict[str, Any] = {"status": "completed", "paid_at": _utcnow()}
        if external_reference:
            updates["external_reference"] = external_reference.strip()
        if fee_amount is not None:
            fee_dec = self._dec(fee_amount, "0").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if fee_dec < 0:
                raise PaymentValidationError("fee_amount ne peut pas être négatif.")
            updates["fee_amount"] = fee_dec
        updated = await self.repo.update_payment(pay.id, updates)
        result = updated.to_dict(include_refunds=True)
        await self._emit_event("payment.completed", result)
        return result

    async def fail_payment(
        self,
        payment_id: str,
        *,
        failure_code: str | None = None,
        failure_reason: str | None = None,
    ) -> dict[str, Any]:
        pay = await self.repo.get_payment(str(payment_id or "").strip())
        if not pay:
            raise PaymentNotFoundError(f"Paiement introuvable : {payment_id}")
        if pay.status != "pending":
            raise PaymentStateError(f"Seul un paiement en attente peut être marqué échoué (statut actuel : {pay.status}).")
        updates: dict[str, Any] = {
            "status": "failed",
            "failed_at": _utcnow(),
            "failure_code": str(failure_code or "").strip() or None,
            "failure_reason": str(failure_reason or "").strip() or None,
        }
        updated = await self.repo.update_payment(pay.id, updates)
        result = updated.to_dict(include_refunds=True)
        await self._emit_event("payment.failed", result)
        return result

    async def initiate_checkout(self, payment_id: str) -> dict[str, Any]:
        pay = await self.repo.get_payment(str(payment_id or "").strip())
        if not pay:
            raise PaymentNotFoundError(f"Paiement introuvable : {payment_id}")
        if pay.status != "pending":
            raise PaymentStateError(f"Checkout impossible pour un paiement en statut '{pay.status}'.")

        gateway = self.gateway_registry.get(pay.provider_code)
        if not gateway:
            raise PaymentValidationError(
                f"Aucun adaptateur de passerelle en ligne enregistré pour '{pay.provider_code}'.",
                code="GATEWAY_NOT_REGISTERED",
            )
        prov = await self.repo.get_provider_by_code(pay.provider_code)
        prov_cfg = prov.to_dict().get("config", {}) if prov else {}
        res = await gateway.initiate_checkout(pay.to_dict(), prov_cfg)

        updates: dict[str, Any] = {}
        if res.get("checkout_url"):
            updates["checkout_url"] = str(res["checkout_url"]).strip()
        if res.get("external_reference"):
            updates["external_reference"] = str(res["external_reference"]).strip()
        if updates:
            pay = await self.repo.update_payment(pay.id, updates) or pay
        return pay.to_dict(include_refunds=True)

    async def handle_webhook(
        self,
        provider_code: str,
        *,
        headers: dict[str, str],
        raw_body: bytes,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        code = str(provider_code or "").strip().upper()
        gateway = self.gateway_registry.get(code)
        if not gateway:
            raise PaymentNotFoundError(f"Passerelle webhook inconnue : {code}")

        prov = await self.repo.get_provider_by_code(code)
        prov_cfg = prov.to_dict().get("config", {}) if prov else {}
        is_valid = await gateway.verify_webhook(headers, raw_body, prov_cfg)
        if not is_valid:
            raise PaymentError("Signature webhook invalide.", code="INVALID_WEBHOOK_SIGNATURE", status_code=401)

        parsed = await gateway.parse_webhook(payload, prov_cfg)
        event_type = str(parsed.get("event") or "").strip().lower()
        pid = str(parsed.get("payment_id") or "").strip()
        ext_ref = str(parsed.get("external_reference") or "").strip()

        pay = await self.repo.get_payment(pid) if pid else None
        if not pay and ext_ref:
            pay = await self.repo.get_payment_by_external_reference(ext_ref)
        if not pay:
            raise PaymentNotFoundError(f"Paiement cible introuvable pour le webhook ({pid or ext_ref}).")

        if event_type == "completed":
            if pay.status == "completed":
                return pay.to_dict(include_refunds=True)
            return await self.complete_payment(
                pay.id,
                external_reference=ext_ref or pay.external_reference,
                fee_amount=parsed.get("fee_amount"),
            )
        if event_type == "failed":
            if pay.status == "failed":
                return pay.to_dict(include_refunds=True)
            return await self.fail_payment(
                pay.id,
                failure_code=parsed.get("failure_code"),
                failure_reason=parsed.get("failure_reason"),
            )
        if event_type == "refunded":
            amt = parsed.get("amount") or pay.amount
            return await self.refund_payment(pay.id, amt, reason=parsed.get("reason") or "Webhook refund")
        return pay.to_dict(include_refunds=True)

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
