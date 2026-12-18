"""Train a segmentation model on the Graz photos and score it on the held-out ones.

uv run python -m perception_kit.seg --name b0 --model nvidia/segformer-b0-finetuned-ade-512-512
uv run python -m perception_kit.seg --name gut --width 768 --crop 384 --epochs 2    # any computer
"""

import argparse
import json
import time

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torch import nn
from transformers import AutoModel, AutoModelForSemanticSegmentation

from perception_kit import RUNS, device, graz
from perception_kit.export import export
from perception_kit.metrics import confusion, iou, merge

MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


class FrozenBackbone(nn.Module):
    """A frozen ViT (DINOv2, DINOv3) with a small trained head on its patch features."""

    def __init__(self, name: str, classes: int, tune: bool = False):
        super().__init__()
        self.tune = tune  # train the backbone too, at a fiftieth of the head's rate
        self.backbone = AutoModel.from_pretrained(name).requires_grad_(tune)
        config = self.backbone.config
        self.patch = config.patch_size
        self.extra = 1 + getattr(config, "num_register_tokens", 0)  # class and register tokens
        self.head = nn.Sequential(
            nn.Conv2d(config.hidden_size, 256, 3, padding=1), nn.GELU(), nn.Conv2d(256, classes, 1)
        )

    def forward(self, x):
        h, w = x.shape[-2] // self.patch, x.shape[-1] // self.patch
        x = F.interpolate(x, size=(h * self.patch, w * self.patch), mode="bilinear")
        with torch.set_grad_enabled(self.tune and self.training):
            tokens = self.backbone(pixel_values=x).last_hidden_state[:, self.extra :]
        return self.head(tokens.transpose(1, 2).reshape(len(x), -1, h, w))

    def train(self, mode=True):
        super().train(mode)
        if not self.tune:
            self.backbone.eval()
        return self


