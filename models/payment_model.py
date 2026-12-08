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
    direction: Mapped[str] = mapped_column(String(16), default="inbound", nullable=False)  # inbound | outbound
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    provider_code: Mapped[str] = mapped_column(String(40), default="CASH", nullable=False)
    external_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    refunded_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0.00"), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), default=PaymentConfig.DEFAULT_CURRENCY, nullable=False)

    # Snapshot payeur autonome + identifiants logiques optionnels inter-modules
    payer_name: Mapped[str] = mapped_column(String(180), nullable=False)
    payer_email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    contact_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    invoice_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    branch_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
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
        "RefundModel", back_populates="payment", cascade="all, delete-orphan", lazy="selectin"
    )

    def to_dict(self, include_refunds: bool = False) -> dict[str, Any]:
        net = Decimal(str(self.amount)) - Decimal(str(self.refunded_amount))
        data = {
            "id": self.id,
            "payment_number": self.payment_number,
            "direction": self.direction,
            "status": self.status,
            "provider_code": self.provider_code,
            "external_reference": self.external_reference,
            "amount": float(self.amount),
            "refunded_amount": float(self.refunded_amount),
            "net_amount": float(net),
            "currency_code": self.currency_code,
            "payer_name": self.payer_name,
            "payer_email": self.payer_email,
            "contact_id": self.contact_id,
            "invoice_id": self.invoice_id,
            "branch_id": self.branch_id,
            "paid_at": self.paid_at.isoformat() if self.paid_at else None,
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
    payment_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            f"{PaymentTables.PAYMENTS}.id",
            name=f"fk_{PaymentTables.REFUNDS}_payment_id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="completed", nullable=False)
    refunded_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    source_module: Mapped[str] = mapped_column(
        String(80), default=PaymentConfig.DEFAULT_SOURCE_MODULE, nullable=False
    )

    payment: Mapped["PaymentModel"] = relationship("PaymentModel", back_populates="refunds")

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
