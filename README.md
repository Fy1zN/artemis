<div align="center">

<img src="https://img.shields.io/badge/status-active-success?style=for-the-badge" alt="status"/>
<img src="https://img.shields.io/badge/python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="python"/>
<img src="https://img.shields.io/badge/PyTorch-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" alt="pytorch"/>
<img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="fastapi"/>
<img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="postgresql"/>

<br/>

# 🛰️ Artemis

### Deep-Space Telemetry Recovery Platform

**AI-powered reconstruction of corrupted spacecraft telemetry, grounded in real NASA mission data**

<br/>

<img src="https://img.shields.io/badge/missions-20-blueviolet?style=flat-square" alt="missions"/>
<img src="https://img.shields.io/badge/real%20records-51%2C957-blueviolet?style=flat-square" alt="records"/>
<img src="https://img.shields.io/badge/training%20pairs-2.46M-blueviolet?style=flat-square" alt="pairs"/>
<img src="https://img.shields.io/badge/corruption%20types-50-blueviolet?style=flat-square" alt="corruption types"/>
<img src="https://img.shields.io/badge/test%20accuracy-98.5%25-success?style=flat-square" alt="accuracy"/>

</div>

<br/>

## 📡 What is Artemis?

When a spacecraft billions of kilometers from Earth transmits telemetry — position, velocity, distance, signal timing — that data has to survive an enormous journey through deep space. Along the way, signals get corrupted: bits flip, packets drop, values get scaled wrong, cosmic rays strike memory, antennas momentarily lose lock.

**Artemis takes corrupted telemetry and reconstructs what it almost certainly should have been** — with a calibrated confidence score, retrieval-grounded context from real historical mission data, and a plain-language explanation of what likely went wrong.

It's trained entirely on **real trajectory data from 20 actual NASA and ESA missions** — Voyager 1, JWST, Cassini, Rosetta, Messenger, OSIRIS-REx, Parker Solar Probe, and more — pulled directly from JPL's Horizons ephemeris system, not synthetic placeholder data.

<br/>

## 🏗️ Architecture

```
┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│   NASA Horizons   │────▶│   Corruption      │────▶│   Denoising       │
│   API (20         │     │   Engine          │     │   Autoencoder     │
│   missions)        │     │   (50 corruption   │     │   (814K params)    │
│   51,957 records   │     │   types)            │     │   98.5% accuracy    │
└──────────────────┘     └──────────────────┘     └────────┬─────────┘
                                  │                          │
                          2.46M training pairs               │
                                  │                          ▼
                                  ▼                  ┌──────────────────┐
                          ┌──────────────────┐       │   FastAPI         │
                          │   PostgreSQL +    │◀──────│   Recovery         │
                          │   pgvector         │       │   Endpoint          │
                          │   (similarity        │       └────────┬─────────┘
                          │   search)              │                │
                          └──────────────────┘                ▼
                                  │                  ┌──────────────────┐
                                  └─────────────────▶│   qwen3:8b (Ollama) │
                                                       │   Grounded            │
                                                       │   Explanation          │
                                                       └──────────────────┘
```

<br/>

## ✨ Key Features

| Feature | Description |
|---|---|
| 🧠 **Denoising Autoencoder** | Custom encoder–decoder with skip connections, purpose-built for noisy-signal reconstruction (not a generic Transformer) |
| 🌌 **Real Mission Data** | 51,957 genuine trajectory records from 20 NASA/ESA missions via JPL Horizons |
| 💥 **50 Corruption Types** | Bit flips, signal dropout, sign flips, decimal shifts, cosmic ray strikes, byte swaps, and more — covering realistic deep-space failure modes |
| 🔍 **RAG-Enhanced Recovery** | pgvector cosine-similarity search retrieves the nearest historical clean packets as grounding context |
| 💬 **LLM Explanations** | qwen3:8b generates plain-language reasoning about what corrupted the packet and whether to trust the recovery |
| ⚖️ **Honest Reliability Layer** | Rule-based confidence calibration based on measured per-corruption-type accuracy — no false confidence on hard cases |
| ⚡ **Fast Inference** | Sub-50ms model recovery on consumer GPU hardware (RTX 3050, 4GB VRAM) |

<br/>

## 📊 Data Pipeline

<table>
<tr>
<td width="50%">

### Real NASA Telemetry Sources

- Voyager 1 · JWST · Juno
- New Horizons · Parker Solar Probe
- Mars Odyssey · MRO · OSIRIS-REx
- Solar Orbiter · MSL Curiosity
- MAVEN · Cassini · Rosetta
- Dawn · Messenger · Galileo
- Stardust · Deep Impact
- Venus Express

</td>
<td width="50%">

### Pipeline Stages

1. **Acquisition** — JPL Horizons API
2. **Parsing** — vector ephemeris → structured records
3. **Seeding** — PostgreSQL relational store
4. **Corruption** — 50 functions × 49,329 packets
5. **Training** — 2.46M pairs, 30 epochs
6. **Embedding** — nomic-embed-text (768-dim)
7. **Serving** — FastAPI + pgvector + Ollama

