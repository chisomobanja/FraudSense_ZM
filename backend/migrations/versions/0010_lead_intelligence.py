"""Add lead intelligence tables (deep-dive investigations)"""

from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"


def upgrade():
    op.create_table("lead_investigations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("input_type", sa.String(20), nullable=False, index=True),
        sa.Column("input_value", sa.String(500), nullable=False, index=True),
        sa.Column("normalized_value", sa.String(500), nullable=True),

        sa.Column("overall_score", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("risk_level", sa.String(20), nullable=False, server_default="safe"),
        sa.Column("verdict", sa.Text, nullable=True),
        sa.Column("summary", sa.Text, nullable=True),

        sa.Column("finding_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("critical_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("warning_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("info_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("clean_count", sa.Integer, nullable=False, server_default="0"),

        sa.Column("completed", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_lead_investigations_input", "lead_investigations", ["input_type", "input_value"])

    op.create_table("lead_findings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("investigation_id", sa.String(36), sa.ForeignKey("lead_investigations.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("check_type", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("score_impact", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("source", sa.String(200), nullable=True),
        sa.Column("source_url", sa.String(1000), nullable=True),
        sa.Column("details", sa.JSON, nullable=True),
        sa.Column("occurred_at", sa.DateTime, nullable=True, index=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_lead_findings_investigation", "lead_findings", ["investigation_id"])


def downgrade():
    op.drop_table("lead_findings")
    op.drop_table("lead_investigations")
