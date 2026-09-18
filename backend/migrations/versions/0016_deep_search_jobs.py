"""Add deep-search (name + phone + photo) job fields to lead_investigations.

Revision ID: 0016
Revises: 0015
Create Date: 2026-09-18

"""
from alembic import op
import sqlalchemy as sa


revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("lead_investigations", sa.Column("status", sa.String(20), nullable=False, server_default="completed"))
    op.add_column("lead_investigations", sa.Column("subject_name", sa.String(500), nullable=True))
    op.add_column("lead_investigations", sa.Column("error_message", sa.Text, nullable=True))
    op.add_column("lead_investigations", sa.Column("spiderfoot_scan_id", sa.String(64), nullable=True))
    op.add_column("lead_investigations", sa.Column("photo_path", sa.String(500), nullable=True))
    op.add_column("lead_investigations", sa.Column("photo_hash", sa.String(64), nullable=True))
    op.create_index("ix_lead_investigations_status", "lead_investigations", ["status"])
    op.create_index("ix_lead_investigations_photo_hash", "lead_investigations", ["photo_hash"])


def downgrade():
    op.drop_index("ix_lead_investigations_photo_hash", table_name="lead_investigations")
    op.drop_index("ix_lead_investigations_status", table_name="lead_investigations")
    op.drop_column("lead_investigations", "photo_hash")
    op.drop_column("lead_investigations", "photo_path")
    op.drop_column("lead_investigations", "spiderfoot_scan_id")
    op.drop_column("lead_investigations", "error_message")
    op.drop_column("lead_investigations", "subject_name")
    op.drop_column("lead_investigations", "status")
