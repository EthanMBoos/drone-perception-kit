"""Score the depth model's guesses from a simulator run against the simulator's true depth.

kit sim score runs/sim/park --relative

Writes result.json in the run's folder. Frames that are less than half ground (the rest
is sky, or past the edge of the scene) are left out.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from perception_kit.train.metrics import depth_errors, fit_scale_shift, fit_scale_shift_depth


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("run", type=Path, help="the --out folder of a `kit sim` run made with --depth")
    p.add_argument("--relative", action="store_true", help="the model gives inverse depth without scale")
    # The run does not record which model made the guesses, so this has to be said here.
    a = p.parse_args(argv)

    meters, shape, flat = [], [], []
    for guess_file in sorted(a.run.glob("*_guess.npy")):
        guess = np.load(guess_file).astype(np.float32)
        truth = np.load(guess_file.with_name(guess_file.name.replace("_guess", "_depth"))).astype(np.float32)
        truth[~np.isfinite(truth)] = 0  # 0 means no measurement
        if (truth > 0).mean() < 0.5:
            continue
        # The floor to beat: every pixel at the frame's median depth, as if the ground were level.
        flat.append(depth_errors(truth, np.full_like(truth, np.median(truth[truth > 0])))["abs_rel"])
        if a.relative:
            shape.append(depth_errors(truth, fit_scale_shift(truth, guess))["abs_rel"])
        else:
            meters.append(depth_errors(truth, guess)["abs_rel"])
            shape.append(depth_errors(truth, fit_scale_shift_depth(truth, guess))["abs_rel"])
    if not shape:
        raise SystemExit(f"No frames to score in {a.run}. Run `kit sim` with --depth first.")
    result = {"frames_scored": len(shape)}
    # "shape" fits a scale and a shift to each frame's true depth first; see docs/RESULTS.md.
    for name, errors in (("abs_rel_m", meters), ("abs_rel_shape", shape), ("abs_rel_flat_ground", flat)):
        if errors:
            result[name] = {"median": round(float(np.median(errors)), 4), "worst": round(max(errors), 4)}
    (a.run / "result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))
