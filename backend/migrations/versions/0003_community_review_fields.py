"""Add moderation metadata to scam reports

Revision ID: 0003
Revises: 0002
Create Date: 2026-04-18 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    cols = {row[0] for row in conn.execute(sa.text(
        "SELECT column_name FROM information_schema.columns WHERE table_name='scam_reports'"
    ))}
    if "review_notes" not in cols:
        op.add_column("scam_reports", sa.Column("review_notes", sa.Text(), nullable=True))
    if "reviewed_by_user_id" not in cols:
        op.add_column("scam_reports", sa.Column("reviewed_by_user_id", sa.String(length=36), nullable=True))
    if "reviewed_at" not in cols:
        op.add_column("scam_reports", sa.Column("reviewed_at", sa.DateTime(), nullable=True))
    indexes = {row[0] for row in conn.execute(sa.text(
        "SELECT indexname FROM pg_indexes WHERE tablename='scam_reports'"
    ))}
    if "ix_scam_reports_reviewed_by_user_id" not in indexes:
        op.create_index("ix_scam_reports_reviewed_by_user_id", "scam_reports", ["reviewed_by_user_id"])


def downgrade() -> None:
    op.drop_index("ix_scam_reports_reviewed_by_user_id", table_name="scam_reports")
    op.drop_column("scam_reports", "reviewed_at")
    op.drop_column("scam_reports", "reviewed_by_user_id")
    op.drop_column("scam_reports", "review_notes")
