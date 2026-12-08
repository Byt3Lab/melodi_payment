from __future__ import annotations

from typing import Any, Optional, TypedDict


class CreatePaymentPayload(TypedDict, total=False):
    direction: str
    provider_code: str
    amount: float | str
    currency_code: str
    payer_name: str
    payer_email: str
    contact_id: str
    invoice_id: str
    branch_id: str
    external_reference: str
    notes: str
    auto_complete: bool
    source_module: str
    source_entity_type: str
    source_entity_id: str
    source_reference: str
    source_url: str
    metadata: dict[str, Any]
