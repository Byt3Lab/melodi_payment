from __future__ import annotations

from typing import Any

from sqlalchemy import delete as sqla_delete, func, or_, select

from modules.melodi_payment.config import PaymentConfig
from modules.melodi_payment.models.payment_model import (
    PaymentModel,
    PaymentProviderModel,
    RefundModel,
)


class PaymentRepository:
    def __init__(self, module: Any) -> None:
        self.module = module

    def _clamp_pagination(self, limit: int | None, offset: int | None) -> tuple[int, int]:
        lim = PaymentConfig.DEFAULT_LIMIT if limit is None else max(1, min(int(limit), PaymentConfig.MAX_LIMIT))
        off = 0 if offset is None else max(0, int(offset))
        return lim, off

    def _apply_filters(
        self,
        stmt: Any,
        *,
        search: str | None = None,
        status: str | None = None,
        direction: str | None = None,
        provider_code: str | None = None,
        currency_code: str | None = None,
        invoice_id: str | None = None,
        contact_id: str | None = None,
        source_module: str | None = None,
        reference: str | None = None,
        date_from: Any = None,
        date_to: Any = None,
        amount_min: Any = None,
        amount_max: Any = None,
    ) -> Any:
        if status:
            st_clean = str(status).strip().lower()
            if st_clean == "incidents":
                stmt = stmt.where(PaymentModel.status.in_(["failed", "refunded", "partially_refunded", "cancelled"]))
            elif st_clean in PaymentConfig.VALID_STATUSES:
                stmt = stmt.where(PaymentModel.status == st_clean)
        if direction and direction in PaymentConfig.VALID_DIRECTIONS:
            stmt = stmt.where(PaymentModel.direction == direction)
        if provider_code:
            stmt = stmt.where(PaymentModel.provider_code == provider_code.strip().upper())
        if currency_code:
            stmt = stmt.where(PaymentModel.currency_code == currency_code.strip().upper())
        if invoice_id:
            stmt = stmt.where(PaymentModel.invoice_id == invoice_id.strip())
        if contact_id:
            stmt = stmt.where(PaymentModel.contact_id == contact_id.strip())
        if source_module:
            stmt = stmt.where(PaymentModel.source_module == source_module.strip())
        if reference:
            r = reference.strip().lower()
            stmt = stmt.where(
                or_(
                    func.lower(PaymentModel.payment_number).contains(r),
                    func.lower(func.coalesce(PaymentModel.external_reference, "")).contains(r),
                    func.lower(func.coalesce(PaymentModel.source_reference, "")).contains(r),
                )
            )
        if date_from is not None:
            stmt = stmt.where(PaymentModel.created_at >= date_from)
        if date_to is not None:
            stmt = stmt.where(PaymentModel.created_at <= date_to)
        if amount_min is not None:
            stmt = stmt.where(PaymentModel.amount >= amount_min)
        if amount_max is not None:
            stmt = stmt.where(PaymentModel.amount <= amount_max)
        if search:
            q = search.strip().lower()
            stmt = stmt.where(
                or_(
                    func.lower(PaymentModel.payment_number).contains(q),
                    func.lower(PaymentModel.payer_name).contains(q),
                    func.lower(func.coalesce(PaymentModel.sender_name, "")).contains(q),
                    func.lower(func.coalesce(PaymentModel.recipient_name, "")).contains(q),
                    func.lower(func.coalesce(PaymentModel.external_reference, "")).contains(q),
                    func.lower(func.coalesce(PaymentModel.source_reference, "")).contains(q),
                    func.lower(PaymentModel.source_module).contains(q),
                )
            )
        return stmt

    async def get_stats(self, **filters: Any) -> dict[str, Any]:
        async with self.module.app.db.get_session() as session:
            base = self._apply_filters(select(PaymentModel), **filters)
            sub = base.subquery()

            total = int((await session.execute(select(func.count()).select_from(sub))).scalar() or 0)
            completed = int((await session.execute(select(func.count()).select_from(sub).where(sub.c.status.in_(["completed", "partially_refunded"])))).scalar() or 0)
            pending = int((await session.execute(select(func.count()).select_from(sub).where(sub.c.status == "pending"))).scalar() or 0)
            failed = int((await session.execute(select(func.count()).select_from(sub).where(sub.c.status == "failed"))).scalar() or 0)
            total_in = float((await session.execute(select(func.coalesce(func.sum(sub.c.amount - sub.c.refunded_amount), 0)).where(sub.c.direction == "inbound", sub.c.status.in_(["completed", "partially_refunded"])))).scalar() or 0)
            total_out = float((await session.execute(select(func.coalesce(func.sum(sub.c.amount - sub.c.refunded_amount), 0)).where(sub.c.direction == "outbound", sub.c.status.in_(["completed", "partially_refunded"])))).scalar() or 0)
            total_fees = float((await session.execute(select(func.coalesce(func.sum(sub.c.fee_amount), 0)).where(sub.c.status.in_(["completed", "partially_refunded"])))).scalar() or 0)
            total_refunded = float((await session.execute(select(func.coalesce(func.sum(sub.c.refunded_amount), 0)))).scalar() or 0)
            return {
                "total": total,
                "completed": completed,
                "pending": pending,
                "failed": failed,
                "total_inbound": round(total_in, 2),
                "total_outbound": round(total_out, 2),
                "total_fees": round(total_fees, 2),
                "total_refunded": round(total_refunded, 2),
            }

    async def get_filter_options(self) -> dict[str, list[str]]:
        async with self.module.app.db.get_session() as session:
            mods_res = await session.execute(select(PaymentModel.source_module).distinct().order_by(PaymentModel.source_module.asc()))
            curs_res = await session.execute(select(PaymentModel.currency_code).distinct().order_by(PaymentModel.currency_code.asc()))
            return {
                "source_modules": [str(r[0]) for r in mods_res.all() if r[0]],
                "currencies": [str(r[0]) for r in curs_res.all() if r[0]],
            }

    async def count_by_prefix(self, prefix: str) -> int:
        async with self.module.app.db.get_session() as session:
            return int((await session.execute(select(func.count(PaymentModel.id)).where(PaymentModel.payment_number.like(f"{prefix}%")))).scalar() or 0)

    # ─── Providers ─────────────────────────────────────────────────────────────

    async def list_providers(self, *, active_only: bool = False) -> list[PaymentProviderModel]:
        async with self.module.app.db.get_session() as session:
            stmt = select(PaymentProviderModel)
            if active_only:
                stmt = stmt.where(PaymentProviderModel.is_active.is_(True))
            rows = (await session.execute(stmt.order_by(PaymentProviderModel.name.asc()))).scalars().all()
            return list(rows)

    async def get_provider_by_code(self, code: str) -> PaymentProviderModel | None:
        async with self.module.app.db.get_session() as session:
            return (await session.execute(select(PaymentProviderModel).where(PaymentProviderModel.code == code.strip().upper()))).scalar_one_or_none()

    async def create_provider(self, data: dict[str, Any]) -> PaymentProviderModel:
        async with self.module.app.db.get_session() as session:
            obj = PaymentProviderModel(**data)
            session.add(obj)
            await session.commit()
            await session.refresh(obj)
            return obj

    async def update_provider(self, code: str, data: dict[str, Any]) -> PaymentProviderModel | None:
        async with self.module.app.db.get_session() as session:
            obj = (
                await session.execute(
                    select(PaymentProviderModel).where(PaymentProviderModel.code == code.strip().upper())
                )
            ).scalar_one_or_none()
            if not obj:
                return None
            for k, v in data.items():
                setattr(obj, k, v)
            await session.commit()
            await session.refresh(obj)
            return obj

    # ─── Payments ──────────────────────────────────────────────────────────────

    async def list_payments(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        direction: str | None = None,
        provider_code: str | None = None,
        currency_code: str | None = None,
        invoice_id: str | None = None,
        contact_id: str | None = None,
        source_module: str | None = None,
        reference: str | None = None,
        date_from: Any = None,
        date_to: Any = None,
        amount_min: Any = None,
        amount_max: Any = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> tuple[list[PaymentModel], int]:
        lim, off = self._clamp_pagination(limit, offset)
        async with self.module.app.db.get_session() as session:
            stmt = self._apply_filters(
                select(PaymentModel),
                search=search,
                status=status,
                direction=direction,
                provider_code=provider_code,
                currency_code=currency_code,
                invoice_id=invoice_id,
                contact_id=contact_id,
                source_module=source_module,
                reference=reference,
                date_from=date_from,
                date_to=date_to,
                amount_min=amount_min,
                amount_max=amount_max,
            )
            total = int((await session.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
            rows = (await session.execute(stmt.order_by(PaymentModel.created_at.desc()).limit(lim).offset(off))).scalars().all()
            return list(rows), total

    async def get_payment(self, payment_id: str, session: Any = None) -> PaymentModel | None:
        if session is not None:
            return (await session.execute(select(PaymentModel).where(PaymentModel.id == payment_id))).scalar_one_or_none()
        async with self.module.app.db.get_session() as own:
            return (await own.execute(select(PaymentModel).where(PaymentModel.id == payment_id))).scalar_one_or_none()

    async def get_payment_by_idempotency_key(self, idempotency_key: str) -> PaymentModel | None:
        async with self.module.app.db.get_session() as session:
            return (
                await session.execute(
                    select(PaymentModel).where(PaymentModel.idempotency_key == idempotency_key.strip())
                )
            ).scalar_one_or_none()

    async def get_payment_by_external_reference(self, external_reference: str) -> PaymentModel | None:
        async with self.module.app.db.get_session() as session:
            return (
                await session.execute(
                    select(PaymentModel).where(PaymentModel.external_reference == external_reference.strip())
                )
            ).scalar_one_or_none()

    async def create_payment(self, data: dict[str, Any]) -> PaymentModel:
        async with self.module.app.db.get_session() as session:
            obj = PaymentModel(**data)
            session.add(obj)
            await session.commit()
            await session.refresh(obj)
            return obj

    async def update_payment(self, payment_id: str, data: dict[str, Any], session: Any = None) -> PaymentModel | None:
        if session is not None:
            obj = await self.get_payment(payment_id, session=session)
            if not obj:
                return None
            for k, v in data.items():
                setattr(obj, k, v)
            await session.flush()
            await session.refresh(obj)
            return obj
        async with self.module.app.db.get_session() as own:
            obj = await self.get_payment(payment_id, session=own)
            if not obj:
                return None
            for k, v in data.items():
                setattr(obj, k, v)
            await own.commit()
            await own.refresh(obj)
            return obj

    async def delete_payment(self, payment_id: str, session: Any) -> None:
        await session.execute(sqla_delete(PaymentModel).where(PaymentModel.id == payment_id))

    async def create_refund(self, data: dict[str, Any], session: Any) -> RefundModel:
        obj = RefundModel(**data)
        session.add(obj)
        await session.flush()
        await session.refresh(obj)
        return obj
