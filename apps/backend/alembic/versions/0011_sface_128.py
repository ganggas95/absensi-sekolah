"""migrate face templates from InsightFace 512-d to SFace 128-d

Embeddings from different recognition models are not comparable, so the old
templates are preserved in ``student_faces_insightface_legacy`` (not queried)
and students must be re-enrolled one by one. The downgrade keeps new SFace
templates in ``student_faces_sface_backup`` so a rollback does not destroy data.

Revision ID: 0011_sface_128
Revises: 0010_student_faces
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.core.vector import PgVector

revision = "0011_sface_128"
down_revision = "0010_student_faces"
branch_labels = None
depends_on = None

OLD_TABLE = "student_faces_insightface_legacy"
BACKUP_TABLE = "student_faces_sface_backup"


def _rename_constraint(table: str, old: str, new: str) -> None:
    op.execute(f"ALTER TABLE {table} RENAME CONSTRAINT {old} TO {new}")


def _rename_index(old: str, new: str) -> None:
    op.execute(f"ALTER INDEX IF EXISTS {old} RENAME TO {new}")


def upgrade():
    # Keep the 512-d templates for audit/rollback, but never use them for
    # matching because ArcFace and SFace vectors are not comparable.
    op.rename_table("student_faces", OLD_TABLE)
    _rename_constraint(OLD_TABLE, "student_faces_pkey", f"{OLD_TABLE}_pkey")
    _rename_constraint(
        OLD_TABLE,
        "uq_student_faces_student_hash",
        f"uq_{OLD_TABLE}_student_hash",
    )
    _rename_index("ix_student_faces_student_id", f"ix_{OLD_TABLE}_student_id")
    _rename_index(
        "ix_student_faces_embedding_hnsw",
        f"ix_{OLD_TABLE}_embedding_hnsw",
    )

    op.create_table(
        "student_faces",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("embedding", PgVector(128), nullable=False),
        sa.Column("embedding_hash", sa.String(64), nullable=False),
        sa.Column(
            "model_name",
            sa.String(50),
            nullable=False,
            server_default="sface",
        ),
        sa.Column(
            "source",
            sa.String(20),
            nullable=False,
            server_default="ADMIN_UPLOAD",
        ),
        sa.Column("quality", sa.JSON()),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "student_id",
            "embedding_hash",
            name="uq_student_faces_student_hash",
        ),
    )
    op.create_index("ix_student_faces_student_id", "student_faces", ["student_id"])
    op.execute(
        "CREATE INDEX ix_student_faces_embedding_hnsw "
        "ON student_faces USING hnsw (embedding vector_cosine_ops) "
        "WITH (m = 16, ef_construction = 64)"
    )


def downgrade():
    # Preserve SFace templates instead of dropping them.
    op.rename_table("student_faces", BACKUP_TABLE)
    _rename_constraint(BACKUP_TABLE, "student_faces_pkey", f"{BACKUP_TABLE}_pkey")
    _rename_constraint(
        BACKUP_TABLE,
        "uq_student_faces_student_hash",
        f"uq_{BACKUP_TABLE}_student_hash",
    )
    _rename_index("ix_student_faces_student_id", f"ix_{BACKUP_TABLE}_student_id")
    _rename_index(
        "ix_student_faces_embedding_hnsw",
        f"ix_{BACKUP_TABLE}_embedding_hnsw",
    )

    op.rename_table(OLD_TABLE, "student_faces")
    _rename_constraint(
        "student_faces",
        f"{OLD_TABLE}_pkey",
        "student_faces_pkey",
    )
    _rename_constraint(
        "student_faces",
        f"uq_{OLD_TABLE}_student_hash",
        "uq_student_faces_student_hash",
    )
    _rename_index(f"ix_{OLD_TABLE}_student_id", "ix_student_faces_student_id")
    _rename_index(
        f"ix_{OLD_TABLE}_embedding_hnsw",
        "ix_student_faces_embedding_hnsw",
    )
