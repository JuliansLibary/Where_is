import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Float, String, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ObjectObservation(Base):
    __tablename__ = "object_observations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    object_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("objects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    # Room-coordinate position (metres or arbitrary units after homography)
    position_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    position_y: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Image-coordinate bounding box
    bbox_x: Mapped[float | None] = mapped_column(Float, nullable=True, comment="left edge, pixels")
    bbox_y: Mapped[float | None] = mapped_column(Float, nullable=True, comment="top edge, pixels")
    bbox_w: Mapped[float | None] = mapped_column(Float, nullable=True, comment="width, pixels")
    bbox_h: Mapped[float | None] = mapped_column(Float, nullable=True, comment="height, pixels")

    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    camera_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cameras.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    snapshot_path: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Relationships
    object: Mapped["Object"] = relationship(  # noqa: F821
        "Object", back_populates="observations", lazy="select"
    )
    camera: Mapped["Camera | None"] = relationship(  # noqa: F821
        "Camera", back_populates="observations", lazy="select"
    )

    def __repr__(self) -> str:
        return (
            f"<ObjectObservation id={self.id} object_id={self.object_id} "
            f"ts={self.timestamp}>"
        )
