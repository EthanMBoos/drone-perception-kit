# AGENTS.md

Research code that changes quickly. This phase tries many models and datasets to
find the ones worth building on. What is not done is in `docs/TODO.md`, the
datasets in `docs/DATASETS.md`, and the cluster in `docs/PACE.md`.

## Code

This is how the repo is laid out today. None of it is fixed: change the layout
when an experiment needs it, and update this section.

- Write the simple, direct version. No abstractions, options or tests for needs
  that do not exist yet. `kit train seg` knows only the Graz
  photos; leave that until a second dataset is used.
- Steps are `kit` commands, listed in `src/perception_kit/cli.py` with what each
  needs (any computer or a GPU). Code is grouped by stage: `data/`, `train/`,
  `model/`, `scene/`, and `sim.py`.
- Training runs write `runs/NAME/result.json`. `kit train seg` has small
  settings that run on a laptop as a gut check.
- A model leaves the repo as a folder with `model.onnx` and `model.json`, written
  by `perception_kit.model.export`. Preprocessing is inside the ONNX file, and
  `perception_kit.model.predict` runs it without PyTorch.
- A scene is a gaussian splat in meters: east, north and up. `scene/build.py`
  makes one from survey photos with COLMAP and gsplat. Each scene has a folder
  in `scenes/` with its `build.json` and its routes; Graz is the only one. Its `check.py`
  grades a run against the survey's laser scans. `scene/render.py` draws it from a camera pose, with the distance at
  every pixel. `sim.py` reads a route file, picks every pose and runs the
  models. It is a camera, not a drone simulator.
- `kit scene` and `kit sim` need an NVIDIA GPU and `uv sync --group scene`.
  gsplat compiles against CUDA the first time it is used, which is why torch is
  pinned in `pyproject.toml`.
- Judging a model is still open. Commands do the mechanical steps and save
  what they made; `notebooks/look.ipynb` is where results are looked at. Do not
  turn a way of scoring into a command until it has been lived with.
- Units are meters. A depth of 0 means no measurement. `kit sim`'s depth files
  mark sky as infinity.
- Before committing: `uv run ruff check . && uv run ruff format . && uv run pytest`.

Two things are fixed, because they are other people's terms:

- No Google map tiles as a scene. Their terms bar running a model on them.
- Datasets are downloaded from their owners by `scripts/fetch.sh`. None is committed
  or redistributed. Two things built from the Graz photos are public: the
  scene, on Hugging Face behind a non-commercial gate, and the few small
  pictures saved in `notebooks/look.ipynb`. Whatever shows them credits the
  Semantic Drone Dataset, as its license asks. All datasets so far are licensed
  for non-commercial use only.

Say what was run on PACE and what was not.

## Papers

`paper/references/paper_catalog.json` lists the papers behind the models. Run
`uv run --with "pymupdf4llm<2" paper/references/build_paper_sources.py` to download each
one into `paper/references/papers/KEY/`: the PDF, a Markdown copy to search, and the
authors' code. Read those before answering a question about how a model works. The folder
is not committed. `paper/main.tex` is a blank manuscript.

## Writing

- Plain, full sentences, claim first and then the reason. American spelling, no
  "we".
- State each fact once, in one place. Keep the README short: what this is,
  the gut check, and pointers. Detail goes in `docs/`.
- Give measurements, not adjectives, and mark what is untried. Say what is not
  done as not done. No score that is fitted to the right answer.
- No dated history of runs.
