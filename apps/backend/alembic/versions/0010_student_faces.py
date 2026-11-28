"""student face templates, enrollment audit trail, and face recording metadata

Face templates are stored as normalized 512-dimensional ArcFace embeddings in a
pgvector column. No raw face image is persisted. The HNSW index is used by the
per-session verification query (top-k rows, aggregated per student).

Revision ID: 0010_student_faces
Revises: 0009_attendance_sessions
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.core.vector import PgVector

revision = "0010_student_faces"
down_revision = "0009_attendance_sessions"
branch_labels = None
depends_on = None


def upgrade():
    # pgvector must be installed by a superuser/DBA. The compose images already
    # ship the extension; a managed database needs it enabled beforehand.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "student_faces",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("embedding", PgVector(512), nullable=False),
        sa.Column("embedding_hash", sa.String(64), nullable=False),
        sa.Column(
            "model_name",
            sa.String(50),
            nullable=False,
            server_default="buffalo_l",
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

    op.create_table(
        "face_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id", ondelete="SET NULL"),
        ),
        sa.Column("student_name", sa.String(100)),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column(
            "actor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("actor_name", sa.String(100)),
        sa.Column("detail", sa.JSON()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_face_audit_logs_student_id", "face_audit_logs", ["student_id"])
    op.create_index("ix_face_audit_logs_created_at", "face_audit_logs", ["created_at"])

    op.add_column(
        "daily_attendances",
        sa.Column("recording_source", sa.String(10), nullable=True),
    )
    op.add_column(
        "daily_attendances",
        sa.Column("face_similarity", sa.Float(), nullable=True),
    )


def downgrade():
    op.drop_column("daily_attendances", "face_similarity")
    op.drop_column("daily_attendances", "recording_source")

    op.drop_index("ix_face_audit_logs_created_at", table_name="face_audit_logs")
    op.drop_index("ix_face_audit_logs_student_id", table_name="face_audit_logs")
    op.drop_table("face_audit_logs")

    op.drop_index("ix_student_faces_embedding_hnsw", table_name="student_faces")
    op.drop_index("ix_student_faces_student_id", table_name="student_faces")
    op.drop_table("student_faces")
    # The vector extension is intentionally left installed: other features may
    # depend on it and dropping it requires elevated privileges.
