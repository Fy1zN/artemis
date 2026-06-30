import json
import os
import random
import torch
import numpy as np
from torch.utils.data import Dataset, DataLoader
import asyncpg
from typing import Optional
from collections import defaultdict
from dotenv import load_dotenv

from app.ml.model import NUMERIC_FIELDS, CORRUPTION_TO_IDX

load_dotenv()
DB_URL = os.getenv("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")

# Will be populated at runtime by compute_and_cache_stats()
FIELD_STATS = {}


async def compute_and_cache_stats() -> dict:
    """Compute real mean/std from DB clean packets."""
    print("Computing field statistics from DB...")
    conn = await asyncpg.connect(DB_URL)
    rows = await conn.fetch("""
        SELECT raw_data FROM telemetry_packets
        WHERE status = 'received'
    """)
    await conn.close()

    field_vals = defaultdict(list)
    for row in rows:
        try:
            data = json.loads(row["raw_data"])
        except Exception:
            continue
        for field in NUMERIC_FIELDS:
            val = data.get(field)
            if val is not None:
                try:
                    v = float(val)
                    if np.isfinite(v):
                        field_vals[field].append(v)
                except Exception:
                    pass

    stats = {}
    for field in NUMERIC_FIELDS:
        vals = np.array(field_vals[field])
        stats[field] = {
            "mean": float(np.mean(vals)),
            "std":  float(np.std(vals) + 1e-8),
        }
        print(f"  {field:20s}  mean={stats[field]['mean']:.4e}  std={stats[field]['std']:.4e}")

    return stats


def normalize_fields(data: dict, stats: dict) -> np.ndarray:
    vec = []
    for field in NUMERIC_FIELDS:
        val = data.get(field)
        if val is None or val == "" or str(val) == "None":
            val = 0.0
        try:
            val = float(val)
        except (ValueError, TypeError):
            val = 0.0
        if not np.isfinite(val):
            val = 0.0
        s = stats[field]
        val = (val - s["mean"]) / (s["std"] + 1e-8)
        val = np.clip(val, -10.0, 10.0)
        vec.append(val)
    return np.array(vec, dtype=np.float32)


def denormalize_fields(vec: np.ndarray, stats: dict) -> dict:
    result = {}
    for i, field in enumerate(NUMERIC_FIELDS):
        s = stats[field]
        result[field] = float(vec[i]) * s["std"] + s["mean"]
    return result


class TelemetryDataset(Dataset):
    def __init__(self, records: list[dict], stats: dict):
        self.records = records
        self.stats = stats

    def __len__(self):
        return len(self.records)

    def __getitem__(self, idx):
        rec = self.records[idx]

        try:
            clean_dict = json.loads(rec["raw_data"])
        except Exception:
            clean_dict = {}

        corrupted_raw = rec.get("corrupted_data")
        if corrupted_raw:
            try:
                corrupted_dict = json.loads(corrupted_raw)
            except Exception:
                corrupted_dict = clean_dict
        else:
            corrupted_dict = clean_dict

        clean     = normalize_fields(clean_dict,     self.stats)
        corrupted = normalize_fields(corrupted_dict, self.stats)

        corruption_type = rec.get("corruption_type", "none")
        corruption_id   = CORRUPTION_TO_IDX.get(corruption_type, 0)

        return {
            "corrupted":     torch.tensor(corrupted, dtype=torch.float32),
            "clean":         torch.tensor(clean,     dtype=torch.float32),
            "corruption_id": torch.tensor(corruption_id, dtype=torch.long),
        }


async def fetch_records_balanced(samples_per_type: int = 10000) -> list[dict]:
    """Fetch equal samples per corruption type for balanced training."""
    from app.ml.model import CORRUPTION_TYPES
    conn = await asyncpg.connect(DB_URL)
    all_records = []
    for ctype in CORRUPTION_TYPES[1:]:  # skip 'none'
        rows = await conn.fetch("""
            SELECT raw_data, corrupted_data, corruption_type
            FROM telemetry_packets
            WHERE status = 'corrupted'
            AND corruption_type = $1
            ORDER BY RANDOM()
            LIMIT $2
        """, ctype, samples_per_type)
        all_records.extend([dict(r) for r in rows])
        print(f"  {ctype:35s}: {len(rows):,}")

    await conn.close()
    random.shuffle(all_records)
    print(f"Total balanced records: {len(all_records):,}")
    return all_records


async def fetch_records(limit: Optional[int] = None) -> list[dict]:
    conn = await asyncpg.connect(DB_URL)
    query = """
        SELECT raw_data, corrupted_data, corruption_type
        FROM telemetry_packets
        WHERE status = 'corrupted'
        ORDER BY RANDOM()
    """
    if limit:
        query += f" LIMIT {limit}"
    rows = await conn.fetch(query)
    await conn.close()
    return [dict(r) for r in rows]


def get_dataloaders(
    records: list[dict],
    stats: dict,
    batch_size: int = 512,
    train_split: float = 0.8,
    val_split: float = 0.1,
) -> tuple[DataLoader, DataLoader, DataLoader]:

    n = len(records)
    n_train = int(n * train_split)
    n_val   = int(n * val_split)

    train_records = records[:n_train]
    val_records   = records[n_train:n_train + n_val]
    test_records  = records[n_train + n_val:]

    train_ds = TelemetryDataset(train_records, stats)
    val_ds   = TelemetryDataset(val_records,   stats)
    test_ds  = TelemetryDataset(test_records,  stats)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True,  num_workers=2, pin_memory=True)
    val_loader   = DataLoader(val_ds,   batch_size=batch_size, shuffle=False, num_workers=2, pin_memory=True)
    test_loader  = DataLoader(test_ds,  batch_size=batch_size, shuffle=False, num_workers=2, pin_memory=True)

    print(f"Train: {len(train_ds):,} | Val: {len(val_ds):,} | Test: {len(test_ds):,}")
    return train_loader, val_loader, test_loader