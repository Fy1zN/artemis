import json
import csv
import random
import math
import struct
import asyncio
import asyncpg
from pathlib import Path
from datetime import datetime, timezone
from copy import deepcopy

import os
from dotenv import load_dotenv

load_dotenv()
DB_URL = os.getenv("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")

DATA_DIR = Path(__file__).parent.parent / "data"

NUMERIC_FIELDS = [
    "x_km", "y_km", "z_km",
    "vx_km_s", "vy_km_s", "vz_km_s",
    "light_time_s", "range_km", "range_rate_km_s",
    "julian_date"
]

#  50 corruption functions 

def corrupt_bit_flip_single(data: dict) -> tuple[dict, str]:
    """Flip a single random bit in one numeric field."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    val = float(d.get(field, 0))
    packed = struct.pack("d", val)
    ba = bytearray(packed)
    idx = random.randint(0, 7)
    bit = random.randint(0, 7)
    ba[idx] ^= (1 << bit)
    try:
        new_val = struct.unpack("d", bytes(ba))[0]
        if math.isfinite(new_val):
            d[field] = new_val
    except Exception:
        d[field] = val * 1.1
    return d, "bit_flip_single"

def corrupt_bit_flip_burst(data: dict) -> tuple[dict, str]:
    """Flip multiple bits across multiple fields."""
    d = deepcopy(data)
    fields = random.sample(NUMERIC_FIELDS, k=random.randint(2, 4))
    for field in fields:
        val = float(d.get(field, 0))
        packed = struct.pack("d", val)
        ba = bytearray(packed)
        for _ in range(random.randint(2, 5)):
            idx = random.randint(0, 7)
            bit = random.randint(0, 7)
            ba[idx] ^= (1 << bit)
        try:
            new_val = struct.unpack("d", bytes(ba))[0]
            d[field] = new_val if math.isfinite(new_val) else val * 1.5
        except Exception:
            d[field] = val * 1.5
    return d, "bit_flip_burst"

def corrupt_gaussian_noise_low(data: dict) -> tuple[dict, str]:
    """Add low Gaussian noise (0.1% std)."""
    d = deepcopy(data)
    for field in NUMERIC_FIELDS:
        val = float(d.get(field, 0))
        if val != 0:
            d[field] = val + random.gauss(0, abs(val) * 0.001)
    return d, "gaussian_noise_low"

def corrupt_gaussian_noise_medium(data: dict) -> tuple[dict, str]:
    """Add medium Gaussian noise (1% std)."""
    d = deepcopy(data)
    for field in NUMERIC_FIELDS:
        val = float(d.get(field, 0))
        if val != 0:
            d[field] = val + random.gauss(0, abs(val) * 0.01)
    return d, "gaussian_noise_medium"

def corrupt_gaussian_noise_high(data: dict) -> tuple[dict, str]:
    """Add high Gaussian noise (10% std)."""
    d = deepcopy(data)
    for field in NUMERIC_FIELDS:
        val = float(d.get(field, 0))
        if val != 0:
            d[field] = val + random.gauss(0, abs(val) * 0.1)
    return d, "gaussian_noise_high"

def corrupt_signal_dropout_single(data: dict) -> tuple[dict, str]:
    """Zero out a single field."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = 0.0
    return d, "signal_dropout_single"

def corrupt_signal_dropout_multi(data: dict) -> tuple[dict, str]:
    """Zero out multiple fields."""
    d = deepcopy(data)
    fields = random.sample(NUMERIC_FIELDS, k=random.randint(2, 5))
    for field in fields:
        d[field] = 0.0
    return d, "signal_dropout_multi"

def corrupt_signal_dropout_position(data: dict) -> tuple[dict, str]:
    """Zero out all position fields."""
    d = deepcopy(data)
    for field in ["x_km", "y_km", "z_km"]:
        d[field] = 0.0
    return d, "signal_dropout_position"

def corrupt_signal_dropout_velocity(data: dict) -> tuple[dict, str]:
    """Zero out all velocity fields."""
    d = deepcopy(data)
    for field in ["vx_km_s", "vy_km_s", "vz_km_s"]:
        d[field] = 0.0
    return d, "signal_dropout_velocity"

