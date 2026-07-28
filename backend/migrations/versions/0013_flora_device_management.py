"""Flora device management: devices, groups, group members

Adds: flora_devices, flora_groups, flora_group_members tables,
      device_id column on flora_agents.

Revision ID: 0013
Revises: 0012
Create Date: 2026-07-28 14:45:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # FloraDevice table
    op.create_table(
        "flora_devices",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), nullable=True, index=True),
        sa.Column("device_name", sa.String(200), nullable=False),
        sa.Column("device_type", sa.String(20), nullable=False, server_default="desktop"),
        sa.Column("os", sa.String(100), nullable=True),
        sa.Column("os_version", sa.String(50), nullable=True),
        sa.Column("hardware_info", sa.JSON, nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("last_location", sa.String(200), nullable=True),
        sa.Column("public_key", sa.Text, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("registered_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
    )

    # FloraGroup table
    op.create_table(
        "flora_groups",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), nullable=True, index=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("policy_id", sa.String(36), sa.ForeignKey("flora_policies.id"), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
    )

    # FloraGroupMember join table
    op.create_table(
        "flora_group_members",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("group_id", sa.String(36), sa.ForeignKey("flora_groups.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("flora_agents.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("device_id", sa.String(36), sa.ForeignKey("flora_devices.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("added_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
    )

    # Add device_id FK to flora_agents
    op.add_column("flora_agents", sa.Column("device_id", sa.String(36), sa.ForeignKey("flora_devices.id"), nullable=True, index=True))


def downgrade() -> None:
    op.drop_column("flora_agents", "device_id")
    op.drop_table("flora_group_members")
    op.drop_table("flora_groups")
    op.drop_table("flora_devices")
