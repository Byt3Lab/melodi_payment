from __future__ import annotations

from core.page_builder import Component, Page
from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.components import admin_layout


class PaymentWebController:
    """Contrôleur Web SPA pour MELODI Paiements (/admin/melodi_payment/). Zéro requête DB."""

    @staticmethod
    @require_permission("melodi_payment.payment:read")
    async def index(request: Request, response: Response):
        content = Component(module_name="melodi_payment", name="payment_shell")
        content.add_template("spa/payment_shell.html")
        page = Page("MELODI Paiements", admin_layout(content))
        return await response.render_page(page)