def corrupt_sign_flip_single(data: dict) -> tuple[dict, str]:
    """Flip sign of one field."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = -float(d.get(field, 0))
    return d, "sign_flip_single"

def corrupt_sign_flip_multi(data: dict) -> tuple[dict, str]:
    """Flip signs of multiple fields."""
    d = deepcopy(data)
    fields = random.sample(NUMERIC_FIELDS, k=random.randint(2, 4))
    for field in fields:
        d[field] = -float(d.get(field, 0))
    return d, "sign_flip_multi"

def corrupt_sign_flip_all(data: dict) -> tuple[dict, str]:
    """Flip signs of all numeric fields."""
    d = deepcopy(data)
    for field in NUMERIC_FIELDS:
        d[field] = -float(d.get(field, 0))
    return d, "sign_flip_all"

def corrupt_decimal_shift_up(data: dict) -> tuple[dict, str]:
    """Multiply field by 10."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = float(d.get(field, 0)) * 10.0
    return d, "decimal_shift_up"

def corrupt_decimal_shift_down(data: dict) -> tuple[dict, str]:
    """Divide field by 10."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = float(d.get(field, 0)) / 10.0
    return d, "decimal_shift_down"

def corrupt_decimal_shift_large(data: dict) -> tuple[dict, str]:
    """Multiply field by 1000."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = float(d.get(field, 0)) * 1000.0
    return d, "decimal_shift_large"

def corrupt_overflow(data: dict) -> tuple[dict, str]:
    """Set field to extremely large value."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = float(d.get(field, 1)) * 1e15
    return d, "overflow"

def corrupt_underflow(data: dict) -> tuple[dict, str]:
    """Set field to extremely small value."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = float(d.get(field, 1)) * 1e-15
    return d, "underflow"

def corrupt_truncation_decimal(data: dict) -> tuple[dict, str]:
    """Truncate decimal precision."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = round(float(d.get(field, 0)), random.randint(0, 2))
    return d, "truncation_decimal"

def corrupt_truncation_field(data: dict) -> tuple[dict, str]:
    """Remove a field entirely."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d.pop(field, None)
    return d, "truncation_field"

def corrupt_truncation_multi_field(data: dict) -> tuple[dict, str]:
    """Remove multiple fields."""
    d = deepcopy(data)
    fields = random.sample(NUMERIC_FIELDS, k=random.randint(2, 3))
    for field in fields:
        d.pop(field, None)
    return d, "truncation_multi_field"

def corrupt_byte_swap(data: dict) -> tuple[dict, str]:
    """Swap bytes in a float field."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    val = float(d.get(field, 0))
    packed = struct.pack(">d", val)
    swapped = struct.pack("<d", struct.unpack(">d", packed)[0])
    try:
        new_val = struct.unpack("d", swapped)[0]
        d[field] = new_val if math.isfinite(new_val) else val * 2
    except Exception:
        d[field] = val * 2
    return d, "byte_swap"

def corrupt_duplicate_field(data: dict) -> tuple[dict, str]:
    """Duplicate a field value into another field."""
    d = deepcopy(data)
    src, dst = random.sample(NUMERIC_FIELDS, k=2)
    d[dst] = d.get(src, 0)
    return d, "duplicate_field"

def corrupt_swap_fields(data: dict) -> tuple[dict, str]:
    """Swap values of two fields."""
    d = deepcopy(data)
    f1, f2 = random.sample(NUMERIC_FIELDS, k=2)
    d[f1], d[f2] = d.get(f2, 0), d.get(f1, 0)
    return d, "swap_fields"

def corrupt_swap_xy(data: dict) -> tuple[dict, str]:
    """Swap X and Y position."""
    d = deepcopy(data)
    d["x_km"], d["y_km"] = d.get("y_km", 0), d.get("x_km", 0)
    return d, "swap_xy"

def corrupt_swap_xyz(data: dict) -> tuple[dict, str]:
    """Rotate X->Y->Z->X."""
    d = deepcopy(data)
    x, y, z = d.get("x_km", 0), d.get("y_km", 0), d.get("z_km", 0)
    d["x_km"], d["y_km"], d["z_km"] = y, z, x
    return d, "swap_xyz"

def corrupt_velocity_position_mix(data: dict) -> tuple[dict, str]:
    """Mix velocity into position field."""
    d = deepcopy(data)
    d["x_km"] = float(d.get("x_km", 0)) + float(d.get("vx_km_s", 0)) * 1e6
    return d, "velocity_position_mix"

def corrupt_constant_offset(data: dict) -> tuple[dict, str]:
    """Add large constant offset to a field."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    offset = random.choice([1e6, -1e6, 1e9, -1e9, 1e3, -1e3])
    d[field] = float(d.get(field, 0)) + offset
    return d, "constant_offset"

