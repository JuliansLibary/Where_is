import uuid
from datetime import datetime

from sqlalchemy import String, Boolean, Integer, ForeignKey, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Object(Base):
    __tablename__ = "objects"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_name: Mapped[str | None] = mapped_column(
        String(255), nullable=True, index=True,
        comment="User-given name, e.g. 'Julians Schlüssel'"
    )
    auto_label: Mapped[str | None] = mapped_column(
        String(100), nullable=True, index=True,
        comment="Detected class label from vision model, e.g. 'key', 'plate'"
    )
    category_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    track_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        comment="Current tracker ID from the vision pipeline"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    category: Mapped["Category | None"] = relationship(  # noqa: F821
        "Category", back_populates="objects", lazy="select"
    )
    embeddings: Mapped[list["ObjectEmbedding"]] = relationship(  # noqa: F821
        "ObjectEmbedding", back_populates="object", cascade="all, delete-orphan", lazy="select"
    )
    observations: Mapped[list["ObjectObservation"]] = relationship(  # noqa: F821
        "ObjectObservation", back_populates="object", cascade="all, delete-orphan", lazy="select"
    )

    def __repr__(self) -> str:
        label = self.user_name or self.auto_label or str(self.id)
        return f"<Object id={self.id} label={label!r} active={self.is_active}>"
