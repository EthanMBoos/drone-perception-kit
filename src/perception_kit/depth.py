r"""Score a depth model on held-out AerialMetric scenes, and optionally fine-tune it first.

uv run python -m perception_kit.depth --name small-rel --relative \
    --model depth-anything/Depth-Anything-V2-Small-hf
uv run python -m perception_kit.depth --name small-ft --epochs 10 \
    --model depth-anything/Depth-Anything-V2-Metric-Outdoor-Small-hf
"""

import argparse
import json
import time

import numpy as np
import torch
from PIL import Image
from transformers import AutoModelForDepthEstimation

from perception_kit import RUNS, aerialmetric, device
from perception_kit.metrics import depth_errors, fit_scale_shift, fit_scale_shift_depth

MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--relative", action="store_true", help="the model gives inverse depth without scale")
    p.add_argument("--epochs", type=int, default=0, help="0 scores the model as downloaded")
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--lr", type=float, default=5e-5, help="for the head; the backbone gets a tenth")
    p.add_argument("--reach", type=float, default=400.0, help="meters the model's largest output means")
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    dev = device()

    data = aerialmetric.load()
    train_x, train_z, train_scenes = data["train"]
    test_x, test_z, test_scenes = data["test"]
    if a.model == "flat":
        # The floor to beat: every pixel at the photo's median depth, as if the ground were level.
        errors = [
            depth_errors(z, np.full_like(z, np.median(z[z > 0]))) for z in test_z if (z > 0).sum() >= 1000
        ]
        result = {"model": "flat", "test_scenes": test_scenes}
        result["median_scaled"] = {k: round(float(np.mean([e[k] for e in errors])), 4) for k in errors[0]}
        (RUNS / a.name).mkdir(parents=True, exist_ok=True)
        (RUNS / a.name / "result.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result))
        return
    net = AutoModelForDepthEstimation.from_pretrained(a.model).to(dev)
    mean = torch.tensor(MEAN, device=dev).view(1, 3, 1, 1)
    std = torch.tensor(STD, device=dev).view(1, 3, 1, 1)
    amp = torch.autocast("cuda", dtype=torch.bfloat16, enabled=dev == "cuda")
    # The metric checkpoints top out at max_depth (80 m outdoors). Fine-tuning stretches
    # that to --reach, because these photos are taken from up to 300 m.
    stretch = a.reach / getattr(net.config, "max_depth", a.reach) if a.epochs else 1.0
    print(
        f"{a.model} on {dev}: {len(train_x)} train photos from {len(train_scenes)} scenes, "
        f"{len(test_x)} test photos from {test_scenes}",
        flush=True,
    )

    def predict(x):
        x = (torch.from_numpy(x).permute(0, 3, 1, 2).float().to(dev) / 255 - mean) / std
        with amp:
            out = net(pixel_values=x).predicted_depth
        return out.float() * stretch

    def gray(v: np.ndarray, low: float, high: float) -> np.ndarray:
        g = (255 * np.clip((v - low) / (high - low + 1e-6), 0, 1)).astype(np.uint8)
        return np.stack([g, g, g], -1)

    def score(fit: str, show: bool = False) -> dict:
        net.eval()
        errors, seconds = [], 0.0
        with torch.no_grad():
            for i in range(0, len(test_x), a.batch):
                tick = time.time()
                pred = predict(test_x[i : i + a.batch]).cpu().numpy()
                seconds += time.time() - tick
                for k, (q, z) in enumerate(zip(pred, test_z[i : i + a.batch], strict=True)):
                    if (z > 0).sum() < 1000:
                        continue
                    if show and (i + k) % 40 == 0:
                        # Photo, true depth, the prediction fitted to it, and the error up to 20%.
                        # Darker is nearer. Each depth picture spans the true depth's range.
                        fitted = fit_scale_shift(z, q) if a.relative else fit_scale_shift_depth(z, q)
                        low, high = np.percentile(z[z > 0], [2, 98])
                        off = np.where(z > 0, np.abs(fitted - z) / np.maximum(z, 1e-3), 0)
                        red = gray(off, 0, 0.2)
                        red[..., 1:] = 0
                        panels = [test_x[i + k], gray(z, low, high), gray(fitted, low, high), red]
                        (RUNS / a.name).mkdir(parents=True, exist_ok=True)
                        Image.fromarray(np.concatenate(panels, 1)).save(
                            RUNS / a.name / f"photo{i + k:04d}.jpg"
                        )
                    if fit == "scale and shift":
                        q = fit_scale_shift(z, q)
                    elif fit == "scale and shift in meters":
                        q = fit_scale_shift_depth(z, q)
                    elif fit == "median":
                        q = q * np.median(z[z > 0]) / np.median(q[z > 0])
                    errors.append(depth_errors(z, q))
        mean_of = {k: round(float(np.mean([e[k] for e in errors])), 4) for k in errors[0]}
        return mean_of | {"ms_per_photo": round(1000 * seconds / len(test_x), 1)}

    result = {"model": a.model, "device": dev, "epochs": a.epochs, "test_scenes": test_scenes}
    if a.relative:
        # Only the shape is scored: the scale and shift are fitted to the truth per photo.
        result["shape_only"] = score("scale and shift", show=True)
    else:
        if a.epochs:
            backbone = [q for n, q in net.named_parameters() if n.startswith("backbone")]
            rest = [q for n, q in net.named_parameters() if not n.startswith("backbone")]
            opt = torch.optim.AdamW(
                [{"params": backbone, "lr": a.lr / 10}, {"params": rest, "lr": a.lr}],
                weight_decay=0.01,
            )
            steps = a.epochs * (len(train_x) // a.batch)
            schedule = torch.optim.lr_scheduler.OneCycleLR(
                opt, [a.lr / 10, a.lr], total_steps=steps, pct_start=0.1
            )
            start = time.time()
            net.train()
            for step in range(steps):
                i = rng.integers(0, len(train_x), a.batch)
                x, z = train_x[i], torch.from_numpy(train_z[i]).to(dev)
                if rng.random() < 0.5:
                    x, z = x[:, :, ::-1].copy(), z.flip(-1)
                gap = torch.log(predict(x).clamp(min=1e-3)[z > 0]) - torch.log(z[z > 0])
                # Scale-invariant log loss with most of the mean kept, so the meters are learned too.
                loss = torch.sqrt((gap**2).mean() - 0.15 * gap.mean() ** 2 + 1e-8)
                opt.zero_grad()
                loss.backward()
                opt.step()
                schedule.step()
                if step % 100 == 0:
                    print(
                        f"{step}/{steps} loss {loss.item():.3f} {time.time() - start:.0f}s",
                        flush=True,
                    )
            result["train_minutes"] = round((time.time() - start) / 60, 1)
        result["metric"] = score("none")
        # The same prediction with its size corrected per photo: what stereo or altitude could supply.
        result["median_scaled"] = score("median")
        result["shape_only"] = score("scale and shift in meters", show=True)
    out = RUNS / a.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