def corrupt_scale_error(data: dict) -> tuple[dict, str]:
    """Apply wrong unit scale to a field."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    scale = random.choice([1000.0, 0.001, 1852.0, 0.5144])
    d[field] = float(d.get(field, 0)) * scale
    return d, "scale_error"

def corrupt_quantization(data: dict) -> tuple[dict, str]:
    """Quantize to nearest integer."""
    d = deepcopy(data)
    fields = random.sample(NUMERIC_FIELDS, k=random.randint(1, 3))
    for field in fields:
        d[field] = float(int(float(d.get(field, 0))))
    return d, "quantization"

def corrupt_stuck_bit(data: dict) -> tuple[dict, str]:
    """Force a bit to always be 1 (stuck bit)."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    val = float(d.get(field, 0))
    packed = struct.pack("d", val)
    ba = bytearray(packed)
    idx = random.randint(0, 7)
    bit = random.randint(0, 7)
    ba[idx] |= (1 << bit)
    try:
        new_val = struct.unpack("d", bytes(ba))[0]
        d[field] = new_val if math.isfinite(new_val) else val
    except Exception:
        pass
    return d, "stuck_bit"

def corrupt_random_spike(data: dict) -> tuple[dict, str]:
    """Random spike — multiply by large random factor."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    spike = random.uniform(50, 500) * random.choice([-1, 1])
    d[field] = float(d.get(field, 0)) * spike
    return d, "random_spike"

def corrupt_gradual_drift(data: dict) -> tuple[dict, str]:
    """Gradual drift — small cumulative error."""
    d = deepcopy(data)
    drift = random.uniform(1.0001, 1.005)
    for field in ["x_km", "y_km", "z_km"]:
        d[field] = float(d.get(field, 0)) * drift
    return d, "gradual_drift"

def corrupt_phase_shift(data: dict) -> tuple[dict, str]:
    """Phase shift — rotate velocity vector."""
    d = deepcopy(data)
    angle = random.uniform(0.01, 0.5)
    vx = float(d.get("vx_km_s", 0))
    vy = float(d.get("vy_km_s", 0))
    d["vx_km_s"] = vx * math.cos(angle) - vy * math.sin(angle)
    d["vy_km_s"] = vx * math.sin(angle) + vy * math.cos(angle)
    return d, "phase_shift"

def corrupt_range_error(data: dict) -> tuple[dict, str]:
    """Wrong range value."""
    d = deepcopy(data)
    d["range_km"] = float(d.get("range_km", 0)) * random.uniform(0.5, 2.0)
    return d, "range_error"

def corrupt_light_time_error(data: dict) -> tuple[dict, str]:
    """Wrong light time calculation."""
    d = deepcopy(data)
    d["light_time_s"] = float(d.get("range_km", 0)) / random.uniform(250000, 350000)
    return d, "light_time_error"

def corrupt_julian_date_offset(data: dict) -> tuple[dict, str]:
    """Julian date with wrong offset."""
    d = deepcopy(data)
    offset = random.choice([0.5, -0.5, 1.0, -1.0, 365.0, -365.0])
    d["julian_date"] = float(d.get("julian_date", 0)) + offset
    return d, "julian_date_offset"

def corrupt_coordinate_frame_error(data: dict) -> tuple[dict, str]:
    """Wrong coordinate frame — negate Z (ecliptic vs equatorial)."""
    d = deepcopy(data)
    d["z_km"] = -float(d.get("z_km", 0))
    d["vz_km_s"] = -float(d.get("vz_km_s", 0))
    return d, "coordinate_frame_error"

def corrupt_mixed_units(data: dict) -> tuple[dict, str]:
    """Mix km and AU in position."""
    d = deepcopy(data)
    au_to_km = 149597870.7
    field = random.choice(["x_km", "y_km", "z_km"])
    d[field] = float(d.get(field, 0)) / au_to_km
    return d, "mixed_units"

def corrupt_telemetry_lag(data: dict) -> tuple[dict, str]:
    """Simulate wrong light-time correction."""
    d = deepcopy(data)
    lag_factor = random.uniform(0.8, 1.2)
    d["light_time_s"] = float(d.get("light_time_s", 0)) * lag_factor
    d["range_km"] = float(d.get("light_time_s", 0)) * 299792.458
    return d, "telemetry_lag"

def corrupt_partial_packet(data: dict) -> tuple[dict, str]:
    """Only keep some fields — simulate partial transmission."""
    d = deepcopy(data)
    keep = random.sample(NUMERIC_FIELDS, k=random.randint(3, 6))
    for field in NUMERIC_FIELDS:
        if field not in keep:
            d[field] = None
    return d, "partial_packet"

def corrupt_repeated_value(data: dict) -> tuple[dict, str]:
    """Repeat same value across all position or velocity fields."""
    d = deepcopy(data)
    group = random.choice([
        ["x_km", "y_km", "z_km"],
        ["vx_km_s", "vy_km_s", "vz_km_s"]
    ])
    val = float(d.get(group[0], 0))
    for field in group:
        d[field] = val
    return d, "repeated_value"

def corrupt_interleaved_noise(data: dict) -> tuple[dict, str]:
    """Alternating fields get noise."""
    d = deepcopy(data)
    for i, field in enumerate(NUMERIC_FIELDS):
        if i % 2 == 0:
            val = float(d.get(field, 0))
            d[field] = val + random.gauss(0, abs(val) * 0.05 + 1)
    return d, "interleaved_noise"

def corrupt_checksum_error(data: dict) -> tuple[dict, str]:
    """Simulate checksum error — corrupt last field."""
    d = deepcopy(data)
    d["range_rate_km_s"] = float(d.get("range_rate_km_s", 0)) + random.uniform(-100, 100)
    return d, "checksum_error"

def corrupt_encoding_error(data: dict) -> tuple[dict, str]:
    """ASCII/binary encoding mix — scramble mantissa."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    val = float(d.get(field, 0))
    mantissa_error = random.randint(1, 999) / 1000.0
    d[field] = val + mantissa_error
    return d, "encoding_error"

