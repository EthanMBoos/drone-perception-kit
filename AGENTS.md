# AGENTS.md

Research code that changes quickly. This phase tries many models and datasets to
find the ones worth building on. What was measured is in `docs/RESULTS.md`, the
datasets in `docs/DATASETS.md`, and the cluster in `docs/PACE.md`.

## Code

- Write the simple, direct version. No abstractions, options or tests for needs
  that do not exist yet.
- Every step is a `kit` command, listed in `src/perception_kit/cli.py` with
  what it needs (any computer, a GPU, Unreal). Add a new step there, and to the
  numbered path in the README. Code goes in the folder for its stage: `data/`,
  `train/`, `model/` or `sim/`.
- Every experiment is one command that writes `runs/NAME/result.json`. Small
  settings of the same command must run on a laptop as a gut check.
- A model leaves the repo as a folder with `model.onnx` and `model.json`, written
  by `perception_kit.model.export`. Preprocessing and the choice of class are inside
  the ONNX file. `perception_kit.model.predict` must keep working without PyTorch.
- `sim/` is an Unreal Engine 5.8 project with no levels or assets. Unreal only
  renders: Python (`perception_kit.sim.run`) reads the run file, picks every pose
  and runs the models, and sends Unreal one text command per line. Put new
  logic in Python, and keep the C++ small. Keep it a camera, not a drone
  simulator. Never run a model on Google or Cesium ion tiles.
- C++ in `sim/` follows Google's style (`sim/.clang-format`) and uses the
  standard library wherever Unreal does not require its own types: descriptive
  names, no single letters, braces on every `if` that spans lines.
- Datasets are downloaded from their owners by `kit fetch`. None is
  committed or redistributed; most are licensed for non-commercial use only.
- Training runs on PACE ICE, through `scripts/pace.sh`, which only
  queues a job and runs the `kit` command given to it. Say what was run there
  and what was not.
- Units are meters. A depth of 0 means no measurement.
- Before committing: `uv run ruff check . && uv run ruff format . && uv run pytest`.

## Writing

- Plain, full sentences, claim first and then the reason. American spelling, no
  "we".
- State each fact once, in one place. The README is the numbered path a
  newcomer follows, and says what runs on a laptop and what needs a GPU.
- Give measurements, not adjectives, and mark what is untried.
- No dated history of runs. `docs/RESULTS.md` says what holds now.
