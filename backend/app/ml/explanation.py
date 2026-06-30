import httpx
import json

OLLAMA_BASE_URL = "http://localhost:11434"
INFERENCE_MODEL = "qwen3:8b"


def safe_float(val) -> float:
    try:
        return float(val) if val is not None else 0.0
    except (ValueError, TypeError):
        return 0.0


def build_explanation_prompt(
    corrupted_data: dict,
    recovered_data: dict,
    confidence: dict,
    overall_confidence: float,
    corruption_type: str,
    similar_packets: list[dict],
) -> str:
    similar_lines = []
    for p in similar_packets[:2]:
        x = safe_float(p["data"].get("x_km"))
        y = safe_float(p["data"].get("y_km"))
        similar_lines.append(
            f"  - {p['mission_name']} (sim {p['similarity']:.2f}): x={x:.0f}, y={y:.0f}"
        )
    similar_text = "\n".join(similar_lines)

    low_conf_fields = [k for k, v in confidence.items() if v < 0.97]
    low_conf_text = ", ".join(low_conf_fields) if low_conf_fields else "none"

    return f"""You are a spacecraft telemetry analyst. A corrupted telemetry packet was recovered by an AI model. In 2 short sentences, explain what likely went wrong and whether to trust the recovery.

Corruption type: {corruption_type}
Overall confidence: {overall_confidence:.0%}
Lower-confidence fields: {low_conf_text}

Similar historical packets:
{similar_text}

Answer in 2 sentences max."""


async def generate_explanation(
    corrupted_data: dict,
    recovered_data: dict,
    confidence: dict,
    overall_confidence: float,
    corruption_type: str,
    similar_packets: list[dict],
) -> str:
    prompt = build_explanation_prompt(
        corrupted_data, recovered_data, confidence,
        overall_confidence, corruption_type, similar_packets
    )

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": INFERENCE_MODEL,
                "prompt": prompt,
                "stream": False,
            },
        )
        response.raise_for_status()
        data = response.json()
        return data.get("response", "").strip()