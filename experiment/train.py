"""Small reproducible GPU-aware smoke experiment; replace with your research."""
import argparse
import csv
import json
import os
import random
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--steps", type=int, default=40)
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    if not 1 <= a.steps <= 10000:
        p.error("--steps must be between 1 and 10000")
    out = Path(os.environ.get("GCR_OUTPUT_DIR", "results"))
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(a.seed)
    x = [rng.uniform(-1, 1) for _ in range(512)]
    y = [2.5 * xi - 0.4 + rng.gauss(0, 0.1) for xi in x]
    gpu_requested = os.environ.get("GCR_REQUESTED_ACCELERATOR", "cpu") != "cpu"
    device = "cpu"
    if gpu_requested:
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("PyTorch cannot access CUDA")
        device = torch.cuda.get_device_name(0)
        tx, ty = torch.tensor(x, device="cuda"), torch.tensor(y, device="cuda")
        w, b = torch.zeros((), device="cuda"), torch.zeros((), device="cuda")
        def step():
            nonlocal w, b
            err = w * tx + b - ty
            loss = err.square().mean().item()
            w -= 0.1 * (2 * err * tx).mean()
            b -= 0.1 * (2 * err).mean()
            return loss
    else:
        w = b = 0.0
        def step():
            nonlocal w, b
            e = [w * xi + b - yi for xi, yi in zip(x, y)]
            n = len(e)
            w -= 0.2 * sum(ei * xi for ei, xi in zip(e, x)) / n
            b -= 0.2 * sum(e) / n
            return sum(ei * ei for ei in e) / n
    with (out / "metrics.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["step", "mse"])
        for i in range(1, a.steps + 1):
            loss = step()
            writer.writerow([i, loss])
            file.flush()
            print(f"[{i:3}/{a.steps}] {100*i/a.steps:6.1f}% | MSE={loss:.6f}", flush=True)
    (out / "summary.json").write_text(json.dumps({
        "device": device, "seed": a.seed, "steps": a.steps,
        "final_mse": loss, "weight": float(w), "bias": float(b),
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
