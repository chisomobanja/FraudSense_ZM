"""Flora enrollment hardening + agent auth

Adds: max_uses/use_count/revoked_reason to enrollment tokens,
      agent_secret_hash/auth_token to agents,
      enrollment_audit table for full lifecycle audit trail.

Revision ID: 0012
Revises: 0011
Create Date: 2026-07-28 12:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("flora_enrollment_tokens", sa.Column("max_uses", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("flora_enrollment_tokens", sa.Column("use_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("flora_enrollment_tokens", sa.Column("revoked_reason", sa.Text(), nullable=True))
    op.add_column("flora_enrollment_tokens", sa.Column("created_by", sa.String(36), nullable=True))

    op.add_column("flora_agents", sa.Column("agent_secret_hash", sa.String(255), nullable=True))
    op.add_column("flora_agents", sa.Column("agent_auth_token", sa.String(120), nullable=True, unique=True, index=True))
    op.add_column("flora_agents", sa.Column("last_secret_rotated_at", sa.DateTime(), nullable=True))
    op.add_column("flora_agents", sa.Column("public_key", sa.Text(), nullable=True))
    op.add_column("flora_agents", sa.Column("disconnected_at", sa.DateTime(), nullable=True))

    op.create_table(
        "flora_enrollment_audits",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("enrollment_token_id", sa.String(36), sa.ForeignKey("flora_enrollment_tokens.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("actor", sa.String(100), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), index=True),
    )


def downgrade() -> None:
    op.drop_table("flora_enrollment_audits")
    op.drop_column("flora_agents", "disconnected_at")
    op.drop_column("flora_agents", "public_key")
    op.drop_column("flora_agents", "last_secret_rotated_at")
    op.drop_column("flora_agents", "agent_auth_token")
    op.drop_column("flora_agents", "agent_secret_hash")
    op.drop_column("flora_enrollment_tokens", "created_by")
    op.drop_column("flora_enrollment_tokens", "revoked_reason")
    op.drop_column("flora_enrollment_tokens", "use_count")
    op.drop_column("flora_enrollment_tokens", "max_uses")