def corrupt_clock_skew(data: dict) -> tuple[dict, str]:
    """Clock skew — julian date off by small amount."""
    d = deepcopy(data)
    skew = random.uniform(-0.01, 0.01)
    d["julian_date"] = float(d.get("julian_date", 0)) + skew
    return d, "clock_skew"

def corrupt_antenna_noise(data: dict) -> tuple[dict, str]:
    """High-frequency noise on range rate."""
    d = deepcopy(data)
    d["range_rate_km_s"] = float(d.get("range_rate_km_s", 0)) + random.gauss(0, 0.5)
    d["light_time_s"] = float(d.get("light_time_s", 0)) + random.gauss(0, 0.1)
    return d, "antenna_noise"

def corrupt_cosmic_ray(data: dict) -> tuple[dict, str]:
    """Single field random cosmic ray spike."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = random.uniform(-1e12, 1e12)
    return d, "cosmic_ray"

def corrupt_nan_injection(data: dict) -> tuple[dict, str]:
    """Inject NaN-like value (use 999999.0 as sentinel)."""
    d = deepcopy(data)
    field = random.choice(NUMERIC_FIELDS)
    d[field] = 999999.0
    return d, "nan_injection"

def corrupt_combined_noise_dropout(data: dict) -> tuple[dict, str]:
    """Combine noise + dropout."""
    d, _ = corrupt_gaussian_noise_medium(data)
    d, _ = corrupt_signal_dropout_single(d)
    return d, "combined_noise_dropout"

def corrupt_combined_flip_scale(data: dict) -> tuple[dict, str]:
    """Combine sign flip + scale error."""
    d, _ = corrupt_sign_flip_single(data)
    d, _ = corrupt_scale_error(d)
    return d, "combined_flip_scale"


#  Registry of all 50 corruption functions 

CORRUPTION_FUNCTIONS = [
    corrupt_bit_flip_single,
    corrupt_bit_flip_burst,
    corrupt_gaussian_noise_low,
    corrupt_gaussian_noise_medium,
    corrupt_gaussian_noise_high,
    corrupt_signal_dropout_single,
    corrupt_signal_dropout_multi,
    corrupt_signal_dropout_position,
    corrupt_signal_dropout_velocity,
    corrupt_sign_flip_single,
    corrupt_sign_flip_multi,
    corrupt_sign_flip_all,
    corrupt_decimal_shift_up,
    corrupt_decimal_shift_down,
    corrupt_decimal_shift_large,
    corrupt_overflow,
    corrupt_underflow,
    corrupt_truncation_decimal,
    corrupt_truncation_field,
    corrupt_truncation_multi_field,
    corrupt_byte_swap,
    corrupt_duplicate_field,
    corrupt_swap_fields,
    corrupt_swap_xy,
    corrupt_swap_xyz,
    corrupt_velocity_position_mix,
    corrupt_constant_offset,
    corrupt_scale_error,
    corrupt_quantization,
    corrupt_stuck_bit,
    corrupt_random_spike,
    corrupt_gradual_drift,
    corrupt_phase_shift,
    corrupt_range_error,
    corrupt_light_time_error,
    corrupt_julian_date_offset,
    corrupt_coordinate_frame_error,
    corrupt_mixed_units,
    corrupt_telemetry_lag,
    corrupt_partial_packet,
    corrupt_repeated_value,
    corrupt_interleaved_noise,
    corrupt_checksum_error,
    corrupt_encoding_error,
    corrupt_clock_skew,
    corrupt_antenna_noise,
    corrupt_cosmic_ray,
    corrupt_nan_injection,
    corrupt_combined_noise_dropout,
    corrupt_combined_flip_scale,
]

assert len(CORRUPTION_FUNCTIONS) == 50, f"Expected 50, got {len(CORRUPTION_FUNCTIONS)}"


#  Main engine 

async def run_corruption_engine():
    conn = await asyncpg.connect(DB_URL)

    print("Fetching clean packets from DB...")
    rows = await conn.fetch("""
        SELECT id, mission_id, raw_data
        FROM telemetry_packets
        WHERE status = 'received'
        AND corruption_type = 'none'
        ORDER BY mission_id, sequence_number
    """)

    print(f"Found {len(rows)} clean packets")
    print(f"Generating {len(rows) * 50:,} corrupted pairs...\n")

    total = 0
    batch = []
    BATCH_SIZE = 500

    for row in rows:
        clean_id = row["id"]
        mission_id = row["mission_id"]
        try:
            clean_data = json.loads(row["raw_data"])
        except Exception:
            continue

        for corrupt_fn in CORRUPTION_FUNCTIONS:
            try:
                corrupted_data, corruption_type = corrupt_fn(clean_data)
                corruption_rate = random.uniform(0.01, 0.99)

                batch.append((
                    mission_id,
                    json.dumps(clean_data),
                    json.dumps(corrupted_data),
                    corruption_type,
                    corruption_rate,
                    "corrupted",
                    None,   
                    None,   
                ))
            except Exception as e:
                continue

            if len(batch) >= BATCH_SIZE:
                await conn.executemany("""
                    INSERT INTO telemetry_packets (
                        mission_id, raw_data, corrupted_data,
                        corruption_type, corruption_rate,
                        status, sequence_number, packet_size_bytes
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """, batch)
                total += len(batch)
                batch.clear()
                print(f"  Inserted {total:,} corrupted packets...", end="\r")

    # flush remaining
    if batch:
        await conn.executemany("""
            INSERT INTO telemetry_packets (
                mission_id, raw_data, corrupted_data,
                corruption_type, corruption_rate,
                status, sequence_number, packet_size_bytes
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        """, batch)
        total += len(batch)

    await conn.close()

    print(f"\n\nDone! ")
    print(f"Total corrupted packets generated: {total:,}")
    print(f"Total training pairs available:    {total:,}")
    print(f"  (each pair = 1 clean + 1 corrupted)")


if __name__ == "__main__":
    asyncio.run(run_corruption_engine())