import json
import torch
from pathlib import Path
from typing import Optional

from app.ml.model import build_model, NUMERIC_FIELDS, CORRUPTION_TO_IDX, CORRUPTION_TYPES
from app.ml.dataset import normalize_fields, denormalize_fields

MODEL_PATH = Path(__file__).parent.parent.parent.parent / "data" / "models" / "artemis_denoising_ae_calibrated.pt"


class TelemetryRecoveryEngine:
    """Singleton inference engine for telemetry recovery."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._loaded = False
        return cls._instance

    def load(self, model_path: Optional[Path] = None, device: Optional[str] = None):
        if self._loaded:
            return

        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        path = model_path or MODEL_PATH

        if not path.exists():
            raise FileNotFoundError(f"Model checkpoint not found at {path}")

        checkpoint = torch.load(path, map_location=self.device, weights_only=False)

        self.model = build_model(self.device)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.eval()

        self.field_stats = checkpoint["field_stats"]
        self.val_mae = checkpoint.get("val_mae")
        self.epoch = checkpoint.get("epoch")

        self._loaded = True
        print(f" Model loaded from {path}")
        print(f"   Device: {self.device}")
        print(f"   Trained for {self.epoch} epochs, val_MAE={self.val_mae:.6f}")

    @torch.no_grad()
    def recover(
        self,
        corrupted_data: dict,
        corruption_type: str = "none",
    ) -> dict:
        """
        Recover a single corrupted telemetry packet.

        Args:
            corrupted_data: dict with NUMERIC_FIELDS keys (some may be missing/corrupted)
            corruption_type: hint about corruption type, or "none" if unknown

        Returns:
            dict with:
                recovered: dict of recovered field values
                confidence: dict of per-field confidence scores (0-1)
                overall_confidence: float, mean confidence
        """
        if not self._loaded:
            self.load()

        # Normalize input
        corrupted_vec = normalize_fields(corrupted_data, self.field_stats)
        corrupted_tensor = torch.tensor(
            corrupted_vec, dtype=torch.float32, device=self.device
        ).unsqueeze(0)  # (1, n_fields)

        # Corruption type id
        corruption_id = CORRUPTION_TO_IDX.get(corruption_type, 0)
        corruption_tensor = torch.tensor(
            [corruption_id], dtype=torch.long, device=self.device
        )

        # Inference
        recovered_tensor, confidence_tensor = self.model(corrupted_tensor, corruption_tensor)

        recovered_vec = recovered_tensor.squeeze(0).cpu().numpy()
        confidence_vec = confidence_tensor.squeeze(0).cpu().numpy()

        # Denormalize
        recovered_dict = denormalize_fields(recovered_vec, self.field_stats)
        confidence_dict = {
            field: float(confidence_vec[i])
            for i, field in enumerate(NUMERIC_FIELDS)
        }

        overall_confidence = float(confidence_vec.mean())

        return {
            "recovered": recovered_dict,
            "confidence": confidence_dict,
            "overall_confidence": overall_confidence,
            "corruption_type_used": corruption_type,
        }

    @torch.no_grad()
    def recover_batch(
        self,
        corrupted_list: list[dict],
        corruption_types: Optional[list[str]] = None,
    ) -> list[dict]:
        """Batch recovery for multiple packets at once."""
        if not self._loaded:
            self.load()

        if corruption_types is None:
            corruption_types = ["none"] * len(corrupted_list)

        vecs = [normalize_fields(d, self.field_stats) for d in corrupted_list]
        corrupted_tensor = torch.tensor(vecs, dtype=torch.float32, device=self.device)

        ids = [CORRUPTION_TO_IDX.get(c, 0) for c in corruption_types]
        corruption_tensor = torch.tensor(ids, dtype=torch.long, device=self.device)

        recovered_tensor, confidence_tensor = self.model(corrupted_tensor, corruption_tensor)

        results = []
        for i in range(len(corrupted_list)):
            recovered_vec = recovered_tensor[i].cpu().numpy()
            confidence_vec = confidence_tensor[i].cpu().numpy()

            recovered_dict = denormalize_fields(recovered_vec, self.field_stats)
            confidence_dict = {
                field: float(confidence_vec[j])
                for j, field in enumerate(NUMERIC_FIELDS)
            }

            results.append({
                "recovered": recovered_dict,
                "confidence": confidence_dict,
                "overall_confidence": float(confidence_vec.mean()),
                "corruption_type_used": corruption_types[i],
            })

        return results


# Global singleton instance
recovery_engine = TelemetryRecoveryEngine()