class Whole(nn.Module):
    """A segmentation model from the Hugging Face hub, trained end to end."""

    def __init__(self, name: str, classes: int):
        super().__init__()
        self.model = AutoModelForSemanticSegmentation.from_pretrained(
            name, num_labels=classes, ignore_mismatched_sizes=True
        )

    def forward(self, x):
        return self.model(pixel_values=x).logits


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True, help="folder under RUNS")
    p.add_argument("--model", default="nvidia/segformer-b0-finetuned-ade-512-512")
    p.add_argument("--frozen", action="store_true", help="freeze the model and train a head on it")
    p.add_argument("--tune", action="store_true", help="a backbone with a head, both trained")
    p.add_argument("--width", type=int, default=1536, help="which prepared array to use")
    p.add_argument("--crop", type=int, default=768)
    p.add_argument("--epochs", type=int, default=60)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--lr", type=float, default=None)
    p.add_argument("--fraction", type=float, default=1.0, help="share of the training photos to use")
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    dev = device()

    images, labels, names, test = graz.load(a.width)
    classes = len(names)
    group = graz.group_of(names)
    train_ids = np.where(~test)[0]
    # Fewer photos, spread along the flight, to see how the score depends on how many are labeled.
    train_ids = train_ids[np.linspace(0, len(train_ids) - 1, round(len(train_ids) * a.fraction)).astype(int)]

    def build():
        return FrozenBackbone(a.model, classes, a.tune) if a.frozen or a.tune else Whole(a.model, classes)

    net = build().to(dev)
    trained = [q for q in net.parameters() if q.requires_grad]
    lr = a.lr or (1e-3 if a.frozen or a.tune else 1e-4)
    if a.tune:
        sets = [
            {"params": net.head.parameters(), "lr": lr},
            {"params": net.backbone.parameters(), "lr": lr / 50},
        ]
        lrs = [lr, lr / 50]
    else:
        sets, lrs = [{"params": trained, "lr": lr}], [lr]
    opt = torch.optim.AdamW(sets, weight_decay=0.01)
    steps = a.epochs * (320 // a.batch)  # the same number of steps whatever the fraction
    schedule = torch.optim.lr_scheduler.OneCycleLR(opt, lrs, total_steps=steps, pct_start=0.1)
    mean = torch.tensor(MEAN, device=dev).view(1, 3, 1, 1)
    std = torch.tensor(STD, device=dev).view(1, 3, 1, 1)
    amp = torch.autocast("cuda", dtype=torch.bfloat16, enabled=dev == "cuda")
    print(
        f"{a.model} on {dev}: {sum(q.numel() for q in trained) / 1e6:.1f}M trained parameters, "
        f"{len(train_ids)} train, {test.sum()} test, {classes} classes",
        flush=True,
    )

    def predict(x):
        with amp:
            out = net(x)
        return F.interpolate(out.float(), size=x.shape[-2:], mode="bilinear", align_corners=False)

    def batch():
        """Random crops at 0.5 to 1 times the photo's height, flipped and dimmed at random."""
        xs, ys = [], []
        full_h, full_w = labels.shape[1:]
        for i in rng.choice(train_ids, a.batch):
            h = int(full_h * rng.uniform(0.5, 1.0))
            top, left = rng.integers(0, full_h - h + 1), rng.integers(0, full_w - h + 1)
            x = torch.from_numpy(images[i, top : top + h, left : left + h]).permute(2, 0, 1)[None]
            y = torch.from_numpy(labels[i, top : top + h, left : left + h])[None, None]
            x = F.interpolate(x.float(), size=(a.crop, a.crop), mode="bilinear")
            y = F.interpolate(y.float(), size=(a.crop, a.crop), mode="nearest")
            flips = [d for d in (-1, -2) if rng.random() < 0.5]
            xs.append(x.flip(flips) * rng.uniform(0.75, 1.25))
            ys.append(y.flip(flips))
        x = torch.cat(xs).to(dev).clamp(0, 255) / 255
        return (x - mean) / std, torch.cat(ys)[:, 0].long().to(dev)

    start = time.time()
    net.train()
    for step in range(steps):
        x, y = batch()
        loss = F.cross_entropy(predict(x), y, ignore_index=graz.IGNORE)
        opt.zero_grad()
        loss.backward()
        opt.step()
        schedule.step()
        if step % 100 == 0:
            print(f"{step}/{steps} loss {loss.item():.3f} {time.time() - start:.0f}s", flush=True)
    train_minutes = (time.time() - start) / 60

    net.eval()
    cm = np.zeros((classes, classes), np.int64)
    seconds = 0.0
    with torch.no_grad():
        for i in np.where(test)[0]:
            x = torch.from_numpy(images[i]).permute(2, 0, 1)[None].float().to(dev) / 255
            x = (x - mean) / std
            if dev == "cuda":
                torch.cuda.synchronize()
            tick = time.time()
            pred = predict(x).argmax(1)[0]
            if dev == "cuda":
                torch.cuda.synchronize()
            seconds += time.time() - tick
            pred = pred.cpu().numpy()
            cm += confusion(labels[i], pred, classes, graz.IGNORE)
            if i % 8 == 0:
                # Photo, true labels, predicted labels, and the photo with mistakes in red.
                palette = np.array([graz.COLORS[n] for n in names] + [(0, 0, 0)], np.uint8)
                wrong = (pred != labels[i]) & (labels[i] != graz.IGNORE)
                marked = images[i].copy()
                marked[wrong] = (255, 0, 0)
                panels = [images[i], palette[np.minimum(labels[i], classes)], palette[pred], marked]
                out = RUNS / a.name
                out.mkdir(parents=True, exist_ok=True)
                Image.fromarray(np.concatenate(panels, 1)[::2, ::2]).save(
                    out / f"photo{i:03d}.jpg", quality=85
                )

    coarse = merge(cm, group, len(graz.GROUPS))
    per_class = iou(cm)
    seen = cm.sum(1) > 0
    result = {
        "model": a.model,
        "frozen": a.frozen,
        "tune": a.tune,
        "width": a.width,
        "crop": a.crop,
        "epochs": a.epochs,
        "train_photos": len(train_ids),
        "device": dev,
        "trained_parameters_m": round(sum(q.numel() for q in trained) / 1e6, 1),
        "train_minutes": round(train_minutes, 1),
        "ms_per_photo": round(1000 * seconds / int(test.sum()), 1),
        "pixel_accuracy": round(float(np.diag(cm).sum() / cm.sum()), 4),
        "miou": round(float(per_class[seen].mean()), 4),
        "iou": {n: round(float(v), 3) for n, v in zip(names, per_class, strict=True)},
        "group_miou": round(float(iou(coarse).mean()), 4),
        "group_iou": {g: round(float(v), 3) for g, v in zip(graz.GROUPS, iou(coarse), strict=True)},
        # Of the pixels called ground, the share that is ground: what a landing check relies on.
        "ground_precision": round(float(coarse[0, 0] / max(coarse[:, 0].sum(), 1)), 4),
        "ground_recall": round(float(coarse[0, 0] / max(coarse[0].sum(), 1)), 4),
        "water_called_ground": round(float(coarse[1, 0] / max(coarse[1].sum(), 1)), 4),
    }
    out = RUNS / a.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(result, indent=2))
    described = [{"name": n, "color": list(graz.COLORS[n])} for n in names]
    # Exported from a fresh copy on the CPU. A model that has run on a GPU holds GPU-only
    # layers that ONNX cannot express.
    torch.save(net.state_dict(), out / "model.pt")
    fresh = build()
    fresh.load_state_dict(torch.load(out / "model.pt", map_location="cpu"))
    about = {"source": a.model, "trained_on": "Semantic Drone Dataset", "classes": described}
    export(fresh, "labels", out, about)
    print(json.dumps({k: v for k, v in result.items() if k != "iou"}))


if __name__ == "__main__":
    main()
