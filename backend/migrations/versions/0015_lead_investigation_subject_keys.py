"""Add normalized subject-identifier columns to lead_investigations for
cross-application velocity / loan-stacking detection.

Revision ID: 0015
Revises: 0014
Create Date: 2026-09-18

"""
from alembic import op
import sqlalchemy as sa


revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("lead_investigations", sa.Column("subject_phone", sa.String(30), nullable=True))
    op.add_column("lead_investigations", sa.Column("subject_national_id", sa.String(30), nullable=True))
    op.add_column("lead_investigations", sa.Column("subject_email", sa.String(255), nullable=True))
    op.create_index("ix_lead_investigations_subject_phone", "lead_investigations", ["subject_phone"])
    op.create_index("ix_lead_investigations_subject_national_id", "lead_investigations", ["subject_national_id"])
    op.create_index("ix_lead_investigations_subject_email", "lead_investigations", ["subject_email"])


def downgrade():
    op.drop_index("ix_lead_investigations_subject_email", table_name="lead_investigations")
    op.drop_index("ix_lead_investigations_subject_national_id", table_name="lead_investigations")
    op.drop_index("ix_lead_investigations_subject_phone", table_name="lead_investigations")
    op.drop_column("lead_investigations", "subject_email")
    op.drop_column("lead_investigations", "subject_national_id")
    op.drop_column("lead_investigations", "subject_phone")
