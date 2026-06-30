import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

import asyncio
import torch
import torch.nn as nn
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
from pathlib import Path
import json
import time

from app.ml.model import build_model, count_parameters
from app.ml.dataset import fetch_records_balanced, get_dataloaders, compute_and_cache_stats

CHECKPOINT_DIR = Path(__file__).parent.parent / "data" / "models"
CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)

CONFIG = {
    "batch_size":        2048,
    "epochs":            30,
    "lr":                1e-3,
    "weight_decay":      1e-4,
    "grad_clip":         1.0,
    "device":            "cuda" if torch.cuda.is_available() else "cpu",
    "samples_per_type":  49329,  # full 2.4M dataset
    "patience":          5,
}


class TelemetryLoss(nn.Module):
    """
    Loss with CALIBRATED confidence target.

    The confidence head is trained to predict exp(-error), an absolute,
    fixed mapping from normalized error to confidence — NOT relative to
    the worst error in the current batch. This means confidence genuinely
    reflects how close the recovery is, instead of converging to a
    near-constant value regardless of accuracy.

        error = 0.0  -> confidence ~1.00  (perfect)
        error = 0.5  -> confidence ~0.61
        error = 1.0  -> confidence ~0.37
        error = 2.0  -> confidence ~0.14
        error = 5.0+ -> confidence ~0.01  (essentially "don't trust this")
    """
    def __init__(self):
        super().__init__()
        self.field_weights = torch.tensor([
            2.0, 2.0, 2.0,
            1.5, 1.5, 1.5,
            1.0, 1.0, 1.0,
            0.5,
        ])

    def forward(self, recovered, target, confidence):
        weights = self.field_weights.to(recovered.device)
        per_field = (recovered - target).abs() * weights
        mae_loss  = per_field.mean()
        huber     = nn.functional.huber_loss(recovered, target, delta=1.0)

        per_field_error = (recovered - target).abs().detach()
        ideal_conf = torch.exp(-per_field_error)
        conf_loss = nn.functional.mse_loss(confidence, ideal_conf)

        return 0.5 * huber + 0.4 * mae_loss + 0.1 * conf_loss


class EarlyStopping:
    def __init__(self, patience: int = 5, min_delta: float = 1e-4):
        self.patience  = patience
        self.min_delta = min_delta
        self.counter   = 0
        self.best_loss = float("inf")

    def __call__(self, val_loss: float) -> bool:
        if val_loss < self.best_loss - self.min_delta:
            self.best_loss = val_loss
            self.counter   = 0
        else:
            self.counter += 1
        return self.counter >= self.patience


def train_epoch(model, loader, optimizer, criterion, device, grad_clip):
    model.train()
    total_loss = 0.0
    n_batches  = 0
    for batch in loader:
        corrupted   = batch["corrupted"].to(device)
        clean       = batch["clean"].to(device)
        corrupt_ids = batch["corruption_id"].to(device)
        optimizer.zero_grad()
        recovered, confidence = model(corrupted, corrupt_ids, target=clean)
        loss = criterion(recovered, clean, confidence)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
        optimizer.step()
        total_loss += loss.item()
        n_batches  += 1
    return total_loss / n_batches


@torch.no_grad()
def eval_epoch(model, loader, criterion, device):
    model.eval()
    total_loss = 0.0
    total_mae  = 0.0
    n_batches  = 0
    for batch in loader:
        corrupted   = batch["corrupted"].to(device)
        clean       = batch["clean"].to(device)
        corrupt_ids = batch["corruption_id"].to(device)
        recovered, confidence = model(corrupted, corrupt_ids)
        loss = criterion(recovered, clean, confidence)
        mae  = (recovered - clean).abs().mean()
        total_loss += loss.item()
        total_mae  += mae.item()
        n_batches  += 1
    return total_loss / n_batches, total_mae / n_batches


async def main():
    device = CONFIG["device"]
    print(f"Device: {device}")
    if device == "cuda":
        print(f"GPU:  {torch.cuda.get_device_name(0)}")
        print(f"VRAM: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")

    # Step 1 — compute real normalization stats
    stats = await compute_and_cache_stats()
    with open(CHECKPOINT_DIR / "field_stats.json", "w") as f:
        json.dump(stats, f, indent=2)
    print("Field stats saved.\n")

    # Step 2 — fetch full balanced dataset
    print("Fetching balanced records (full 2.4M dataset)...")
    records = await fetch_records_balanced(
        samples_per_type=CONFIG["samples_per_type"]
    )

    # Step 3 — dataloaders
    train_loader, val_loader, test_loader = get_dataloaders(
        records, stats, batch_size=CONFIG["batch_size"]
    )

    # Step 4 — model
    model = build_model(device)
    print(f"\nModel parameters: {count_parameters(model):,}")

    # Step 5 — optimizer + cosine scheduler
    optimizer = AdamW(
        model.parameters(),
        lr=CONFIG["lr"],
        weight_decay=CONFIG["weight_decay"]
    )
    scheduler = CosineAnnealingLR(
        optimizer, T_max=CONFIG["epochs"], eta_min=1e-6
    )

    criterion      = TelemetryLoss()
    early_stopping = EarlyStopping(patience=CONFIG["patience"])

    best_val_loss = float("inf")
    history       = []

    print(f"\nStarting training for {CONFIG['epochs']} epochs on 2.4M pairs...\n")
    print(f"{'Epoch':>5} | {'Train Loss':>10} | {'Val Loss':>10} | {'Val MAE':>10} | {'LR':>10} | {'Time':>8}")
    print("-" * 68)

    for epoch in range(1, CONFIG["epochs"] + 1):
        t0 = time.time()

        train_loss        = train_epoch(model, train_loader, optimizer, criterion, device, CONFIG["grad_clip"])
        val_loss, val_mae = eval_epoch(model, val_loader, criterion, device)
        scheduler.step()

        elapsed = time.time() - t0
        lr      = optimizer.param_groups[0]["lr"]

        print(f"{epoch:>5} | {train_loss:>10.6f} | {val_loss:>10.6f} | {val_mae:>10.6f} | {lr:>10.2e} | {elapsed:>7.1f}s")

        history.append({
            "epoch": epoch, "train_loss": train_loss,
            "val_loss": val_loss, "val_mae": val_mae, "lr": lr
        })

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            torch.save({
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "optimizer_state_dict": optimizer.state_dict(),
                "val_loss": val_loss,
                "val_mae": val_mae,
                "config": CONFIG,
                "field_stats": stats,
            }, CHECKPOINT_DIR / "artemis_denoising_ae_calibrated.pt")
            print(f"Saved best model (val_loss={val_loss:.6f})")

        if epoch % 5 == 0:
            torch.save({
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "val_loss": val_loss,
                "history": history,
            }, CHECKPOINT_DIR / f"artemis_denoising_ae_calibrated_epoch{epoch}.pt")

        if early_stopping(val_loss):
            print(f"\nEarly stopping at epoch {epoch} (no improvement for {CONFIG['patience']} epochs)")
            break

    print("\nEvaluating on test set...")
    test_loss, test_mae = eval_epoch(model, test_loader, criterion, device)
    print(f"Test Loss: {test_loss:.6f} | Test MAE: {test_mae:.6f}")

    with open(CHECKPOINT_DIR / "training_history_calibrated.json", "w") as f:
        json.dump(history, f, indent=2)

    print(f"\nDone")
    print(f"Best model: {CHECKPOINT_DIR / 'artemis_denoising_ae_calibrated.pt'}")
    print(f"Stats:      {CHECKPOINT_DIR / 'field_stats.json'}")


if __name__ == "__main__":
    asyncio.run(main())