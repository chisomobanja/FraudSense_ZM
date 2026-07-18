"""Add fraud technique registry (TTP matrix)

Revision ID: 0006
Revises: 0005
Create Date: 2026-06-27 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fraud_tactics",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tactic_id", sa.String(10), unique=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("order", sa.Integer, default=0),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_fraud_tactics_tactic_id", "fraud_tactics", ["tactic_id"])

    op.create_table(
        "fraud_techniques",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("technique_id", sa.String(10), unique=True, nullable=False),
        sa.Column("tactic_id", sa.String(36), sa.ForeignKey("fraud_tactics.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("status", sa.Enum("active", "gap", "available", name="techniquestatus"), nullable=False, server_default="active"),
        sa.Column("detection_methods", sa.JSON, nullable=True),
        sa.Column("indicators", sa.JSON, nullable=True),
        sa.Column("mitigations", sa.JSON, nullable=True),
        sa.Column("data_sources", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_fraud_techniques_technique_id", "fraud_techniques", ["technique_id"])

    op.create_table(
        "fraud_technique_detections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("technique_id", sa.String(36), sa.ForeignKey("fraud_techniques.id"), nullable=False),
        sa.Column("engine_name", sa.String(100), nullable=False),
        sa.Column("rule_name", sa.String(255), nullable=True),
        sa.Column("score", sa.Float, default=1.0),
    )

    op.add_column("alerts", sa.Column("technique_id", sa.String(36), sa.ForeignKey("fraud_techniques.id"), nullable=True))


def downgrade() -> None:
    op.drop_column("alerts", "technique_id")
    op.drop_table("fraud_technique_detections")
    op.drop_table("fraud_techniques")
    op.drop_table("fraud_tactics")
    op.execute("DROP TYPE IF EXISTS techniquestatus")
