from __future__ import annotations

from typing import Any

from core.routing import Request, Response
from core.routing.decorator import require_permission
from modules.melodi_payment.config import PaymentConfig
from modules.melodi_payment.services import PaymentError, PaymentService


class PaymentAPIController:
    """Contrôleur API REST JSON autonome pour `melodi_payment`."""

    @staticmethod
    def _get_service(request: Request) -> PaymentService:
        module = getattr(request, "module", None) or request.app.module_manager.modules.get("melodi_payment")
        if module and getattr(module, "payment_service", None):
            return module.payment_service
        return PaymentService(module)

    @staticmethod
    async def _read_json(request: Request) -> dict[str, Any]:
        if hasattr(request, "get_json"):
            data = request.get_json()
            if hasattr(data, "__await__"):
                data = await data
            return data if isinstance(data, dict) else {}
        data = getattr(request, "json", None)
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _query(request: Request) -> dict[str, Any]:
        return getattr(request, "args", None) or getattr(request, "query", None) or {}

    @staticmethod
    def _parse_pagination(q: dict[str, Any]) -> tuple[int, int]:
        try:
            limit = int(q.get("limit", PaymentConfig.DEFAULT_LIMIT))
        except (TypeError, ValueError):
            limit = PaymentConfig.DEFAULT_LIMIT
        try:
            offset = int(q.get("offset", 0))
        except (TypeError, ValueError):
            offset = 0
        return limit, offset

    @staticmethod
    def _error_response(response: Response, exc: Exception):
        if isinstance(exc, PaymentError):
            return response.render_json(
                {"success": False, "error": {"code": exc.code, "message": exc.message, "details": exc.details}},
                status_code=exc.status_code,
            )
        return response.render_json(
            {"success": False, "error": {"code": "INTERNAL_ERROR", "message": str(exc)}},
            status_code=500,
        )

    @staticmethod
    def _extract_filters(q: dict[str, Any]) -> dict[str, Any]:
        return {
            "search": q.get("search") or q.get("q") or None,
            "status": q.get("status") or None,
            "direction": q.get("direction") or None,
            "provider_code": q.get("provider_code") or None,
            "currency_code": q.get("currency_code") or None,
            "invoice_id": q.get("invoice_id") or None,
            "contact_id": q.get("contact_id") or None,
            "source_module": q.get("source_module") or None,
            "reference": q.get("reference") or None,
            "date_from": q.get("date_from") or None,
            "date_to": q.get("date_to") or None,
            "amount_min": q.get("amount_min") or None,
            "amount_max": q.get("amount_max") or None,
        }

    @staticmethod
    @require_permission("melodi_payment.payment:read")
    async def stats(request: Request, response: Response):
        try:
            q = PaymentAPIController._query(request)
            data = await PaymentAPIController._get_service(request).get_stats(
                **PaymentAPIController._extract_filters(q)
            )
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:read")
    async def filter_options(request: Request, response: Response):
        try:
            data = await PaymentAPIController._get_service(request).get_filter_options()
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:read")
    async def export_csv(request: Request, response: Response):
        try:
            q = PaymentAPIController._query(request)
            csv_text = await PaymentAPIController._get_service(request).export_payments_csv(
                **PaymentAPIController._extract_filters(q)
            )
            return await response.make_response(
                csv_text,
                status=200,
                headers={
                    "Content-Type": "text/csv; charset=utf-8",
                    "Content-Disposition": 'attachment; filename="melodi_payments_export.csv"',
                },
            )
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:read")
    async def list_providers(request: Request, response: Response):
        try:
            items = await PaymentAPIController._get_service(request).list_providers()
            return response.render_json({"success": True, "data": items})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:read")
    async def list_payments(request: Request, response: Response):
        try:
            q = PaymentAPIController._query(request)
            limit, offset = PaymentAPIController._parse_pagination(q)
            res = await PaymentAPIController._get_service(request).list_payments(
                **PaymentAPIController._extract_filters(q),
                limit=limit,
                offset=offset,
            )
            return response.render_json(
                {"success": True, "data": res["items"], "meta": {"total": res["total"], "limit": limit, "offset": offset}}
            )
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:read")
    async def get_payment(request: Request, response: Response):
        try:
            pid = request.params.get("payment_id") or PaymentAPIController._query(request).get("id")
            data = await PaymentAPIController._get_service(request).get_payment(str(pid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:write")
    async def create_payment(request: Request, response: Response):
        try:
            body = await PaymentAPIController._read_json(request)
            user = getattr(request, "user", None)
            uid = getattr(user, "id", None) if user is not None and not isinstance(user, dict) else (user or {}).get("id")
            data = await PaymentAPIController._get_service(request).create_payment(
                body, created_by=str(uid) if uid else None
            )
            return response.render_json({"success": True, "data": data}, status_code=201)
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:write")
    async def upsert_provider(request: Request, response: Response):
        try:
            body = await PaymentAPIController._read_json(request)
            if request.params.get("code") and not body.get("code"):
                body["code"] = request.params.get("code")
            data = await PaymentAPIController._get_service(request).upsert_provider(body)
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:write")
    async def complete_payment(request: Request, response: Response):
        try:
            body = await PaymentAPIController._read_json(request)
            q = PaymentAPIController._query(request)
            pid = body.get("payment_id") or body.get("id") or q.get("id")
            data = await PaymentAPIController._get_service(request).complete_payment(
                str(pid or ""),
                external_reference=body.get("external_reference"),
                fee_amount=body.get("fee_amount"),
            )
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:write")
    async def fail_payment(request: Request, response: Response):
        try:
            body = await PaymentAPIController._read_json(request)
            q = PaymentAPIController._query(request)
            pid = body.get("payment_id") or body.get("id") or q.get("id")
            data = await PaymentAPIController._get_service(request).fail_payment(
                str(pid or ""),
                failure_code=body.get("failure_code"),
                failure_reason=body.get("failure_reason"),
            )
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:write")
    async def initiate_checkout(request: Request, response: Response):
        try:
            body = await PaymentAPIController._read_json(request)
            pid = body.get("payment_id") or body.get("id") or request.params.get("payment_id")
            data = await PaymentAPIController._get_service(request).initiate_checkout(str(pid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    async def handle_webhook(request: Request, response: Response):
        try:
            provider_code = str(request.params.get("provider_code") or "").strip().upper()
            body = await PaymentAPIController._read_json(request)
            raw_body = getattr(request, "data", None)
            if not isinstance(raw_body, (bytes, bytearray)):
                import json
                raw_body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers = dict(getattr(request, "headers", None) or {})
            data = await PaymentAPIController._get_service(request).handle_webhook(
                provider_code,
                headers=headers,
                raw_body=bytes(raw_body),
                payload=body,
            )
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:write")
    async def refund_payment(request: Request, response: Response):
        try:
            body = await PaymentAPIController._read_json(request)
            q = PaymentAPIController._query(request)
            pid = body.get("payment_id") or body.get("id") or q.get("id")
            data = await PaymentAPIController._get_service(request).refund_payment(
                str(pid or ""),
                body.get("amount", 0),
                reason=body.get("reason"),
                source_module=body.get("source_module"),
            )
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:write")
    async def cancel_payment(request: Request, response: Response):
        try:
            body = await PaymentAPIController._read_json(request)
            q = PaymentAPIController._query(request)
            pid = body.get("payment_id") or body.get("id") or q.get("id")
            data = await PaymentAPIController._get_service(request).cancel_payment(str(pid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:write")
    async def delete_payment(request: Request, response: Response):
        try:
            q = PaymentAPIController._query(request)
            pid = request.params.get("payment_id") or q.get("id")
            data = await PaymentAPIController._get_service(request).delete_payment(str(pid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_payment.payment:write")
    async def seed_defaults(request: Request, response: Response):
        try:
            data = await PaymentAPIController._get_service(request).seed_defaults()
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return PaymentAPIController._error_response(response, exc)
