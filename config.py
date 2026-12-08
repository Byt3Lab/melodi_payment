from __future__ import annotations

from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "melodi_payment"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)


class PaymentTables(BaseModuleTables):
    """Tables SQL dynamiquement préfixées pour melodi_payment."""

    PROVIDERS = f"{PREFIX_TABLE}providers"
    PAYMENTS = f"{PREFIX_TABLE}payments"
    REFUNDS = f"{PREFIX_TABLE}refunds"


class PaymentConfig:
    DEFAULT_LIMIT = 50
    MAX_LIMIT = 500
    DEFAULT_CURRENCY = "XAF"
    DEFAULT_SOURCE_MODULE = "melodi_payment"
    VALID_DIRECTIONS = ("inbound", "outbound")
    VALID_STATUSES = ("pending", "completed", "failed", "partially_refunded", "refunded", "cancelled")
