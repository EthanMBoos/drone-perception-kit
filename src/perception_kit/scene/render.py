"""Draw a scene from any camera position: the picture, and the distance at every pixel."""

import math
from pathlib import Path

import numpy as np
import torch

Pose = list[float]  # east, north, up in meters, then heading and pitch in degrees


class Scene:
    """A gaussian splat, as saved by `kit scene`."""

    def __init__(self, file: Path):
        with open(file, "rb") as f:
            header = f.read(8000)
            header = header[: header.index(b"end_header\n") + 11]
            names = [
                line.split()[-1].decode() for line in header.splitlines() if line.startswith(b"property")
            ]
            f.seek(len(header))
            table = torch.from_numpy(np.fromfile(f, np.float32).reshape(-1, len(names))).to("cuda")

        def columns(start: str) -> torch.Tensor:
            return table[:, [i for i, name in enumerate(names) if name.startswith(start)]]

        self.means = table[:, :3]
        self.scales, self.turns = torch.exp(columns("scale_")), columns("rot_")
        self.opacities = torch.sigmoid(columns("opacity")[:, 0])
        # Color that changes with the viewing direction: 16 numbers for each of red, green and blue.
        rest = columns("f_rest_").reshape(len(table), 3, -1).transpose(1, 2)
        self.colors = torch.cat([columns("f_dc_")[:, None], rest], 1)
        self.degree = int(math.sqrt(self.colors.shape[1])) - 1

    def frame(self, pose: Pose, camera: dict) -> tuple[np.ndarray, np.ndarray]:
        """The color image and the distance in meters, as seen from `pose`. Distance is infinity at sky."""
        from gsplat.rendering import rasterization

        width, height = camera.get("width", 1008), camera.get("height", 672)
        focal = width / 2 / math.tan(math.radians(camera.get("fov", 73.7)) / 2)
        K = torch.tensor([[focal, 0, width / 2], [0, focal, height / 2], [0, 0, 1]], device="cuda")
        with torch.no_grad():
            drawn, solid, _ = rasterization(
                self.means, self.turns, self.scales, self.opacities, self.colors,
                torch.tensor(view(pose), dtype=torch.float32, device="cuda")[None], K[None], width, height,
                sh_degree=self.degree, render_mode="RGB+ED",
            )  # fmt: skip
        color = (drawn[0, ..., :3].clamp(0, 1) * 255).byte().cpu().numpy()
        depth = torch.where(solid[0, ..., 0] > 0.5, drawn[0, ..., 3], torch.inf)
        return color, depth.cpu().numpy()


def view(pose: Pose) -> np.ndarray:
    """The 4x4 matrix that takes east, north, up to the camera's right, down and forward."""
    east, north, up, heading, pitch = pose
    h, t = math.radians(heading), math.radians(pitch)
    forward = np.array([math.sin(h) * math.cos(t), math.cos(h) * math.cos(t), math.sin(t)])
    right = np.array([math.cos(h), -math.sin(h), 0.0])
    turn = np.stack([right, np.cross(forward, right), forward])
    out = np.eye(4)
    out[:3, :3], out[:3, 3] = turn, -turn @ [east, north, up]
    return out
