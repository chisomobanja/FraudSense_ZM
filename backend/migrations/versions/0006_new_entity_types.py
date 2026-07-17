"""Add new entity types (website, location, social_media, email, crypto_wallet)

Revision ID: 0006
Revises: 0005
Create Date: 2026-07-17 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


old_entity_types = [
    "person", "account", "device", "merchant",
    "organization", "phone", "ip_address",
]

new_entity_types = old_entity_types + [
    "website", "location", "social_media",
    "email", "crypto_wallet",
]


def upgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        op.execute(
            "ALTER TYPE entitytype ADD VALUE IF NOT EXISTS 'website'"
        )
        op.execute(
            "ALTER TYPE entitytype ADD VALUE IF NOT EXISTS 'location'"
        )
        op.execute(
            "ALTER TYPE entitytype ADD VALUE IF NOT EXISTS 'social_media'"
        )
        op.execute(
            "ALTER TYPE entitytype ADD VALUE IF NOT EXISTS 'email'"
        )
        op.execute(
            "ALTER TYPE entitytype ADD VALUE IF NOT EXISTS 'crypto_wallet'"
        )

    op.create_table(
        "entity_tags",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("entity_id", sa.String(36), sa.ForeignKey("entities.id"), nullable=False, index=True),
        sa.Column("tag", sa.String(100), nullable=False),
        sa.Column("source", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_entity_tags_entity_id", "entity_tags", ["entity_id"])
    op.create_index("ix_entity_tags_tag", "entity_tags", ["tag"])

    op.add_column(
        "entity_relationships",
        sa.Column(
            "last_seen", sa.DateTime(),
            server_default=sa.func.now(), nullable=False,
        ),
    )
    op.create_index(
        "ix_entity_relationships_type",
        "entity_relationships", ["relationship_type"],
    )


def downgrade() -> None:
    op.drop_index("ix_entity_relationships_type", table_name="entity_relationships")
    op.drop_column("entity_relationships", "last_seen")
    op.drop_index("ix_entity_tags_tag", table_name="entity_tags")
    op.drop_index("ix_entity_tags_entity_id", table_name="entity_tags")
    op.drop_table("entity_tags")
