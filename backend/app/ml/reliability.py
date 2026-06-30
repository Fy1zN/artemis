"""
Rule-based reliability overlay on top of model confidence scores.

The model's learned confidence head is not well-calibrated for certain
corruption types — specifically structural/permutation corruptions
(byte/field swapping) and extreme-magnitude shifts. Rather than trust
the raw confidence blindly, we apply known reliability tiers based on
measured recovery accuracy across all 50 corruption types (see
scripts/test_all_corruptions.py results).
"""

# Measured average % error per corruption type from full test runs.
# Updated periodically by rerunning scripts/test_all_corruptions.py.
KNOWN_AVG_ERROR_PCT = {
    "bit_flip_single":        17.57,
    "bit_flip_burst":         42.49,
    "gaussian_noise_low":     15.67,
    "gaussian_noise_medium":  13.53,
    "gaussian_noise_high":    10.34,
    "signal_dropout_single":  19.81,
    "signal_dropout_multi":    3.98,
    "signal_dropout_position":30.46,
    "signal_dropout_velocity":10.45,
    "sign_flip_single":        7.86,
    "sign_flip_multi":        19.15,
    "sign_flip_all":          12.98,
    "decimal_shift_up":       33.53,
    "decimal_shift_down":    161.07,
    "decimal_shift_large":     9.32,
    "overflow":               40.65,
    "underflow":              25.12,
    "truncation_decimal":     18.82,
    "truncation_field":        3.66,
    "truncation_multi_field": 29.70,
    "byte_swap":             302.75,
    "duplicate_field":         7.31,
    "swap_fields":             6.22,
    "swap_xy":                11.36,
    "swap_xyz":             7550.22,
    "velocity_position_mix":  22.23,
    "constant_offset":        31.54,
    "scale_error":            26.81,
    "quantization":          5333.44,
    "stuck_bit":              16.88,
    "random_spike":           14.56,
    "gradual_drift":          11.51,
    "phase_shift":            43.61,
    "range_error":             4.81,
    "light_time_error":       13.77,
    "julian_date_offset":  31310.11,
    "coordinate_frame_error":  5.48,
    "mixed_units":            43.59,
    "telemetry_lag":          27.17,
    "partial_packet":       4380.96,
    "repeated_value":         14.41,
    "interleaved_noise":      75.64,
    "checksum_error":        119.27,
    "encoding_error":         84.04,
    "clock_skew":             14.51,
    "antenna_noise":          11.74,
    "cosmic_ray":             22.04,
    "nan_injection":          33.28,
    "combined_noise_dropout":  8.98,
    "combined_flip_scale":    27.54,
    "none":                    0.0,
}


def reliability_tier(corruption_type: str) -> str:
    """
    Classify a corruption type into a reliability tier based on
    measured average recovery error.

    Returns one of: "high", "medium", "low", "unreliable", "unknown"
    """
    avg_error = KNOWN_AVG_ERROR_PCT.get(corruption_type)
    if avg_error is None:
        return "unknown"
    if avg_error < 15:
        return "high"
    elif avg_error < 30:
        return "medium"
    elif avg_error < 100:
        return "low"
    else:
        return "unreliable"


def adjust_confidence(
    raw_confidence: float,
    corruption_type: str,
) -> tuple[float, str, str | None]:
    """
    Adjust the model's raw confidence score using the known reliability
    tier for this corruption type, and return a human-readable note.

    Returns:
        (adjusted_confidence, reliability_tier, warning_message)
    """
    tier = reliability_tier(corruption_type)

    tier_caps = {
        "high":       1.00,
        "medium":     0.75,
        "low":        0.45,
        "unreliable": 0.15,
        "unknown":    0.50,
    }

    cap = tier_caps[tier]
    adjusted = min(raw_confidence, cap)

    warnings = {
        "high":       None,
        "medium":     "Moderate corruption type — recovery may have noticeable error.",
        "low":        "This corruption type historically shows weak recovery accuracy. Treat with caution.",
        "unreliable": "This corruption type is known to produce unreliable recoveries (large errors observed in testing). Do not trust without independent verification.",
        "unknown":    "Unrecognized corruption type — reliability not yet measured.",
    }

    return adjusted, tier, warnings[tier]