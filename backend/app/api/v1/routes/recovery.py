import json
import os
import time
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import asyncpg

from app.db.session import get_db
from app.models.packet import TelemetryPacket, PacketStatus
from app.models.recovery import RecoveryEvent, RecoveryMethod
from app.models.mission import Mission
from app.models.embedding import Embedding
from app.models.chat import ChatMessage
from app.ml.retrieval import find_similar_packets
from app.ml.explanation import generate_explanation
from app.ml.reliability import adjust_confidence
from app.schemas.recovery import (
    RecoveryRequest,
    RecoveryResponse,
    BatchRecoveryRequest,
    BatchRecoveryResponse,
)
from app.ml.inference import recovery_engine
from app.ml.model import CORRUPTION_TYPES

router = APIRouter()

_RAG_DB_URL = os.getenv("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")


@router.get("/corruption-types")
async def list_corruption_types():
    """List all corruption types the model was trained to recover from."""
    return {"corruption_types": CORRUPTION_TYPES}


@router.post("", response_model=RecoveryResponse)
async def recover_packet(
    request: RecoveryRequest,
    db: AsyncSession = Depends(get_db),
):
    """Recover a single corrupted telemetry packet using the trained model, enriched with RAG context."""
    if request.corruption_type not in CORRUPTION_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown corruption_type. Must be one of: {CORRUPTION_TYPES}"
        )

    corrupted_dict = request.corrupted_data.model_dump()

    print("DEBUG: starting model recovery...", flush=True)
    t0 = time.perf_counter()
    result = recovery_engine.recover(
        corrupted_data=corrupted_dict,
        corruption_type=request.corruption_type,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000
    print(f"DEBUG: model recovery done in {elapsed_ms:.1f}ms", flush=True)

    # Apply rule-based reliability adjustment based on measured accuracy
    # per corruption type, since the model's own confidence head is not
    # well-calibrated for structural/extreme-magnitude corruptions.
    adjusted_confidence, reliability, reliability_warning = adjust_confidence(
        result["overall_confidence"], request.corruption_type
    )
    result["overall_confidence"] = adjusted_confidence
    print(f"DEBUG: reliability tier = {reliability}, adjusted confidence = {adjusted_confidence:.2%}", flush=True)

    print("DEBUG: opening RAG connection...", flush=True)
    rag_conn = await asyncpg.connect(_RAG_DB_URL)
    print("DEBUG: RAG connection opened, starting similarity search...", flush=True)
    try:
        similar_packets = await find_similar_packets(
            rag_conn,
            query_data=result["recovered"],
            top_k=5,
        )
        print("DEBUG: similarity search done", flush=True)
    finally:
        await rag_conn.close()
        print("DEBUG: RAG connection closed", flush=True)

    print("DEBUG: starting explanation generation...", flush=True)
    explanation = None
    if not request.skip_explanation:
        try:
            explanation = await generate_explanation(
                corrupted_data=corrupted_dict,
                recovered_data=result["recovered"],
                confidence=result["confidence"],
                overall_confidence=result["overall_confidence"],
                corruption_type=request.corruption_type,
                similar_packets=similar_packets,
            )
            print("DEBUG: explanation done", flush=True)
        except Exception as e:
            explanation = f"(explanation generation failed: {e})"
            print(f"DEBUG: explanation failed: {e}", flush=True)
    else:
        print("DEBUG: explanation skipped", flush=True)

    recovery_event_id = None

    if request.packet_id:
        packet = await db.get(TelemetryPacket, request.packet_id)
        if not packet:
            raise HTTPException(status_code=404, detail="Packet not found")

        packet.recovered_data = json.dumps(result["recovered"])
        packet.confidence_score = result["overall_confidence"]
        packet.status = PacketStatus.RECOVERED
        packet.corruption_type = request.corruption_type

        event = RecoveryEvent(
            id=uuid.uuid4(),
            packet_id=packet.id,
            method=RecoveryMethod.DENOISING_AE,
            confidence=result["overall_confidence"],
            rag_used=True,
            output_data=json.dumps(result["recovered"]),
            explanation=explanation,
            retrieved_context=json.dumps(similar_packets),
            inference_time_ms=elapsed_ms,
        )
        db.add(event)
        await db.commit()
        await db.refresh(event)
        recovery_event_id = event.id

    return RecoveryResponse(
        recovered=result["recovered"],
        confidence=result["confidence"],
        overall_confidence=result["overall_confidence"],
        corruption_type_used=result["corruption_type_used"],
        inference_time_ms=elapsed_ms,
        recovery_event_id=recovery_event_id,
        explanation=explanation,
        similar_packets_count=len(similar_packets),
        reliability=reliability,
        reliability_warning=reliability_warning,
    )


@router.post("/batch", response_model=BatchRecoveryResponse)
async def recover_batch(request: BatchRecoveryRequest):
    """Recover multiple corrupted telemetry packets in a single batched inference call."""
    if not request.packets:
        raise HTTPException(status_code=400, detail="No packets provided")

    corrupted_list = [p.corrupted_data.model_dump() for p in request.packets]
    corruption_types = [p.corruption_type for p in request.packets]

    t0 = time.perf_counter()
    results = recovery_engine.recover_batch(corrupted_list, corruption_types)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    per_packet_ms = elapsed_ms / len(results)

    responses = []
    for r, ctype in zip(results, corruption_types):
        adjusted_confidence, reliability, reliability_warning = adjust_confidence(
            r["overall_confidence"], ctype
        )
        responses.append(
            RecoveryResponse(
                recovered=r["recovered"],
                confidence=r["confidence"],
                overall_confidence=adjusted_confidence,
                corruption_type_used=r["corruption_type_used"],
                inference_time_ms=per_packet_ms,
                reliability=reliability,
                reliability_warning=reliability_warning,
            )
        )

    return BatchRecoveryResponse(results=responses, total=len(responses))


@router.get("/packet/{packet_id}")
async def get_packet_recovery(
    packet_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get recovery history for a specific packet."""
    packet = await db.get(TelemetryPacket, packet_id)
    if not packet:
        raise HTTPException(status_code=404, detail="Packet not found")

    result = await db.execute(
        select(RecoveryEvent)
        .where(RecoveryEvent.packet_id == packet_id)
        .order_by(RecoveryEvent.created_at.desc())
    )
    events = result.scalars().all()

    return {
        "packet_id": str(packet.id),
        "status": packet.status,
        "confidence_score": packet.confidence_score,
        "raw_data": json.loads(packet.raw_data) if packet.raw_data else None,
        "corrupted_data": json.loads(packet.corrupted_data) if packet.corrupted_data else None,
        "recovered_data": json.loads(packet.recovered_data) if packet.recovered_data else None,
        "recovery_events": [
            {
                "id": str(e.id),
                "method": e.method,
                "confidence": e.confidence,
                "explanation": e.explanation,
                "inference_time_ms": e.inference_time_ms,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
    }