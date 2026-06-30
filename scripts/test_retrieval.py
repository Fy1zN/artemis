import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

import asyncio
import asyncpg
from dotenv import load_dotenv

load_dotenv()

from app.ml.retrieval import find_similar_packets

DB_URL = os.getenv("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")


async def main():
    conn = await asyncpg.connect(DB_URL)

    # A sample query packet (similar to JWST near L2)
    query = {
        "x_km": 149960653.5,
        "y_km": -59665949.9,
        "z_km": -6858730.7,
        "vx_km_s": 5.23,
        "vy_km_s": 28.61,
        "vz_km_s": 3.00,
        "light_time_s": 538.8,
        "range_km": 161540290.2,
        "range_rate_km_s": -5.84,
        "julian_date": 2458849.5,
    }

    results = await find_similar_packets(conn, query, mission_name="OSIRIS-REx", top_k=5)

    print(f"\nTop {len(results)} similar packets:\n")
    for r in results:
        print(f"  Mission: {r['mission_name']:<25} Similarity: {r['similarity']:.4f}")
        print(f"    x={r['data'].get('x_km')}, y={r['data'].get('y_km')}, z={r['data'].get('z_km')}")
        print()

    await conn.close()


if __name__ == "__main__":
    asyncio.run(main())