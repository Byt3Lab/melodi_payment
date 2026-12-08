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
    @require_permission("melodi_payment.payment:read")
    async def stats(request: Request, response: Response):
        try:
            q = PaymentAPIController._query(request)
            data = await PaymentAPIController._get_service(request).get_stats(
                source_module=q.get("source_module") or None
            )
            return response.render_json({"success": True, "data": data})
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
                search=q.get("search") or q.get("q") or None,
                status=q.get("status") or None,
                direction=q.get("direction") or None,
                provider_code=q.get("provider_code") or None,
                invoice_id=q.get("invoice_id") or None,
                contact_id=q.get("contact_id") or None,
                source_module=q.get("source_module") or None,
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
    async def complete_payment(request: Request, response: Response):
        try:
            body = await PaymentAPIController._read_json(request)
            q = PaymentAPIController._query(request)
            pid = body.get("payment_id") or body.get("id") or q.get("id")
            data = await PaymentAPIController._get_service(request).complete_payment(
                str(pid or ""), external_reference=body.get("external_reference")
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
