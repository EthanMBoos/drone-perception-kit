"""Train a gaussian splat with gsplat on photos that COLMAP has placed, held to COLMAP's distances.

The loss is the usual one for splats, how far each drawn photo is from the real one, plus
how far the drawn distance is from COLMAP's. Without the second part the photos look as
good and the distances are several times worse.
"""

from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

STEPS = 60_000
HOLD = 0.1  # the weight of the distance part of the loss
POINTS = 2_000_000  # how many of COLMAP's points the splat starts from
# Gaussians dropped when training ends. Each kind is something no photo pinned down.
REACH = 2  # meters from COLMAP's nearest point: farther is sky
EDGE = 20  # meters along the ground from the nearest photo: farther was only seen from the side
BIG = 1.0  # meters across: larger is a smear
FAINT = 0.05  # opacity: less draws nothing
RATES = {"means": 1.6e-4, "scales": 5e-3, "quats": 1e-3, "opacities": 5e-2, "sh0": 2.5e-3, "shN": 2.5e-3 / 20}


def depth_map(file: Path) -> np.ndarray:
    """One of COLMAP's depth maps: the size as text, WIDTH&HEIGHT&1&, then the values."""
    with open(file, "rb") as f:
        size = b""
        while size.count(b"&") < 3:
            size += f.read(1)
        width, height = (int(v) for v in size.split(b"&")[:2])
        return np.fromfile(f, np.float32).reshape(height, width)


