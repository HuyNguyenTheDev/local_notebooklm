"""move search to Qdrant

Postgres keeps only the text of the chunks. The vectors are not copied: the `migrate` service
rebuilds them from the text when Qdrant has no index yet.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("chunks", "search_vector")
    # Migration 0001 used to create these two. It no longer does, so that a new database works on a
    # Postgres server without pgvector. Older databases still have them.
    op.execute("ALTER TABLE chunks DROP COLUMN IF EXISTS embedding")
    op.execute("DROP EXTENSION IF EXISTS vector")

    # Deletions now cover vectors as well as files, so they need the IDs instead of a file path.
    op.create_table(
        "deletions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_deletions")),
    )
    # A path is workspaces/<id>/ or workspaces/<id>/documents/<id>/
    op.execute("""
        INSERT INTO deletions (id, workspace_id, document_id, created_at)
        SELECT coalesce(document_id, workspace_id), workspace_id, document_id, created_at
        FROM (
            SELECT
                split_part(prefix, '/', 2)::uuid AS workspace_id,
                nullif(split_part(prefix, '/', 4), '')::uuid AS document_id,
                created_at
            FROM file_deletions
        ) AS paths
    """)
    op.drop_table("file_deletions")


def downgrade() -> None:
    raise NotImplementedError("The vectors are gone from Postgres. Restore a backup instead.")
