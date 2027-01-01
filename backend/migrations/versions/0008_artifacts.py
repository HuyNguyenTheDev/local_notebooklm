"""artifacts"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "artifacts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("input", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("output", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("progress", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'processing', 'done', 'failed')",
            name=op.f("ck_artifacts_status"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_artifacts_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_artifacts")),
    )
    op.create_index(op.f("ix_artifacts_next_check_at"), "artifacts", ["next_check_at"])
    op.create_index(op.f("ix_artifacts_workspace_id"), "artifacts", ["workspace_id"])

    op.add_column("usage_events", sa.Column("artifact_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_usage_events_artifact_id_artifacts"),
        "usage_events",
        "artifacts",
        ["artifact_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(op.f("ix_usage_events_artifact_id"), "usage_events", ["artifact_id"])
    _allow_features("'chat', 'search', 'ingest', 'study'")


def downgrade() -> None:
    op.execute("DELETE FROM usage_events WHERE feature = 'study'")
    _allow_features("'chat', 'search', 'ingest'")
    op.drop_column("usage_events", "artifact_id")
    op.drop_table("artifacts")


def _allow_features(names: str) -> None:
    op.drop_constraint(op.f("ck_usage_events_feature"), "usage_events", type_="check")
    op.create_check_constraint(
        op.f("ck_usage_events_feature"), "usage_events", f"feature IN ({names})"
    )
