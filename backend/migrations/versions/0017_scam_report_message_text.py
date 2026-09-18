"""Add verbatim scam message text field to scam_reports.

Revision ID: 0017
Revises: 0016
Create Date: 2026-09-18

"""
from alembic import op
import sqlalchemy as sa


revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("scam_reports", sa.Column("message_text", sa.Text, nullable=True))


def downgrade():
    op.drop_column("scam_reports", "message_text")
