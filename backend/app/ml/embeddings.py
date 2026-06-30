import json
import httpx
from typing import Optional

OLLAMA_BASE_URL = "http://localhost:11434"
EMBED_MODEL = "nomic-embed-text"
EMBED_DIM = 768


def packet_to_text(data: dict, mission_name: Optional[str] = None) -> str:
    """Convert a telemetry packet dict into a natural-language description for embedding."""

    def safe_float(val) -> float:
        try:
            return float(val) if val is not None else 0.0
        except (ValueError, TypeError):
            return 0.0

    x = safe_float(data.get('x_km'))
    y = safe_float(data.get('y_km'))
    z = safe_float(data.get('z_km'))
    vx = safe_float(data.get('vx_km_s'))
    vy = safe_float(data.get('vy_km_s'))
    vz = safe_float(data.get('vz_km_s'))
    range_km = safe_float(data.get('range_km'))
    range_rate = safe_float(data.get('range_rate_km_s'))
    light_time = safe_float(data.get('light_time_s'))
    julian_date = safe_float(data.get('julian_date'))

    mission_part = f"Mission: {mission_name}. " if mission_name else ""

    return (
        f"{mission_part}"
        f"Position: x={x:.2f} km, y={y:.2f} km, z={z:.2f} km. "
        f"Velocity: vx={vx:.4f} km/s, vy={vy:.4f} km/s, vz={vz:.4f} km/s. "
        f"Range: {range_km:.2f} km, range rate: {range_rate:.4f} km/s. "
        f"Light time: {light_time:.2f} s. "
        f"Julian date: {julian_date:.4f}."
    )


async def embed_text(text: str) -> list[float]:
    """Get a single embedding vector from Ollama."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{OLLAMA_BASE_URL}/api/embed",
            json={"model": EMBED_MODEL, "input": text},
        )
        response.raise_for_status()
        data = response.json()
        return data["embeddings"][0]


async def embed_texts_batch(texts: list[str]) -> list[list[float]]:
    """Get embeddings for multiple texts in one Ollama call."""
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{OLLAMA_BASE_URL}/api/embed",
            json={"model": EMBED_MODEL, "input": texts},
        )
        response.raise_for_status()
        data = response.json()
        return data["embeddings"]


async def embed_packet(data: dict, mission_name: Optional[str] = None) -> list[float]:
    """Embed a single telemetry packet."""
    text = packet_to_text(data, mission_name)
    return await embed_text(text)