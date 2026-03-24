import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import ForeignKey, Boolean, DateTime, Enum, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from app.config import settings
from app.database import Base


class EmbeddingSourceType(str, PyEnum):
    auto_detection = "auto_detection"
    user_example = "user_example"


class ObjectEmbedding(Base):
    __tablename__ = "object_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    object_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("objects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    embedding: Mapped[list[float]] = mapped_column(
        Vector(settings.EMBEDDING_DIM), nullable=False
    )
    source_type: Mapped[EmbeddingSourceType] = mapped_column(
        Enum(EmbeddingSourceType, name="embedding_source_type"),
        nullable=False,
        default=EmbeddingSourceType.auto_detection,
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    object: Mapped["Object"] = relationship(  # noqa: F821
        "Object", back_populates="embeddings", lazy="select"
    )

    def __repr__(self) -> str:
        return (
            f"<ObjectEmbedding id={self.id} object_id={self.object_id} "
            f"source={self.source_type} primary={self.is_primary}>"
        )
