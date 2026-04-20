"""Community fraud DB and business API keys

Revision ID: 0002
Revises: 0001
Create Date: 2024-01-02 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scam_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("phone_number", sa.String(30), nullable=False),
        sa.Column(
            "category",
            sa.Enum(
                "mobile_money_fraud", "impersonation", "phishing",
                "investment_scam", "loan_fraud", "other",
                name="reportcategory",
            ),
            nullable=False,
        ),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("reporter_email", sa.String(255), nullable=True),
        sa.Column("evidence_urls", sa.JSON, nullable=True),
        sa.Column("evidence_description", sa.Text, nullable=True),
        sa.Column(
            "status",
            sa.Enum("pending", "verified", "rejected", name="reportstatus"),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("review_notes", sa.Text, nullable=True),
        sa.Column("reviewed_by_user_id", sa.String(36), nullable=True),
        sa.Column("reviewed_at", sa.DateTime, nullable=True),
        sa.Column("upvotes", sa.Integer, default=0, server_default="0"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_scam_reports_phone", "scam_reports", ["phone_number"])
    op.create_index("ix_scam_reports_created_at", "scam_reports", ["created_at"])
    op.create_index("ix_scam_reports_reviewed_by", "scam_reports", ["reviewed_by_user_id"])

    op.create_table(
        "business_api_keys",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("key_hash", sa.String(255), unique=True, nullable=False),
        sa.Column("key_prefix", sa.String(12), nullable=False),
        sa.Column(
            "tier",
            sa.Enum("free", "starter", "business", "enterprise", name="apikeytier"),
            nullable=False,
            server_default="free",
        ),
        sa.Column("daily_limit", sa.Integer, default=100, server_default="100"),
        sa.Column("usage_today", sa.Integer, default=0, server_default="0"),
        sa.Column("usage_reset_at", sa.DateTime, nullable=True),
        sa.Column("total_lookups", sa.Integer, default=0, server_default="0"),
        sa.Column("is_active", sa.Boolean, default=True, server_default="true"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("last_used_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_business_api_keys_email", "business_api_keys", ["email"])


def downgrade() -> None:
    op.drop_index("ix_business_api_keys_email", "business_api_keys")
    op.drop_table("business_api_keys")
    op.drop_index("ix_scam_reports_created_at", "scam_reports")
    op.drop_index("ix_scam_reports_phone", "scam_reports")
    op.drop_table("scam_reports")
    op.execute("DROP TYPE IF EXISTS reportcategory")
    op.execute("DROP TYPE IF EXISTS reportstatus")
    op.execute("DROP TYPE IF EXISTS apikeytier")
