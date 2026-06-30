import torch
import torch.nn as nn

NUMERIC_FIELDS = [
    "x_km", "y_km", "z_km",
    "vx_km_s", "vy_km_s", "vz_km_s",
    "light_time_s", "range_km", "range_rate_km_s",
    "julian_date"
]

CORRUPTION_TYPES = [
    "none", "bit_flip_single", "bit_flip_burst",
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

CORRUPTION_TO_IDX = {c: i for i, c in enumerate(CORRUPTION_TYPES)}
N_FIELDS = len(NUMERIC_FIELDS)
N_CORRUPTION_TYPES = len(CORRUPTION_TYPES)


class TelemetryDenoisingAE(nn.Module):
    """
    Denoising Autoencoder for telemetry recovery.
    
    Encoder: compresses corrupted input to latent space
    Bottleneck: fuses with corruption type info
    Decoder: reconstructs clean signal from latent
    Skip connections: preserve field-level information
    """
    def __init__(
        self,
        n_fields: int = N_FIELDS,
        n_corruption_types: int = N_CORRUPTION_TYPES,
        embed_dim: int = 64,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.n_fields = n_fields

        # Corruption type embedding
        self.corruption_embed = nn.Embedding(n_corruption_types, embed_dim)

        # ── Encoder ──────────────────────────────────────────────
        self.enc1 = nn.Sequential(
            nn.Linear(n_fields, 128),
            nn.LayerNorm(128),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        self.enc2 = nn.Sequential(
            nn.Linear(128, 256),
            nn.LayerNorm(256),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        self.enc3 = nn.Sequential(
            nn.Linear(256, 512),
            nn.LayerNorm(512),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        # ── Bottleneck ─────────────────────────────────────────────
        # fuse latent + corruption embedding
        self.bottleneck = nn.Sequential(
            nn.Linear(512 + embed_dim, 512),
            nn.LayerNorm(512),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        # ── Decoder with skip connections ─────────────────────────
        self.dec3 = nn.Sequential(
            nn.Linear(512 + 512, 256),  # skip from enc3
            nn.LayerNorm(256),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        self.dec2 = nn.Sequential(
            nn.Linear(256 + 256, 128),  # skip from enc2
            nn.LayerNorm(128),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        self.dec1 = nn.Sequential(
            nn.Linear(128 + 128, 64),   # skip from enc1
            nn.LayerNorm(64),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        # ── Output heads ──────────────────────────────────────────
        self.recovery_head = nn.Linear(64, n_fields)
        self.confidence_head = nn.Sequential(
            nn.Linear(64, n_fields),
            nn.Sigmoid()
        )

        self._init_weights()

    def _init_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.kaiming_normal_(m.weight, nonlinearity="relu")
                if m.bias is not None:
                    nn.init.zeros_(m.bias)

    def forward(
        self,
        corrupted: torch.Tensor,            # (B, n_fields)
        corruption_type_ids: torch.Tensor,  # (B,)
        target: torch.Tensor = None,        # unused, kept for API compat
    ) -> tuple[torch.Tensor, torch.Tensor]:

        # Corruption embedding
        embed = self.corruption_embed(corruption_type_ids)  # (B, embed_dim)

        # Encoder
        e1 = self.enc1(corrupted)   # (B, 128)
        e2 = self.enc2(e1)          # (B, 256)
        e3 = self.enc3(e2)          # (B, 512)

        # Bottleneck — fuse with corruption type
        fused = torch.cat([e3, embed], dim=-1)  # (B, 512+embed_dim)
        b     = self.bottleneck(fused)           # (B, 512)

        # Decoder with skip connections
        d3 = self.dec3(torch.cat([b,  e3], dim=-1))  # (B, 256)
        d2 = self.dec2(torch.cat([d3, e2], dim=-1))  # (B, 128)
        d1 = self.dec1(torch.cat([d2, e1], dim=-1))  # (B, 64)

        # Output
        recovered  = self.recovery_head(d1)   # (B, n_fields)
        confidence = self.confidence_head(d1) # (B, n_fields)

        return recovered, confidence


def build_model(device: str = "cuda") -> TelemetryDenoisingAE:
    model = TelemetryDenoisingAE(
        n_fields=N_FIELDS,
        n_corruption_types=N_CORRUPTION_TYPES,
        embed_dim=64,
        dropout=0.2,
    )
    return model.to(device)


def count_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters() if p.requires_grad)