</td>
</tr>
</table>

<br/>

## 🧪 Model Performance

```
Test Loss:    0.0300
Test MAE:     0.0487   (normalized units)
Architecture: Denoising Autoencoder
Parameters:   814,228
Training set: 2,466,450 corrupted/clean pairs
```

**Per-corruption-type reliability** (measured across all 50 types):

| Tier | Avg Error | Count | Examples |
|---|---|---|---|
| 🟢 High | < 15% | 21 types | gaussian noise, sign flips, range errors |
| 🟡 Medium | 15–30% | 14 types | signal dropout, decimal shifts |
| 🟠 Low | 30–100% | 8 types | overflow, truncation, encoding errors |
| 🔴 Unreliable | 100%+ | 7 types | byte swap, field permutation, extreme magnitude shifts |

> The API surfaces this honestly — every recovery includes a `reliability` tier and warning message, rather than a single overconfident number.

<br/>

## 🛠️ Tech Stack

<div align="center">

<img src="https://img.shields.io/badge/PyTorch-EE4C2C?style=flat-square&logo=pytorch&logoColor=white"/>
<img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white"/>
<img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white"/>
<img src="https://img.shields.io/badge/pgvector-336791?style=flat-square&logo=postgresql&logoColor=white"/>
<img src="https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat-square&logo=python&logoColor=white"/>
<img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white"/>
<img src="https://img.shields.io/badge/Ollama-000000?style=flat-square&logo=ollama&logoColor=white"/>
<img src="https://img.shields.io/badge/Pydantic-E92063?style=flat-square&logo=pydantic&logoColor=white"/>
<img src="https://img.shields.io/badge/CUDA-76B900?style=flat-square&logo=nvidia&logoColor=white"/>

</div>

- **ML/DL:** PyTorch, custom Denoising Autoencoder architecture
- **Backend:** FastAPI, SQLAlchemy (async), Pydantic
- **Database:** PostgreSQL 15 + pgvector extension
- **Embeddings:** nomic-embed-text via Ollama
- **LLM Reasoning:** qwen3:8b via Ollama
- **Infra:** Docker Compose, asyncpg
- **Data Source:** NASA/JPL Horizons API

<br/>

## 🚀 API Overview

```
GET   /api/v1/recovery/corruption-types     List all 50 supported corruption types
POST  /api/v1/recovery                       Recover a single corrupted packet
POST  /api/v1/recovery/batch                 Batch recovery for multiple packets
GET   /api/v1/recovery/packet/{id}           Full recovery history for a packet
```

**Example request:**

```json
POST /api/v1/recovery
{
  "corrupted_data": {
    "x_km": 149960653.5,
    "y_km": 0.0,
    "z_km": -6858730.7,
    "vx_km_s": 5.23,
    "vy_km_s": 28.61,
    "vz_km_s": 3.00,
    "light_time_s": 538.8,
    "range_km": 161540290.2,
    "range_rate_km_s": -5.84,
    "julian_date": 2458849.5
  },
  "corruption_type": "signal_dropout_single"
}
```

**Example response:**

```json
{
  "recovered": { "y_km": -53883216.17, "...": "..." },
  "overall_confidence": 0.98,
  "reliability": "high",
  "reliability_warning": null,
  "explanation": "The signal dropout likely caused partial data loss... recovery is grounded in similar historical Messenger trajectory data and shows high confidence across all fields.",
  "similar_packets_count": 5,
  "inference_time_ms": 24.4
}
```

<br/>

## 📁 Project Structure

```
artemis/
├── backend/
│   └── app/
│       ├── api/v1/routes/      # FastAPI endpoints
│       ├── ml/                  # model, dataset, inference, RAG, reliability
│       ├── models/              # SQLAlchemy ORM models
│       ├── schemas/             # Pydantic request/response schemas
│       └── db/                  # session + base registration
├── scripts/
│   ├── parse_nasa_data.py       # JPL Horizons → structured CSV
│   ├── seed_missions.py         # CSV → PostgreSQL
│   ├── corruption_engine.py     # 50 corruption functions
│   ├── generate_embeddings.py   # bulk pgvector embedding
│   ├── train_model.py           # training loop
│   └── test_all_corruptions.py  # full accuracy sweep
├── data/models/                 # trained checkpoints + stats
└── docker-compose.yaml
```

<br/>

## 🌠 Why This Matters

Deep-space missions can't afford to discard corrupted telemetry — every byte traveled hours or days to reach Earth. Traditional error-correction handles simple bit errors, but structural corruption, signal dropout, and magnitude-scale errors need something smarter. Artemis demonstrates that a purpose-built ML recovery system, grounded in real mission physics and paired with honest, measured confidence reporting, can meaningfully reconstruct lost signal — while being transparent about exactly where it can and can't be trusted.

<br/>

---

<div align="center">

Built with real NASA/JPL Horizons data · PyTorch · FastAPI · pgvector

</div>
