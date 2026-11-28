"""Portable embedding column for face templates.

PostgreSQL stores face embeddings with the pgvector ``vector`` type (the
extension is created by migration 0010). Other dialects -- SQLite is used by
the unit tests -- fall back to JSON so the whole schema remains creatable.

Vectors are exchanged as plain ``list[float]``. The PostgreSQL bind processor
renders the pgvector text representation, so no psycopg adapter registration
is required on every pooled connection.
"""

from sqlalchemy import JSON, Float
from sqlalchemy.types import TypeDecorator, UserDefinedType

EMBEDDING_DIM = 128


class PgVector(UserDefinedType):
    """Minimal pgvector type: text in, list out, cosine distance operator."""

    cache_ok = True

    def __init__(self, dim: int = EMBEDDING_DIM):
        self.dim = dim

    def get_col_spec(self, **kw) -> str:
        return f"vector({self.dim})"

    def bind_processor(self, dialect):
        def process(value):
            if value is None:
                return None
            return "[" + ",".join(f"{float(item):.8g}" for item in value) + "]"

        return process

    def result_processor(self, dialect, coltype):
        def process(value):
            if value is None:
                return None
            if isinstance(value, str):
                body = value.strip()
                if body.startswith("["):
                    body = body[1:]
                if body.endswith("]"):
                    body = body[:-1]
                return [float(item) for item in body.split(",") if item.strip()]
            return [float(item) for item in value]

        return process

    class comparator_factory(UserDefinedType.Comparator):
        def cosine_distance(self, other):
            return self.expr.op("<=>", return_type=Float)(other)


class EmbeddingType(TypeDecorator):
    """``vector(128)`` on PostgreSQL, ``JSON`` everywhere else."""

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int = EMBEDDING_DIM):
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PgVector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return [float(item) for item in value]

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return [float(item) for item in value]

    class comparator_factory(TypeDecorator.Comparator):
        def cosine_distance(self, other):
            return self.expr.op("<=>", return_type=Float)(other)
