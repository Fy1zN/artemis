import json
import asyncpg
from typing import Optional

from app.ml.embeddings import embed_text, packet_to_text


def vector_to_pg(vec: list[float]) -> str:
    """Convert a Python list of floats to pgvector's string literal format."""
    return "[" + ",".join(str(v) for v in vec) + "]"


async def find_similar_packets(
    conn: asyncpg.Connection,
    query_data: dict,
    mission_name: Optional[str] = None,
    top_k: int = 5,
    exclude_packet_id: Optional[str] = None,
) -> list[dict]:
    """
    Find the top_k most similar historical clean packets to the given
    (possibly corrupted) telemetry data, using cosine similarity over
    pgvector embeddings.
    """
    query_text = packet_to_text(query_data, mission_name)
    query_embedding = await embed_text(query_text)
    query_vec_str = vector_to_pg(query_embedding)

    exclude_clause = "AND tp.id != $3" if exclude_packet_id else ""
    params = [query_vec_str, top_k]
    if exclude_packet_id:
        params.append(exclude_packet_id)

    rows = await conn.fetch(f"""
        WITH query_vec AS (
            SELECT $1::vector(768) AS v
        )
        SELECT
            tp.id,
            tp.raw_data,
            m.name AS mission_name,
            1 - (e.embedding <=> qv.v) AS similarity
        FROM embeddings e
        JOIN telemetry_packets tp ON tp.id = e.packet_id
        JOIN missions m ON m.id = tp.mission_id
        CROSS JOIN query_vec qv
        WHERE tp.status = 'received'
        {exclude_clause}
        ORDER BY e.embedding <=> qv.v
        LIMIT $2
    """, *params)

    results = []
    for row in rows:
        try:
            data = json.loads(row["raw_data"])
        except Exception:
            data = {}
        results.append({
            "packet_id": str(row["id"]),
            "mission_name": row["mission_name"],
            "similarity": float(row["similarity"]),
            "data": data,
        })

    return results