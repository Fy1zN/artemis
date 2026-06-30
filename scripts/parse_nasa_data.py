import json
import re
import csv
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"

def parse_voyager_horizons(filepath: Path) -> list[dict]:
    with open(filepath) as f:
        raw = json.load(f)
    
    result_text = raw["result"]
    
    soe = result_text.find("$$SOE")
    eoe = result_text.find("$$EOE")
    data_block = result_text[soe+5:eoe].strip()
    
    records = []
    lines = data_block.strip().split("\n")
    
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        
        date_match = re.match(r"([\d.]+)\s+=\s+A\.D\.\s+([\d\-A-Za-z]+)\s+[\d:.]+ TDB", line)
        if date_match:
            jd = float(date_match.group(1))
            date_str = date_match.group(2)
            
            xyz_line = lines[i+1].strip() if i+1 < len(lines) else ""
            xyz_match = re.search(r"X\s*=\s*([-\d.E+]+)\s+Y\s*=\s*([-\d.E+]+)\s+Z\s*=\s*([-\d.E+]+)", xyz_line)
            
            vxyz_line = lines[i+2].strip() if i+2 < len(lines) else ""
            vxyz_match = re.search(r"VX\s*=\s*([-\d.E+]+)\s+VY\s*=\s*([-\d.E+]+)\s+VZ\s*=\s*([-\d.E+]+)", vxyz_line)
            
            lt_line = lines[i+3].strip() if i+3 < len(lines) else ""
            lt_match = re.search(r"LT\s*=\s*([-\d.E+]+)\s+RG\s*=\s*([-\d.E+]+)\s+RR\s*=\s*([-\d.E+]+)", lt_line)
            
            if xyz_match and vxyz_match and lt_match:
                records.append({
                    "julian_date": jd,
                    "date": date_str,
                    "x_km": float(xyz_match.group(1)),
                    "y_km": float(xyz_match.group(2)),
                    "z_km": float(xyz_match.group(3)),
                    "vx_km_s": float(vxyz_match.group(1)),
                    "vy_km_s": float(vxyz_match.group(2)),
                    "vz_km_s": float(vxyz_match.group(3)),
                    "light_time_s": float(lt_match.group(1)),
                    "range_km": float(lt_match.group(2)),
                    "range_rate_km_s": float(lt_match.group(3)),
                })
            i += 4
        else:
            i += 1
    
    return records


def save_csv(records: list[dict], output_path: Path):
    if not records:
        print("No records to save!")
        return
    
    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    
    print(f"Saved {len(records)} records to {output_path}")


if __name__ == "__main__":
    missions = [
        # Active missions (2020-2024)
        ("voyager1_raw.json",       "voyager1_parsed.csv",       "voyager1",       "Voyager 1"),
        ("jwst_raw.json",           "jwst_parsed.csv",           "jwst",           "JWST"),
        ("juno_raw.json",           "juno_parsed.csv",           "juno",           "Juno"),
        ("newhorizons_raw.json",    "newhorizons_parsed.csv",    "newhorizons",    "New Horizons"),
        ("parker_raw.json",         "parker_parsed.csv",         "parker",         "Parker Solar Probe"),
        ("mars_odyssey_raw.json",   "mars_odyssey_parsed.csv",   "mars_odyssey",   "Mars Odyssey"),
        ("mars_recon_raw.json",     "mars_recon_parsed.csv",     "mars_recon",     "Mars Reconnaissance Orbiter"),
        ("osirisrex_raw.json",      "osirisrex_parsed.csv",      "osirisrex",      "OSIRIS-REx"),
        ("solo_raw.json",           "solo_parsed.csv",           "solo",           "Solar Orbiter"),
        ("msl_raw.json",            "msl_parsed.csv",            "msl",            "MSL Curiosity"),
        # Ended missions
        ("cassini_raw.json",        "cassini_parsed.csv",        "cassini",        "Cassini"),
        ("rosetta_raw.json",        "rosetta_parsed.csv",        "rosetta",        "Rosetta"),
        ("dawn_raw.json",           "dawn_parsed.csv",           "dawn",           "Dawn"),
        ("messenger_raw.json",      "messenger_parsed.csv",      "messenger",      "Messenger"),
        ("galileo_raw.json",        "galileo_parsed.csv",        "galileo",        "Galileo"),
        ("stardust_raw.json",       "stardust_parsed.csv",       "stardust",       "Stardust"),
        ("deepimpact_raw.json",     "deepimpact_parsed.csv",     "deepimpact",     "Deep Impact"),
        ("venus_express_raw.json",  "venus_express_parsed.csv",  "venus_express",  "Venus Express"),
        ("phoenix_raw.json",        "phoenix_parsed.csv",        "phoenix",        "Phoenix"),
        ("mgs_raw.json",            "mgs_parsed.csv",            "mgs",            "Mars Global Surveyor"),
        ("stardust_raw.json",       "stardust_parsed.csv",       "stardust",       "Stardust"),
("phoenix_raw.json",        "phoenix_parsed.csv",         "phoenix",        "Phoenix"),
("mgs_raw.json",            "mgs_parsed.csv",             "mgs",            "Mars Global Surveyor"),
("cassini_early_raw.json",  "cassini_early_parsed.csv",   "cassini_early",  "Cassini Early"),
("mer_spirit_raw.json",     "mer_spirit_parsed.csv",      "mer_spirit",     "MER Spirit"),
("maven_raw.json",          "maven_parsed.csv",           "maven",          "MAVEN"),
    ]

    total = 0
    skipped = 0
    for raw_file, csv_file, mission_id, spacecraft_name in missions:
        input_file = DATA_DIR / raw_file
        output_file = DATA_DIR / csv_file

        if not input_file.exists():
            print(f"Skipping {raw_file} (not found)")
            skipped += 1
            continue

        print(f"Parsing {input_file}...")
        records = parse_voyager_horizons(input_file)
        for r in records:
            r["mission"] = mission_id
            r["spacecraft"] = spacecraft_name
        print(f"Parsed {len(records)} records")

        if records:
            print(f"Sample: {records[0]}")
            save_csv(records, output_file)
            total += len(records)
        else:
            print(f"No records found in {raw_file} — check date range or API error")

    print(f"\nTotal records parsed: {total}")
    print(f"Missions skipped:     {skipped}")
    print(f"Target 50K:           {' REACHED' if total >= 50000 else f' need {50000 - total} more'}")