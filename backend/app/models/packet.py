import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import String, DateTime, Float, ForeignKey, Text, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.db.base import Base

class PacketStatus(str, PyEnum):
    RECEIVED = "received"
    CORRUPTED = "corrupted"
    RECOVERING = "recovering"
    RECOVERED = "recovered"
    FAILED = "failed"

class CorruptionType(str, PyEnum):
    BIT_FLIP = "bit_flip"
    BURST_ERROR = "burst_error"
    PACKET_LOSS = "packet_loss"
    INSERTION = "insertion"
    DELETION = "deletion"
    NONE = "none"

class TelemetryPacket(Base):
    __tablename__ = "telemetry_packets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    mission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_data: Mapped[str] = mapped_column(Text, nullable=False)
    corrupted_data: Mapped[str | None] = mapped_column(Text, nullable=True)
    recovered_data: Mapped[str | None] = mapped_column(Text, nullable=True)
    corruption_type: Mapped[str] = mapped_column(String(50), default=CorruptionType.NONE, nullable=False)
    corruption_rate: Mapped[float] = mapped_column(Float, default=0.0)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=PacketStatus.RECEIVED, nullable=False, index=True)
    sequence_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    packet_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    mission: Mapped["Mission"] = relationship(back_populates="packets")
    recovery_events: Mapped[list["RecoveryEvent"]] = relationship(back_populates="packet")
    embedding: Mapped["Embedding | None"] = relationship(back_populates="packet", uselist=False)
    chat_messages: Mapped[list["ChatMessage"]] = relationship(back_populates="packet_ref")

    def __repr__(self) -> str:
        return f"<TelemetryPacket {self.id} status={self.status}>"