"""001 enable pgvector and create all tables

Revision ID: 001
Revises:
Create Date: 2026-08-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # ── Accounts ──────────────────────────────────────────────────────
    op.create_table(
        "accounts",
        sa.Column("account_id", sa.Text, primary_key=True),
        sa.Column("account_name", sa.Text, nullable=False),
        sa.Column("plan", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("csm", sa.Text),
        sa.Column("contract_file", sa.Text),
        sa.Column("premium_support", sa.Boolean, server_default="false"),
        sa.Column("notes", sa.Text),
    )

    # ── Orders ────────────────────────────────────────────────────────
    op.create_table(
        "orders",
        sa.Column("order_id", sa.Text, primary_key=True),
        sa.Column("account_id", sa.Text, sa.ForeignKey("accounts.account_id")),
        sa.Column("carrier", sa.Text),
        sa.Column("status", sa.Text),
        sa.Column("booked_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("pickup_window_start", sa.TIMESTAMP(timezone=True)),
        sa.Column("pickup_window_end", sa.TIMESTAMP(timezone=True)),
        sa.Column("pickup_actual_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("shipment_fee_inr", sa.Numeric),
        sa.Column("carrier_fault", sa.Boolean, server_default="false"),
        sa.Column("customer_fault", sa.Boolean, server_default="false"),
        sa.Column("cancellation_requested_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("notes", sa.Text),
    )
    op.create_index("ix_orders_account_id", "orders", ["account_id"])

    # ── Tickets ───────────────────────────────────────────────────────
    op.create_table(
        "tickets",
        sa.Column("ticket_id", sa.Text, primary_key=True),
        sa.Column("account_id", sa.Text, sa.ForeignKey("accounts.account_id")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("status", sa.Text),
        sa.Column("subject", sa.Text),
        sa.Column("description", sa.Text),
        sa.Column("channel", sa.Text),
        sa.Column("assigned_to", sa.Text),
        sa.Column("last_customer_message_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("historical_resolution", sa.Text),
    )
    op.create_index("ix_tickets_account_id", "tickets", ["account_id"])
    op.create_index("ix_tickets_status", "tickets", ["status"])

    # ── Dataset snapshot ──────────────────────────────────────────────
    op.create_table(
        "dataset_snapshot",
        sa.Column("key", sa.Text, primary_key=True),
        sa.Column("value", sa.Text),
    )

    # ── Document chunks with pgvector ─────────────────────────────────
    op.create_table(
        "doc_chunks",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("content", sa.Text, nullable=False),
        # vector(384) — all-MiniLM-L6-v2 output dimension
        sa.Column("embedding", postgresql.ARRAY(sa.Float), nullable=True),
        sa.Column("source_file", sa.Text, nullable=False),
        sa.Column("source_type", sa.Text, nullable=False),
        sa.Column("source_status", sa.Text, nullable=False),
        sa.Column("reliability_rank", sa.Integer, nullable=False),
        sa.Column("account_scope", sa.Text),
        sa.Column("effective_date", sa.Text),
        sa.Column("chunk_index", sa.Integer),
    )
    op.create_index("ix_doc_chunks_source_file", "doc_chunks", ["source_file"])
    op.create_index("ix_doc_chunks_reliability", "doc_chunks", ["reliability_rank"])

    # Use raw SQL for the vector column and ivfflat index (SQLAlchemy doesn't native support)
    op.execute("ALTER TABLE doc_chunks ALTER COLUMN embedding TYPE vector(384) USING embedding::vector(384)")
    op.execute(
        "CREATE UNIQUE INDEX ix_doc_chunks_unique ON doc_chunks (source_file, chunk_index)"
    )
    op.execute(
        "CREATE INDEX ix_doc_chunks_vector ON doc_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 10)"
    )

    # ── Actions log ───────────────────────────────────────────────────
    op.create_table(
        "actions_log",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("user_email", sa.Text, nullable=False),
        sa.Column("action_type", sa.Text, nullable=False),
        sa.Column("params", postgresql.JSONB),
        sa.Column("confirmed", sa.Boolean, nullable=False),
        sa.Column("result", postgresql.JSONB),
    )


def downgrade() -> None:
    op.drop_table("actions_log")
    op.drop_table("doc_chunks")
    op.drop_table("dataset_snapshot")
    op.drop_table("tickets")
    op.drop_table("orders")
    op.drop_table("accounts")
    op.execute("DROP EXTENSION IF EXISTS vector")
