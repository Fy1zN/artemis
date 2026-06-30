import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

import asyncio
import json
import httpx
from dotenv import load_dotenv
import asyncpg

load_dotenv()

DB_URL = os.getenv("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")
API_URL = "http://localhost:8000/api/v1/recovery"

# A representative sample across different corruption categories
SAMPLE_TYPES = [
    "bit_flip_single", "bit_flip_burst",
    "gaussian_noise_low", "gaussian_noise_medium", "gaussian_noise_high",
    "signal_dropout_single", "signal_dropout_multi",
    "signal_dropout_position", "signal_dropout_velocity",
    "sign_flip_single", "sign_flip_multi", "sign_flip_all",
    "decimal_shift_up", "decimal_shift_down", "decimal_shift_large",
    "overflow", "underflow", "truncation_decimal",
    "truncation_field", "truncation_multi_field", "byte_swap",
    "duplicate_field", "swap_fields", "swap_xy", "swap_xyz",
    "velocity_position_mix", "constant_offset", "scale_error",
    "quantization", "stuck_bit", "random_spike", "gradual_drift",
    "phase_shift", "range_error", "light_time_error",
    "julian_date_offset", "coordinate_frame_error", "mixed_units",
    "telemetry_lag", "partial_packet", "repeated_value",
    "interleaved_noise", "checksum_error", "encoding_error",
    "clock_skew", "antenna_noise", "cosmic_ray", "nan_injection",
    "combined_noise_dropout", "combined_flip_scale",
]


async def get_sample_pair(conn: asyncpg.Connection, corruption_type: str) -> dict | None:
    row = await conn.fetchrow("""
        SELECT raw_data, corrupted_data, corruption_type
        FROM telemetry_packets
        WHERE status = 'corrupted'
        AND corruption_type = $1
        ORDER BY RANDOM()
        LIMIT 1
    """, corruption_type)
    return dict(row) if row else None


async def test_one(client: httpx.AsyncClient, sample: dict) -> dict:
    clean = json.loads(sample["raw_data"])
    corrupted = json.loads(sample["corrupted_data"])
    corruption_type = sample["corruption_type"]

    payload = {
        "corrupted_data": corrupted,
        "corruption_type": corruption_type,
        "skip_explanation": True,
    }

    t0 = asyncio.get_event_loop().time()
    response = await client.post(API_URL, json=payload, timeout=100.0)
    elapsed = asyncio.get_event_loop().time() - t0

    response.raise_for_status()
    result = response.json()

    # Compare recovered vs actual clean values
    field_errors = {}
    for field, true_val in clean.items():
        if field in ("mission", "spacecraft"):
            continue
        try:
            true_val = float(true_val)
            recovered_val = result["recovered"].get(field)
            if recovered_val is not None and true_val != 0:
                pct_error = abs((recovered_val - true_val) / true_val) * 100
                field_errors[field] = pct_error
        except (ValueError, TypeError, ZeroDivisionError):
            continue

    avg_error = sum(field_errors.values()) / len(field_errors) if field_errors else None

    return {
        "corruption_type": corruption_type,
        "overall_confidence": result["overall_confidence"],
        "avg_pct_error": avg_error,
        "field_errors": field_errors,
        "time_s": elapsed,
    }


async def main():
    conn = await asyncpg.connect(DB_URL)

    print(f"Testing {len(SAMPLE_TYPES)} corruption types against live API...\n")
    print(f"{'Corruption Type':<28} {'Confidence':>11} {'Avg Error %':>12} {'Time':>7}")
    print("-" * 64)

    async with httpx.AsyncClient() as client:
        for ctype in SAMPLE_TYPES:
            sample = await get_sample_pair(conn, ctype)
            if not sample:
                print(f"{ctype:<28} {'NO DATA':>11}")
                continue

            try:
                result = await test_one(client, sample)
                err_str = f"{result['avg_pct_error']:.2f}%" if result['avg_pct_error'] is not None else "N/A"
                print(f"{result['corruption_type']:<28} {result['overall_confidence']:>10.1%} {err_str:>12} {result['time_s']:>6.2f}s")
            except Exception as e:
                print(f"{ctype:<28} {'FAILED':>11}  ({e})")

    await conn.close()
    print("\nDone!")


if __name__ == "__main__":
    asyncio.run(main())