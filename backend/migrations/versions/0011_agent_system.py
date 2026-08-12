"""Add agent system tables for Manager/Agent architecture

Revision ID: 0011
Revises: 0010
Create Date: 2026-07-25

"""
from alembic import op
import sqlalchemy as sa


revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "agents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("agent_type", sa.Enum(
            "velocity", "graph", "behavioral", "xgboost", "anomaly",
            "impossible_travel", "cash_out", "merchant_collusion", "temporal",
            "autoencoder", "community", "general",
            name="agent_type_enum",
        ), nullable=False, index=True),
        sa.Column("status", sa.Enum(
            "offline", "online", "busy", "error", "decommissioned",
            name="agent_status_enum",
        ), default="offline", index=True),
        sa.Column("version", sa.String(32), default="1.0.0"),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("hostname", sa.String(255), nullable=True),
        sa.Column("capabilities", sa.JSON, default=list),
        sa.Column("config", sa.JSON, default=dict),
        sa.Column("last_heartbeat", sa.DateTime, nullable=True),
        sa.Column("task_count", sa.Integer, default=0),
        sa.Column("success_count", sa.Integer, default=0),
        sa.Column("error_count", sa.Integer, default=0),
        sa.Column("avg_processing_ms", sa.Float, default=0.0),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    op.create_table(
        "agent_tasks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("agents.id"), nullable=False, index=True),
        sa.Column("task_type", sa.String(64), nullable=False, index=True),
        sa.Column("status", sa.Enum(
            "pending", "in_progress", "completed", "failed", "timeout",
            name="task_status_enum",
        ), default="pending", index=True),
        sa.Column("priority", sa.Integer, default=0),
        sa.Column("payload", sa.JSON, default=dict),
        sa.Column("result", sa.JSON, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("processing_time_ms", sa.Float, nullable=True),
        sa.Column("transaction_id", sa.String(36), nullable=True, index=True),
        sa.Column("created_at", sa.DateTime),
        sa.Column("started_at", sa.DateTime, nullable=True),
        sa.Column("completed_at", sa.DateTime, nullable=True),
    )

    op.create_table(
        "agent_heartbeats",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("agents.id"), nullable=False, index=True),
        sa.Column("cpu_usage", sa.Float, nullable=True),
        sa.Column("memory_usage", sa.Float, nullable=True),
        sa.Column("tasks_queued", sa.Integer, default=0),
        sa.Column("tasks_processed", sa.Integer, default=0),
        sa.Column("last_task_ms", sa.Float, nullable=True),
        sa.Column("status_message", sa.String(255), nullable=True),
        sa.Column("timestamp", sa.DateTime),
    )


def downgrade():
    op.drop_table("agent_heartbeats")
    op.drop_table("agent_tasks")
    op.drop_table("agents")

    sa.Enum(name="agent_type_enum").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="agent_status_enum").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="task_status_enum").drop(op.get_bind(), checkfirst=True)
