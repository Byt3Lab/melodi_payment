from __future__ import annotations

from core.db.partitioning import ensure_partitioned_table_pg, is_postgresql_session
from modules.melodi_payment.config import PaymentTables


def build_payment_payments_pg_ddl() -> str:
    return """
CREATE TABLE IF NOT EXISTS {schema}.{table} (
    id VARCHAR(64) NOT NULL,
    payment_number VARCHAR(60) NOT NULL,
    idempotency_key VARCHAR(120),
    direction VARCHAR(16) NOT NULL DEFAULT 'inbound',
    status VARCHAR(24) NOT NULL DEFAULT 'pending',
    provider_code VARCHAR(40) NOT NULL DEFAULT 'CASH',
    external_reference VARCHAR(120),
    checkout_url VARCHAR(500),
    amount NUMERIC(15, 2) NOT NULL CHECK (amount > 0),
    fee_amount NUMERIC(15, 2) NOT NULL DEFAULT 0.00,
    refunded_amount NUMERIC(15, 2) NOT NULL DEFAULT 0.00 CHECK (refunded_amount >= 0),
    currency_code VARCHAR(3) NOT NULL DEFAULT 'XAF',
    payer_name VARCHAR(180) NOT NULL,
    payer_email VARCHAR(160),
    sender_name VARCHAR(180),
    sender_email VARCHAR(160),
    recipient_name VARCHAR(180),
    recipient_email VARCHAR(160),
    items_json TEXT,
    contact_id VARCHAR(64),
    invoice_id VARCHAR(64),
    branch_id VARCHAR(64),
    paid_at TIMESTAMP,
    failed_at TIMESTAMP,
    failure_code VARCHAR(80),
    failure_reason TEXT,
    notes TEXT,
    source_module VARCHAR(80) NOT NULL DEFAULT 'melodi_payment',
    source_entity_type VARCHAR(80),
    source_entity_id VARCHAR(120),
    source_reference VARCHAR(120),
    source_url VARCHAR(255),
    metadata_json TEXT,
    created_by VARCHAR(64),
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    PRIMARY KEY (id, created_at),
    UNIQUE (payment_number, created_at),
    UNIQUE (idempotency_key, created_at)
) PARTITION BY RANGE (created_at)
"""


PAYMENT_PAYMENTS_PG_INDEXES = [
    "CREATE INDEX IF NOT EXISTS ix_{table}_status_dir ON {schema}.{table} (status, direction)",
    "CREATE INDEX IF NOT EXISTS ix_{table}_invoice_id ON {schema}.{table} (invoice_id)",
    "CREATE INDEX IF NOT EXISTS ix_{table}_contact_id ON {schema}.{table} (contact_id)",
    "CREATE INDEX IF NOT EXISTS ix_{table}_source_module ON {schema}.{table} (source_module)",
    "CREATE INDEX IF NOT EXISTS ix_{table}_source_entity ON {schema}.{table} (source_module, source_entity_type, source_entity_id)",
    "CREATE INDEX IF NOT EXISTS ix_{table}_created_at ON {schema}.{table} (created_at)",
]


async def migrate(options: dict) -> bool:
    migration = options.get("migration")
    session = getattr(migration, "current_session", None)
    if not is_postgresql_session(session):
        return True
    await ensure_partitioned_table_pg(
        session,
        PaymentTables.PAYMENTS,
        build_payment_payments_pg_ddl(),
        index_sqls=PAYMENT_PAYMENTS_PG_INDEXES,
        drop_incoming_fks=True,
    )
    return True
