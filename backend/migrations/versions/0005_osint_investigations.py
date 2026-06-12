"""Add OSINT findings and reporter abuse metadata

Revision ID: 0005
Revises: 0004
Create Date: 2026-06-10 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("scam_reports", sa.Column("reporter_ip_hash", sa.String(64), nullable=True))
    op.add_column("scam_reports", sa.Column("reporter_user_agent", sa.Text(), nullable=True))
    op.create_index("ix_scam_reports_reporter_ip_hash", "scam_reports", ["reporter_ip_hash"])

    op.create_table(
        "osint_findings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("phone_number", sa.String(30), nullable=False),
        sa.Column("source_type", sa.String(50), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("snippet", sa.Text(), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("raw_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("last_seen_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_osint_findings_phone_number", "osint_findings", ["phone_number"])
    op.create_index("ix_osint_findings_source_type", "osint_findings", ["source_type"])
    op.create_index("ix_osint_findings_created_at", "osint_findings", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_osint_findings_created_at", table_name="osint_findings")
    op.drop_index("ix_osint_findings_source_type", table_name="osint_findings")
    op.drop_index("ix_osint_findings_phone_number", table_name="osint_findings")
    op.drop_table("osint_findings")
    op.drop_index("ix_scam_reports_reporter_ip_hash", table_name="scam_reports")
    op.drop_column("scam_reports", "reporter_user_agent")
    op.drop_column("scam_reports", "reporter_ip_hash")
