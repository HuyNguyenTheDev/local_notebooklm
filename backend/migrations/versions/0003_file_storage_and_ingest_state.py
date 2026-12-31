"""file storage and ingest state"""

from collections.abc import Sequence

import pgvector.sqlalchemy  # noqa: F401
import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "file_deletions",
        sa.Column("prefix", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("prefix", name=op.f("pk_file_deletions")),
    )
    op.add_column("chunks", sa.Column("page_start", sa.Integer(), nullable=True))
    op.add_column("chunks", sa.Column("page_end", sa.Integer(), nullable=True))
    op.add_column("documents", sa.Column("size_bytes", sa.BigInteger(), nullable=True))
    op.add_column(
        "documents", sa.Column("attempts", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column("documents", sa.Column("error_code", sa.Text(), nullable=True))
    op.add_column(
        "documents", sa.Column("next_check_at", sa.DateTime(timezone=True), nullable=True)
    )
    # Alembic does not detect changes to CHECK constraints.
    op.drop_constraint(op.f("ck_documents_parse_status"), "documents", type_="check")
    op.create_check_constraint(
        op.f("ck_documents_parse_status"),
        "documents",
        "parse_status IN ('uploading', 'pending', 'processing', 'done', 'failed')",
    )
    # The old API processed these in memory and deleted the file, so they can never finish.
    op.execute(
        "UPDATE documents SET parse_status = 'failed', error_code = 'file_missing' "
        "WHERE parse_status IN ('pending', 'processing')"
    )
    op.create_index(
        op.f("ix_documents_next_check_at"), "documents", ["next_check_at"], unique=False
    )


def downgrade() -> None:
    op.execute("DELETE FROM documents WHERE parse_status = 'uploading'")
    op.drop_constraint(op.f("ck_documents_parse_status"), "documents", type_="check")
    op.create_check_constraint(
        op.f("ck_documents_parse_status"),
        "documents",
        "parse_status IN ('pending', 'processing', 'done', 'failed')",
    )
    op.drop_index(op.f("ix_documents_next_check_at"), table_name="documents")
    op.drop_column("documents", "next_check_at")
    op.drop_column("documents", "error_code")
    op.drop_column("documents", "attempts")
    op.drop_column("documents", "size_bytes")
    op.drop_column("chunks", "page_end")
    op.drop_column("chunks", "page_start")
    op.drop_table("file_deletions")