def similarity(a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    """SSIM, which compares small patches of two pictures. 1 is the same picture."""
    bell = torch.exp(-((torch.arange(11.0) - 5) ** 2) / (2 * 1.5**2))
    window = (torch.outer(bell, bell) / bell.sum() ** 2).expand(3, 1, 11, 11).to(a)

    def blur(x):
        return F.conv2d(x, window, padding=5, groups=3)

    ma, mb = blur(a), blur(b)
    va, vb, vab = blur(a * a) - ma**2, blur(b * b) - mb**2, blur(a * b) - ma * mb
    same = (2 * ma * mb + 0.01**2) * (2 * vab + 0.03**2) / ((ma**2 + mb**2 + 0.01**2) * (va + vb + 0.03**2))
    return same.mean()


def splat(photos: Path, dense: Path, to_meters: tuple, out: Path) -> None:
    """`photos` and `dense` are what COLMAP's undistorter and dense steps wrote."""
    import pycolmap
    from gsplat import export_splats
    from gsplat.rendering import rasterization
    from gsplat.strategy import DefaultStrategy
    from scipy.spatial import cKDTree

    scale, turn, shift = to_meters
    model = pycolmap.Reconstruction(photos / "sparse")
    camera = next(iter(model.cameras.values()))
    width, height = camera.width, camera.height
    K = torch.tensor(camera.calibration_matrix(), dtype=torch.float32, device="cuda")
    pictures, depths, views = [], [], []
    for image in model.images.values():
        seen = image.cam_from_world()
        view = np.eye(4)
        view[:3, :3] = seen.rotation.matrix() @ turn.T
        view[:3, 3] = scale * seen.translation - view[:3, :3] @ shift
        views.append(view)
        picture = Image.open(photos / "images" / image.name).convert("RGB")
        pictures.append(torch.from_numpy(np.array(picture)))
        # Zero where COLMAP found no distance that its other photos agree with.
        measured = depth_map(dense / "stereo" / "depth_maps" / f"{image.name}.geometric.bin")
        depths.append(torch.from_numpy(scale * measured))
    views = torch.tensor(np.array(views), dtype=torch.float32, device="cuda")
    centers = torch.linalg.inv(views)[:, :3, 3]
    # How far the cameras spread, in meters. gsplat's settings are in units of this.
    size = 1.1 * float((centers - centers.mean(0)).norm(dim=1).max())
    print(f"{len(pictures)} photos at {width}x{height}, over {size:.0f} m")

    # Start from COLMAP's dense points, each a small dull ball the color of its point.
    point = np.dtype("<f4, <f4, <f4, <f4, <f4, <f4, u1, u1, u1")  # place, facing, color
    cloud = np.fromfile(dense / "fused.ply", point, offset=ply_start(dense / "fused.ply"))
    points = scale * np.c_[cloud["f0"], cloud["f1"], cloud["f2"]] @ turn.T + shift
    # The 1 m cells within REACH of a point. COLMAP has no points in the sky, and the
    # gaussians that end up there to color it sit between the camera and the ground.
    corner = torch.tensor(points.min(0) - REACH - 1, dtype=torch.float32, device="cuda")
    cells = torch.zeros(*np.ceil(np.ptp(points, 0) + 2 * REACH + 2).astype(int), device="cuda")
    at = tuple(torch.tensor(points, device="cuda").sub(corner).long().T)
    cells.index_put_(at, torch.ones(len(points), device="cuda"), accumulate=True)
    # A cell with one or two points is COLMAP's own mistake, not a surface.
    cells = F.max_pool3d((cells >= 3).float()[None, None], 2 * REACH + 1, 1, REACH)[0, 0] > 0
    span = torch.tensor(cells.shape, device="cuda")

    def stray(means: torch.Tensor) -> torch.Tensor:
        cell = torch.floor(means - corner).long()
        inside = ((cell >= 0) & (cell < span)).all(1)
        inside[inside.clone()] = cells[tuple(cell[inside].T)]
        return ~inside

    chosen = np.random.default_rng(0).choice(len(cloud), min(POINTS, len(cloud)), replace=False)
    cloud, points = cloud[chosen], points[chosen]
    gap = np.sqrt((cKDTree(points).query(points, 4)[0][:, 1:] ** 2).mean(1))  # to the nearest three
    rgb = torch.from_numpy(np.c_[cloud["f6"], cloud["f7"], cloud["f8"]] / 255.0)
    colors = torch.zeros(len(points), 16, 3)
    colors[:, 0] = (rgb - 0.5) / 0.28209479177387814
    splats = torch.nn.ParameterDict(
        {
            "means": torch.tensor(points, dtype=torch.float32),
            "scales": torch.log(torch.tensor(gap, dtype=torch.float32))[:, None].repeat(1, 3),
            "quats": torch.rand(len(points), 4),
            "opacities": torch.logit(torch.full((len(points),), 0.1)),
            "sh0": colors[:, :1],
            "shN": colors[:, 1:],
        }
    ).to("cuda")
    rates = RATES | {"means": RATES["means"] * size}
    optimizers = {
        name: torch.optim.Adam([{"params": splats[name], "lr": rate, "name": name}], eps=1e-15)
        for name, rate in rates.items()
    }
    slowing = torch.optim.lr_scheduler.ExponentialLR(optimizers["means"], gamma=0.01 ** (1 / STEPS))
    # gsplat's rule for when to split, copy and drop gaussians. Its numbers are for 30,000 steps.
    longer = STEPS // 30_000
    strategy = DefaultStrategy(
        refine_start_iter=500 * longer,
        refine_stop_iter=15_000 * longer,
        refine_every=100 * longer,
        reset_every=3000 * longer,
    )
    strategy.check_sanity(splats, optimizers)
    state = strategy.initialize_state(scene_scale=size)

    for step in range(STEPS):
        if step % len(pictures) == 0:
            order = torch.randperm(len(pictures))
        i = int(order[step % len(pictures)])
        drawn, _, info = rasterization(
            splats["means"],
            splats["quats"],
            torch.exp(splats["scales"]),
            torch.sigmoid(splats["opacities"]),
            torch.cat([splats["sh0"], splats["shN"]], 1),
            views[i : i + 1],
            K[None],
            width,
            height,
            sh_degree=min(step // (1000 * longer), 3),
            render_mode="RGB+ED",
            packed=False,
        )
        strategy.step_pre_backward(splats, optimizers, state, step, info)
        picture = pictures[i].to("cuda")[None] / 255.0
        color, depth = drawn[..., :3], drawn[0, ..., 3]
        apart = (color - picture).abs().mean()
        alike = similarity(color.permute(0, 3, 1, 2), picture.permute(0, 3, 1, 2))
        loss = 0.8 * apart + 0.2 * (1 - alike)
        measured = F.interpolate(depths[i].to("cuda")[None, None], (height, width))[0, 0]
        known = (measured > 0) & (depth > 0)
        # Compared as one over the distance, so that near things count for more.
        off = (1 / depth[known] - 1 / measured[known]).abs().mean()
        loss = loss + HOLD * size * off
        loss.backward()
        for optimizer in optimizers.values():
            optimizer.step()
            optimizer.zero_grad(set_to_none=True)
        slowing.step()
        strategy.step_post_backward(splats, optimizers, state, step, info, packed=False)
        if step % 2000 == 0:
            count = len(splats["means"]) / 1e6
            print(
                f"step {step}: {count:.1f} million gaussians, photo {apart:.3f}, distance {off:.4f}",
                flush=True,
            )

    means = splats["means"].detach()
    keep = ~stray(means)
    flown = cKDTree(centers[:, :2].cpu().numpy())
    keep &= torch.tensor(flown.query(means[:, :2].cpu().numpy())[0] <= EDGE, device="cuda")
    keep &= torch.exp(splats["scales"]).amax(1) <= BIG
    keep &= torch.sigmoid(splats["opacities"]) >= FAINT
    print(f"kept {int(keep.sum())} of {len(keep)} gaussians")
    out.parent.mkdir(parents=True, exist_ok=True)
    export_splats(
        splats["means"][keep],
        splats["scales"][keep],
        splats["quats"][keep],
        splats["opacities"][keep],
        splats["sh0"][keep],
        splats["shN"][keep],
        format="ply",
        save_to=str(out),
    )
    print(out)


def ply_start(file: Path) -> int:
    """Where the numbers begin in a binary .ply file."""
    with open(file, "rb") as f:
        return f.read(4000).index(b"end_header\n") + 11
