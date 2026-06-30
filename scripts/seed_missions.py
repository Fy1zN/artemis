import asyncio
import csv
import json
import os
from pathlib import Path
import asyncpg
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()
DB_URL = os.getenv("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")

DATA_DIR = Path(__file__).parent.parent / "data"

MISSIONS = [
    # Active missions
    {"name": "Voyager 1",                   "spacecraft": "Voyager 1",                   "status": "active",   "description": "Farthest human-made object from Earth.",                   "launched_at": "1977-09-05", "distance_km": 23500000000.0, "signal_delay_s": 78400.0, "csv_file": "voyager1_parsed.csv"},
    {"name": "James Webb Space Telescope",  "spacecraft": "JWST",                        "status": "active",   "description": "Largest optical telescope in space, orbiting L2.",         "launched_at": "2021-12-25", "distance_km": 1500000.0,     "signal_delay_s": 5.0,     "csv_file": "jwst_parsed.csv"},
    {"name": "Juno",                        "spacecraft": "Juno",                        "status": "active",   "description": "NASA spacecraft orbiting Jupiter.",                         "launched_at": "2011-08-05", "distance_km": 628000000.0,   "signal_delay_s": 2620.0,  "csv_file": "juno_parsed.csv"},
    {"name": "New Horizons",                "spacecraft": "New Horizons",                "status": "active",   "description": "First spacecraft to visit Pluto.",                         "launched_at": "2006-01-19", "distance_km": 7900000000.0,  "signal_delay_s": 26400.0, "csv_file": "newhorizons_parsed.csv"},
    {"name": "Parker Solar Probe",          "spacecraft": "Parker Solar Probe",          "status": "active",   "description": "Closest spacecraft to the Sun ever.",                      "launched_at": "2018-08-12", "distance_km": 10000000.0,    "signal_delay_s": 33.0,    "csv_file": "parker_parsed.csv"},
    {"name": "Mars Odyssey",                "spacecraft": "Mars Odyssey",                "status": "active",   "description": "Longest-operating spacecraft at Mars.",                    "launched_at": "2001-04-07", "distance_km": 225000000.0,   "signal_delay_s": 793.0,   "csv_file": "mars_odyssey_parsed.csv"},
    {"name": "Mars Reconnaissance Orbiter", "spacecraft": "Mars Reconnaissance Orbiter", "status": "active",   "description": "High-resolution imaging of Mars surface.",                 "launched_at": "2005-08-12", "distance_km": 225000000.0,   "signal_delay_s": 793.0,   "csv_file": "mars_recon_parsed.csv"},
    {"name": "OSIRIS-REx",                  "spacecraft": "OSIRIS-REx",                  "status": "active",   "description": "Asteroid sample return mission to Bennu.",                 "launched_at": "2016-09-08", "distance_km": 161000000.0,   "signal_delay_s": 538.0,   "csv_file": "osirisrex_parsed.csv"},
    {"name": "Solar Orbiter",               "spacecraft": "Solar Orbiter",               "status": "active",   "description": "Studying the Sun from close range.",                       "launched_at": "2020-02-10", "distance_km": 150000000.0,   "signal_delay_s": 500.0,   "csv_file": "solo_parsed.csv"},
    {"name": "MSL Curiosity",               "spacecraft": "MSL Curiosity",               "status": "active",   "description": "Mars Science Laboratory rover.",                           "launched_at": "2011-11-26", "distance_km": 225000000.0,   "signal_delay_s": 793.0,   "csv_file": "msl_parsed.csv"},
    {"name": "MAVEN",                       "spacecraft": "MAVEN",                       "status": "active",   "description": "Mars atmosphere and volatile evolution mission.",           "launched_at": "2013-11-18", "distance_km": 225000000.0,   "signal_delay_s": 822.0,   "csv_file": "maven_parsed.csv"},
    {"name": "MRO Early Mission",           "spacecraft": "Mars Reconnaissance Orbiter", "status": "active",   "description": "MRO early mission phase data.",                            "launched_at": "2005-08-12", "distance_km": 225000000.0,   "signal_delay_s": 793.0,   "csv_file": "mro_early_parsed.csv"},
    # Ended missions
    {"name": "Cassini",                     "spacecraft": "Cassini",                     "status": "inactive", "description": "Saturn orbiter, ended 2017.",                              "launched_at": "1997-10-15", "distance_km": 1313000000.0,  "signal_delay_s": 4381.0,  "csv_file": "cassini_parsed.csv"},
    {"name": "Rosetta",                     "spacecraft": "Rosetta",                     "status": "inactive", "description": "First spacecraft to orbit a comet.",                       "launched_at": "2004-03-02", "distance_km": 148000000.0,   "signal_delay_s": 493.0,   "csv_file": "rosetta_parsed.csv"},
    {"name": "Dawn",                        "spacecraft": "Dawn",                        "status": "inactive", "description": "Orbited Vesta and Ceres in asteroid belt.",                "launched_at": "2007-09-27", "distance_km": 149000000.0,   "signal_delay_s": 500.0,   "csv_file": "dawn_parsed.csv"},
    {"name": "Messenger",                   "spacecraft": "Messenger",                   "status": "inactive", "description": "First spacecraft to orbit Mercury.",                       "launched_at": "2004-08-03", "distance_km": 151000000.0,   "signal_delay_s": 506.0,   "csv_file": "messenger_parsed.csv"},
    {"name": "Galileo",                     "spacecraft": "Galileo",                     "status": "inactive", "description": "Jupiter orbiter, ended 2003.",                             "launched_at": "1989-10-18", "distance_km": 752000000.0,   "signal_delay_s": 2511.0,  "csv_file": "galileo_parsed.csv"},
    {"name": "Stardust",                    "spacecraft": "Stardust",                    "status": "inactive", "description": "Collected comet dust samples.",                            "launched_at": "1999-02-07", "distance_km": 277000000.0,   "signal_delay_s": 925.0,   "csv_file": "stardust_parsed.csv"},
    {"name": "Deep Impact",                 "spacecraft": "Deep Impact",                 "status": "inactive", "description": "Impacted comet Tempel 1.",                                 "launched_at": "2005-01-12", "distance_km": 147000000.0,   "signal_delay_s": 490.0,   "csv_file": "deepimpact_parsed.csv"},
    {"name": "Venus Express",               "spacecraft": "Venus Express",               "status": "inactive", "description": "ESA Venus orbiter, ended 2014.",                           "launched_at": "2005-11-09", "distance_km": 148000000.0,   "signal_delay_s": 493.0,   "csv_file": "venus_express_parsed.csv"},
]


