import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app.ml.inference import recovery_engine

# Load the model
recovery_engine.load()

# Test case: a corrupted packet (simulating signal dropout)
corrupted_packet = {
    "x_km": 149960653.5,
    "y_km": 0.0,             # dropped!
    "z_km": -6858730.7,
    "vx_km_s": 5.23,
    "vy_km_s": 28.61,
    "vz_km_s": 3.00,
    "light_time_s": 538.8,
    "range_km": 161540290.2,
    "range_rate_km_s": -5.84,
    "julian_date": 2458849.5,
}

result = recovery_engine.recover(
    corrupted_data=corrupted_packet,
    corruption_type="signal_dropout_single"
)

print("\n--- Recovery Result ---")
print(f"Overall confidence: {result['overall_confidence']:.2%}\n")

print(f"{'Field':<20} {'Corrupted':>18} {'Recovered':>18} {'Confidence':>12}")
print("-" * 72)
for field in corrupted_packet:
    corrupted_val = corrupted_packet[field]
    recovered_val = result["recovered"][field]
    conf = result["confidence"][field]
    print(f"{field:<20} {corrupted_val:>18.4f} {recovered_val:>18.4f} {conf:>11.1%}")