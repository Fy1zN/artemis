from pydantic import BaseModel, Field
from typing import Optional
import uuid


class TelemetryFields(BaseModel):
    x_km: Optional[float] = None
    y_km: Optional[float] = None
    z_km: Optional[float] = None
    vx_km_s: Optional[float] = None
    vy_km_s: Optional[float] = None
    vz_km_s: Optional[float] = None
    light_time_s: Optional[float] = None
    range_km: Optional[float] = None
    range_rate_km_s: Optional[float] = None
    julian_date: Optional[float] = None


class RecoveryRequest(BaseModel):
    corrupted_data: TelemetryFields = Field(..., description="Corrupted telemetry fields")
    corruption_type: str = Field(default="none", description="Known or suspected corruption type")
    mission_id: Optional[uuid.UUID] = Field(default=None, description="Optional mission to associate this recovery with")
    packet_id: Optional[uuid.UUID] = Field(default=None, description="Optional existing packet ID to update")
    skip_explanation: bool = Field(default=False, description="Skip LLM explanation generation for faster response")

class RecoveryResponse(BaseModel):
    recovered: TelemetryFields
    confidence: dict[str, float]
    overall_confidence: float
    corruption_type_used: str
    method: str = "denoising_ae"
    inference_time_ms: float
    recovery_event_id: Optional[uuid.UUID] = None
    explanation: Optional[str] = None
    similar_packets_count: Optional[int] = None
    reliability: Optional[str] = None
    reliability_warning: Optional[str] = None

class BatchRecoveryRequest(BaseModel):
    packets: list[RecoveryRequest]


class BatchRecoveryResponse(BaseModel):
    results: list[RecoveryResponse]
    total: int