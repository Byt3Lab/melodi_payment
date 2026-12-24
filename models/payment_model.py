"""
modules/melodi_payment/models/payment_model.py
==============================================
Modèles autonomes de paiements, remboursements et fournisseurs de paiement.
- Zéro FK SQL physique inter-modules (`contact_id`, `invoice_id`, `branch_id`, `created_by` sont logiques).
- Traçabilité d'origine complète (`source_module`, `source_entity_type`, `source_entity_id`, `source_reference`, `source_url`, `metadata_json`).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, UniqueConstraint
from core.orm.model import (
    BaseModel,
    Boolean,
    DateTime,
    Integer,
    Mapped,
    String,
    Text,
    mapped_column,
    relationship,
)
from modules.melodi_payment.config import PaymentConfig, PaymentTables


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _loads_json(raw: str | None, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


class PaymentProviderModel(BaseModel):
    """Moyen / Fournisseur de paiement (Espèces, Mobile Money, Virement, Carte, Stripe, etc.)."""

    __tablename__ = PaymentTables.PROVIDERS
    __table_args__ = (
        UniqueConstraint("code", name=f"uq_{PaymentTables.PROVIDERS}_code"),
        Index(f"ix_{PaymentTables.PROVIDERS}_active", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(24), default="manual", nullable=False)  # manual | gateway
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_module: Mapped[str] = mapped_column(
        String(80), default=PaymentConfig.DEFAULT_SOURCE_MODULE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "provider_type": self.provider_type,
            "is_active": bool(self.is_active),
            "config": _loads_json(self.config_json, {}),
            "source_module": self.source_module,
        }


class PaymentModel(BaseModel):
    """Transaction de paiement entrante ou sortante."""

    __tablename__ = PaymentTables.PAYMENTS
    __table_args__ = (
        UniqueConstraint("payment_number", name=f"uq_{PaymentTables.PAYMENTS}_number"),
        UniqueConstraint("idempotency_key", name=f"uq_{PaymentTables.PAYMENTS}_idempotency"),
        CheckConstraint("amount > 0", name=f"ck_{PaymentTables.PAYMENTS}_amount_pos"),
        CheckConstraint("refunded_amount >= 0", name=f"ck_{PaymentTables.PAYMENTS}_refunded_non_neg"),
        Index(f"ix_{PaymentTables.PAYMENTS}_status_dir", "status", "direction"),
        Index(f"ix_{PaymentTables.PAYMENTS}_invoice_id", "invoice_id"),
        Index(f"ix_{PaymentTables.PAYMENTS}_contact_id", "contact_id"),
        Index(f"ix_{PaymentTables.PAYMENTS}_source_module", "source_module"),
        Index(
            f"ix_{PaymentTables.PAYMENTS}_source_entity",
            "source_module",
            "source_entity_type",
            "source_entity_id",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    payment_number: Mapped[str] = mapped_column(String(60), nullable=False)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    direction: Mapped[str] = mapped_column(String(16), default="inbound", nullable=False)  # inbound | outbound
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    provider_code: Mapped[str] = mapped_column(String(40), default="CASH", nullable=False)
    external_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    checkout_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    fee_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0.00"), nullable=False)
    refunded_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0.00"), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), default=PaymentConfig.DEFAULT_CURRENCY, nullable=False)

    # Snapshot payeur autonome + expéditeur / destinataire + identifiants logiques optionnels inter-modules
    payer_name: Mapped[str] = mapped_column(String(180), nullable=False)
    payer_email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    sender_name: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    sender_email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    recipient_name: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    recipient_email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    items_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contact_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    invoice_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    branch_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    failed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    failure_code: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Traçabilité d'origine inter-modules
    source_module: Mapped[str] = mapped_column(
        String(80), default=PaymentConfig.DEFAULT_SOURCE_MODULE, nullable=False
    )
    source_entity_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    source_entity_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    source_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    refunds: Mapped[List["RefundModel"]] = relationship(
        "RefundModel",
        primaryjoin="PaymentModel.id == foreign(RefundModel.payment_id)",
        back_populates="payment",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self, include_refunds: bool = False) -> dict[str, Any]:
        fee = Decimal(str(self.fee_amount or 0))
        net = Decimal(str(self.amount)) - Decimal(str(self.refunded_amount))
        settled = net - fee
        resolved_sender = self.sender_name or (self.payer_name if self.direction == "inbound" else "Organisation")
        resolved_recipient = self.recipient_name or ("Organisation" if self.direction == "inbound" else self.payer_name)
        items = _loads_json(self.items_json, [])
        if not isinstance(items, list):
            items = []
        data = {
            "id": self.id,
            "payment_number": self.payment_number,
            "idempotency_key": self.idempotency_key,
            "direction": self.direction,
            "status": self.status,
            "provider_code": self.provider_code,
            "external_reference": self.external_reference,
            "checkout_url": self.checkout_url,
            "amount": float(self.amount),
            "fee_amount": float(fee),
            "refunded_amount": float(self.refunded_amount),
            "net_amount": float(net),
            "settled_amount": float(settled),
            "currency_code": self.currency_code,
            "payer_name": self.payer_name,
            "payer_email": self.payer_email,
            "sender_name": resolved_sender,
            "sender_email": self.sender_email or (self.payer_email if self.direction == "inbound" else None),
            "recipient_name": resolved_recipient,
            "recipient_email": self.recipient_email or (self.payer_email if self.direction == "outbound" else None),
            "items": items,
            "items_count": len(items),
            "contact_id": self.contact_id,
            "invoice_id": self.invoice_id,
            "branch_id": self.branch_id,
            "paid_at": self.paid_at.isoformat() if self.paid_at else None,
            "failed_at": self.failed_at.isoformat() if self.failed_at else None,
            "failure_code": self.failure_code,
            "failure_reason": self.failure_reason,
            "notes": self.notes,
            "source_module": self.source_module,
            "source_entity_type": self.source_entity_type,
            "source_entity_id": self.source_entity_id,
            "source_reference": self.source_reference,
            "source_url": self.source_url,
            "metadata": _loads_json(self.metadata_json, {}),
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_refunds:
            data["refunds"] = [r.to_dict() for r in (self.refunds or [])]
        return data


class RefundModel(BaseModel):
    """Remboursement partiel ou total rattaché à un paiement."""

    __tablename__ = PaymentTables.REFUNDS
    __table_args__ = (
        CheckConstraint("amount > 0", name=f"ck_{PaymentTables.REFUNDS}_amount_pos"),
        Index(f"ix_{PaymentTables.REFUNDS}_payment_id", "payment_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    payment_id: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="completed", nullable=False)
    refunded_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    source_module: Mapped[str] = mapped_column(
        String(80), default=PaymentConfig.DEFAULT_SOURCE_MODULE, nullable=False
    )

    payment: Mapped["PaymentModel"] = relationship(
        "PaymentModel",
        primaryjoin="foreign(RefundModel.payment_id) == PaymentModel.id",
        back_populates="refunds",
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "payment_id": self.payment_id,
            "amount": float(self.amount),
            "reason": self.reason,
            "status": self.status,
            "refunded_at": self.refunded_at.isoformat() if self.refunded_at else None,
            "source_module": self.source_module,
        }
