from __future__ import annotations

from typing import Any, Optional, TypedDict


class CreatePaymentPayload(TypedDict, total=False):
    direction: str
    provider_code: str
    amount: float | str
    fee_amount: float | str
    currency_code: str
    idempotency_key: str
    checkout_url: str
    payer_name: str
    payer_email: str
    sender_name: str
    sender_email: str
    recipient_name: str
    recipient_email: str
    items: list[dict[str, Any]]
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
