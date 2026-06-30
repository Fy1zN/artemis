import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

import asyncio
import json
import uuid
import asyncpg
from dotenv import load_dotenv

load_dotenv()

from app.ml.embeddings import packet_to_text, embed_texts_batch
from pgvector.asyncpg import register_vector

DB_URL = os.getenv("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")
BATCH_SIZE = 100  # packets per Ollama call


def vector_to_pg(vec: list[float]) -> str:
    """Convert a Python list of floats to pgvector's string literal format."""
    return "[" + ",".join(str(v) for v in vec) + "]"


async def generate_all_embeddings():
    conn = await asyncpg.connect(DB_URL)
    await register_vector(conn)

    print("Fetching clean packets without embeddings...")
    rows = await conn.fetch("""
        SELECT tp.id, tp.raw_data, m.name AS mission_name
        FROM telemetry_packets tp
        JOIN missions m ON m.id = tp.mission_id
        LEFT JOIN embeddings e ON e.packet_id = tp.id
        WHERE tp.status = 'received'
        AND e.id IS NULL
        ORDER BY tp.id
    """)

    total = len(rows)
    print(f"Found {total:,} packets needing embeddings\n")

    if total == 0:
        print("Nothing to do — all packets already embedded.")
        await conn.close()
        return

    done = 0
    failed = 0

    for i in range(0, total, BATCH_SIZE):
        batch = rows[i:i + BATCH_SIZE]

        texts = []
        packet_ids = []
        for row in batch:
            try:
                data = json.loads(row["raw_data"])
            except Exception:
                continue
            text = packet_to_text(data, row["mission_name"])
            texts.append(text)
            packet_ids.append(row["id"])

        if not texts:
            continue

        try:
            embeddings = await embed_texts_batch(texts)
        except Exception as e:
            print(f"    Batch {i}-{i+len(batch)} failed: {e}")
            failed += len(batch)
            continue

        insert_data = [
            (uuid.uuid4(), packet_ids[j], vector_to_pg(embeddings[j]))
            for j in range(len(packet_ids))
        ]

        await conn.executemany("""
            INSERT INTO embeddings (id, packet_id, embedding)
            VALUES ($1, $2, $3)
            ON CONFLICT (packet_id) DO NOTHING
        """, insert_data)

        done += len(insert_data)
        print(f"  Embedded {done:,}/{total:,} packets...", end="\r")

    await conn.close()

    print(f"\n\nDone! ")
    print(f"Embeddings created: {done:,}")
    print(f"Failed:             {failed:,}")


if __name__ == "__main__":
    asyncio.run(generate_all_embeddings())