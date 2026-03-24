import uuid
from datetime import datetime

from sqlalchemy import String, Boolean, DateTime, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Camera(Base):
    __tablename__ = "cameras"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    rtsp_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    room_name: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    calibration_params: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="Homography matrix and other calibration data as JSON"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    observations: Mapped[list["ObjectObservation"]] = relationship(  # noqa: F821
        "ObjectObservation", back_populates="camera", lazy="select"
    )

    def __repr__(self) -> str:
        return f"<Camera id={self.id} name={self.name!r} room={self.room_name!r}>"
