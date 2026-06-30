import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import String, DateTime, Enum, Text, Float, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.db.base import Base

class MissionStatus(str, PyEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    LOST = "lost"

class Mission(Base):
    __tablename__ = "missions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    spacecraft: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[MissionStatus] = mapped_column(Enum(MissionStatus), default=MissionStatus.ACTIVE, nullable=False)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    signal_delay_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    launched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    packets: Mapped[list["TelemetryPacket"]] = relationship(back_populates="mission")

    def __repr__(self) -> str:
        return f"<Mission {self.name}>"