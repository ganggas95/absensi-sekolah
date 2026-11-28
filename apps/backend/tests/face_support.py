"""Small deterministic helpers shared by the face tests."""

from __future__ import annotations

import math
from io import BytesIO
from uuid import uuid4

from PIL import Image

from app.models import Role, User


def make_user(role: Role, name: str) -> User:
    return User(
        id=uuid4(),
        username=f"{name.lower().replace(' ', '-')}-{uuid4().hex[:6]}",
        hashed_password="unused",
        full_name=name,
        role=role,
    )


def image_bytes(color: tuple[int, int, int], size: tuple[int, int] = (96, 96)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format="JPEG", quality=92)
    return buffer.getvalue()


def unit_vector(index: int = 0, dim: int = 128) -> list[float]:
    values = [0.0] * dim
    values[index] = 1.0
    return values


def rotated_vector(cosine: float, index: int = 0, dim: int = 128) -> list[float]:
    """Unit vector whose dot product with ``unit_vector(index)`` is *cosine*."""

    values = [0.0] * dim
    values[index] = cosine
    values[index + 1] = math.sqrt(max(0.0, 1.0 - cosine * cosine))
    return values
