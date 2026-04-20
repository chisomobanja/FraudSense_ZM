"""Initial schema

Revision ID: 0001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), unique=True, nullable=False),
        sa.Column("api_key", sa.String(64), unique=True, nullable=False),
        sa.Column("webhook_url", sa.Text, nullable=True),
        sa.Column("fraud_threshold", sa.Float, default=0.75),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role", sa.Enum("super_admin","admin","analyst","viewer","client", name="userrole"), nullable=False, server_default="analyst"),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("last_login", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "transactions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=True),
        sa.Column("external_id", sa.String(255), nullable=True),
        sa.Column("amount", sa.Float, nullable=False),
        sa.Column("currency", sa.String(10), default="ZMW"),
        sa.Column("sender_account", sa.String(100), nullable=False),
        sa.Column("receiver_account", sa.String(100), nullable=False),
        sa.Column("sender_name", sa.String(255), nullable=True),
        sa.Column("receiver_name", sa.String(255), nullable=True),
        sa.Column("merchant_category", sa.String(100), nullable=True),
        sa.Column("payment_method", sa.String(50), default="mobile_money"),
        sa.Column("provider", sa.String(50), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("device_fingerprint", sa.String(255), nullable=True),
        sa.Column("location_country", sa.String(100), nullable=True),
        sa.Column("location_city", sa.String(100), nullable=True),
        sa.Column("latitude", sa.Float, nullable=True),
        sa.Column("longitude", sa.Float, nullable=True),
        sa.Column("is_vpn", sa.Boolean, default=False),
        sa.Column("is_proxy", sa.Boolean, default=False),
        sa.Column("fraud_score", sa.Float, nullable=True),
        sa.Column("anomaly_score", sa.Float, nullable=True),
        sa.Column("velocity_score", sa.Float, nullable=True),
        sa.Column("risk_level", sa.Enum("low","medium","high","critical", name="risklevel"), nullable=True),
        sa.Column("model_version", sa.String(50), nullable=True),
        sa.Column("ml_features", sa.JSON, nullable=True),
        sa.Column("fraud_reasons", sa.JSON, nullable=True),
        sa.Column("status", sa.Enum("pending","approved","declined","flagged","under_review", name="transactionstatus"), nullable=False, server_default="pending"),
        sa.Column("is_fraud_confirmed", sa.Boolean, nullable=True),
        sa.Column("processing_time_ms", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_transactions_sender", "transactions", ["sender_account"])
    op.create_index("ix_transactions_created_at", "transactions", ["created_at"])
    op.create_index("ix_transactions_external_id", "transactions", ["external_id"])

    op.create_table(
        "cases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_number", sa.String(50), unique=True, nullable=False),
        sa.Column("tenant_id", sa.String(36), nullable=True),
        sa.Column("assignee_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("status", sa.Enum("open","investigating","pending_evidence","escalated","closed_fraud","closed_cleared", name="casestatus"), nullable=False, server_default="open"),
        sa.Column("priority", sa.Enum("critical","high","medium","low", name="casepriority"), nullable=False, server_default="medium"),
        sa.Column("subject_account", sa.String(100), nullable=True),
        sa.Column("suspect_accounts", sa.JSON, nullable=True),
        sa.Column("tags", sa.JSON, nullable=True),
        sa.Column("evidence", sa.JSON, nullable=True),
        sa.Column("total_amount_at_risk", sa.Float, nullable=True),
        sa.Column("transaction_count", sa.Integer, default=0),
        sa.Column("closed_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )

    op.create_table(
        "alerts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("transaction_id", sa.String(36), sa.ForeignKey("transactions.id"), nullable=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=True),
        sa.Column("tenant_id", sa.String(36), nullable=True),
        sa.Column("alert_type", sa.Enum("high_risk_transaction","velocity_breach","anomaly_detected","account_takeover","fraud_ring","unusual_location","device_mismatch","large_transaction", name="alerttype"), nullable=False),
        sa.Column("status", sa.Enum("open","investigating","resolved_fraud","resolved_false_positive","escalated", name="alertstatus"), nullable=False, server_default="open"),
        sa.Column("fraud_score", sa.Float, nullable=False),
        sa.Column("priority", sa.Integer, default=3),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("metadata", sa.JSON, nullable=True),
        sa.Column("resolved_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("resolution_note", sa.Text, nullable=True),
        sa.Column("resolved_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_alerts_created_at", "alerts", ["created_at"])

    op.create_table(
        "case_notes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("author_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("author_name", sa.String(255), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("attachments", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    op.create_table(
        "entities",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("entity_type", sa.Enum("person","account","device","merchant","organization","phone","ip_address", name="entitytype"), nullable=False),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(500), nullable=True),
        sa.Column("canonical_id", sa.String(36), nullable=True),
        sa.Column("risk_score", sa.Float, default=0.0),
        sa.Column("is_flagged", sa.Boolean, default=False),
        sa.Column("transaction_count", sa.Integer, default=0),
        sa.Column("total_volume", sa.Float, default=0.0),
        sa.Column("attributes", sa.JSON, nullable=True),
        sa.Column("data_sources", sa.JSON, nullable=True),
        sa.Column("first_seen", sa.DateTime, server_default=sa.func.now()),
        sa.Column("last_seen", sa.DateTime, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_entities_type", "entities", ["entity_type"])
    op.create_index("ix_entities_external_id", "entities", ["external_id"])

    op.create_table(
        "entity_relationships",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_entity_id", sa.String(36), nullable=False),
        sa.Column("target_entity_id", sa.String(36), nullable=False),
        sa.Column("relationship_type", sa.String(100), nullable=False),
        sa.Column("strength", sa.Float, default=1.0),
        sa.Column("evidence", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("tenant_id", sa.String(36), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(100), nullable=True),
        sa.Column("resource_id", sa.String(36), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.Text, nullable=True),
        sa.Column("request_data", sa.JSON, nullable=True),
        sa.Column("response_status", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("entity_relationships")
    op.drop_table("entities")
    op.drop_table("case_notes")
    op.drop_table("alerts")
    op.drop_table("cases")
    op.drop_table("transactions")
    op.drop_table("users")
    op.drop_table("tenants")
    op.execute("DROP TYPE IF EXISTS userrole")
    op.execute("DROP TYPE IF EXISTS risklevel")
    op.execute("DROP TYPE IF EXISTS transactionstatus")
    op.execute("DROP TYPE IF EXISTS alerttype")
    op.execute("DROP TYPE IF EXISTS alertstatus")
    op.execute("DROP TYPE IF EXISTS casestatus")
    op.execute("DROP TYPE IF EXISTS casepriority")
    op.execute("DROP TYPE IF EXISTS entitytype")
