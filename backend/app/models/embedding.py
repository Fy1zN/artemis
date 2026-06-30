import uuid
from datetime import datetime
from sqlalchemy import ForeignKey, DateTime, func, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from pgvector.sqlalchemy import Vector
from app.db.base import Base

EMBEDDING_DIM = 768

class Embedding(Base):
    __tablename__ = "embeddings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    packet_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("telemetry_packets.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    packet: Mapped["TelemetryPacket"] = relationship(back_populates="embedding")

    def __repr__(self) -> str:
        return f"<Embedding packet={self.packet_id}>"