def parse_dt(date_str: str) -> datetime:
    return datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)


async def seed():
    conn = await asyncpg.connect(DB_URL)

    print("Seeding missions")
    for m in MISSIONS:
        await conn.execute("""
            INSERT INTO missions (name, spacecraft, description, status, distance_km, signal_delay_s, launched_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (name) DO UPDATE SET
                spacecraft     = EXCLUDED.spacecraft,
                description    = EXCLUDED.description,
                status         = EXCLUDED.status,
                distance_km    = EXCLUDED.distance_km,
                signal_delay_s = EXCLUDED.signal_delay_s,
                launched_at    = EXCLUDED.launched_at
        """,
            m["name"],
            m["spacecraft"],
            m["description"],
            m["status"],
            m["distance_km"],
            m["signal_delay_s"],
            parse_dt(m["launched_at"]),
        )
        print(f"  ✓ {m['name']}")

    print("\nSeeding telemetry packets")
    grand_total = 0

    for m in MISSIONS:
        csv_path = DATA_DIR / m["csv_file"]
        if not csv_path.exists():
            print(f"  Skipping {m['csv_file']} (not found)")
            continue

        mission_uuid = await conn.fetchval(
            "SELECT id FROM missions WHERE name = $1", m["name"]
        )

        with open(csv_path) as f:
            rows = list(csv.DictReader(f))

        count = 0
        for i, row in enumerate(rows):
            raw = json.dumps(row)
            await conn.execute("""
                INSERT INTO telemetry_packets (
                    mission_id, raw_data, corruption_type,
                    corruption_rate, status, sequence_number,
                    packet_size_bytes
                ) VALUES ($1, $2, $3, $4, $5, $6, $7)
                ON CONFLICT DO NOTHING
            """,
                mission_uuid,
                raw,
                "none",
                0.0,
                "received",
                i + 1,
                len(raw),
            )
            count += 1

        grand_total += count
        print(f"  ✓ {m['name']}: {count} packets")

    await conn.close()
    print(f"\nTotal packets seeded: {grand_total}")
    print("Done!")


if __name__ == "__main__":
    asyncio.run(seed())