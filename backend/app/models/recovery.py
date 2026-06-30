import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import String, Float, Boolean, ForeignKey, Text, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.db.base import Base

class RecoveryMethod(str, PyEnum):
    DENOISING_AE = "denoising_ae"
    RAG = "rag"
    COMBINED = "combined"

class RecoveryEvent(Base):
    __tablename__ = "recovery_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    packet_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("telemetry_packets.id", ondelete="CASCADE"), nullable=False, index=True)
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    rag_used: Mapped[bool] = mapped_column(Boolean, default=False)
    output_data: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_context: Mapped[str | None] = mapped_column(Text, nullable=True)
    inference_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    packet: Mapped["TelemetryPacket"] = relationship(back_populates="recovery_events")

    def __repr__(self) -> str:
        return f"<RecoveryEvent {self.method} conf={self.confidence:.2f}>"