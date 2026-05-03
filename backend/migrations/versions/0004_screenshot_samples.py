"""Add screenshot samples table

Revision ID: 0004
Revises: 0003
Create Date: 2026-05-01 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "screenshot_samples",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("image_filename", sa.String(500), nullable=False),
        sa.Column("image_url", sa.String(1000), nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "annotated", "rejected", name="screenshotstatus"),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("ocr_raw_text", sa.Text, nullable=True),
        sa.Column("ocr_confidence", sa.Float, nullable=True),
        sa.Column("uploaded_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reviewed_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("amount", sa.Float, nullable=True),
        sa.Column("currency", sa.String(10), nullable=False, server_default="ZMW"),
        sa.Column("sender_account", sa.String(100), nullable=True),
        sa.Column("sender_name", sa.String(255), nullable=True),
        sa.Column("receiver_account", sa.String(100), nullable=True),
        sa.Column("receiver_name", sa.String(255), nullable=True),
        sa.Column("provider", sa.String(50), nullable=True),
        sa.Column("payment_method", sa.String(50), nullable=False, server_default="mobile_money"),
        sa.Column("merchant_category", sa.String(100), nullable=False, server_default="mobile_money_transfer"),
        sa.Column("location_city", sa.String(100), nullable=True),
        sa.Column("is_vpn", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("is_proxy", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("is_fraud", sa.Boolean, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("reviewed_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_screenshot_samples_status", "screenshot_samples", ["status"])
    op.create_index("ix_screenshot_samples_created_at", "screenshot_samples", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_screenshot_samples_created_at", table_name="screenshot_samples")
    op.drop_index("ix_screenshot_samples_status", table_name="screenshot_samples")
    op.drop_table("screenshot_samples")
    op.execute("DROP TYPE IF EXISTS screenshotstatus")
