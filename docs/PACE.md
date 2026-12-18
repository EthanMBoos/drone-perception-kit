# Running on Georgia Tech PACE ICE

Training runs on ICE. `scripts/pace.sh` queues a job and runs the command after
it on the node, so every step is the same `kit` command as on a laptop. Run it
from the clone on a login node, on the campus network or VPN. No container is needed:
PyTorch's wheels run on ICE's nodes as they are.

```bash
ssh YOUR_USERNAME@login-ice.pace.gatech.edu
git clone https://github.com/EthanMBoos/drone-perception-kit.git ~/drone-perception-kit
cd ~/drone-perception-kit
scripts/pace.sh setup
scripts/pace.sh cpu uv run kit fetch graz
scripts/pace.sh cpu uv run kit prepare graz
scripts/pace.sh gpu uv run kit train seg --name b0
scripts/pace.sh results
```

Each command queues a job, returns at once, and prints the path of its log.
Wait for a job to finish before queuing the step that needs it. `squeue --me` shows
`PD` for waiting and `R` for running. `gpu` takes a card name first, as in
`scripts/pace.sh gpu h100 uv run ...`.

`cpu` jobs get 8 cores, 64 GB and 4 hours. A big one, such as the detailed park
model, asks for more:

```bash
scripts/pace.sh cpu uv run kit fetch graz_survey
scripts/pace.sh cpu uv run kit park photos --every 2 --from-photo 0 --width 6000
CPUS=24 MEM=180G HOURS=12 scripts/pace.sh cpu uv run kit park mesh --quality high
scripts/pace.sh cpu uv run kit park tiles
```

The simulator runs on a laptop, so the tileset is then copied there, from the
laptop:

```bash
rsync -a YOUR_USERNAME@login-ice.pace.gatech.edu:scratch/drone-perception-kit/data/graz_survey/tiles/ data/graz_survey/tiles/
```

The detailed model has not been finished or looked at yet.

## Storage

Home on ICE is 30 GB, so the clone goes in home and everything large in scratch.

```text
~/drone-perception-kit/             the git clone; code only
~/scratch/drone-perception-kit/
  data/                     datasets as downloaded, and the prepared arrays
  runs/                     a folder per run, each with a result.json
  hf/                       model weights from the Hugging Face hub
  uv/, venv/                uv and the Python environment
  logs/                     one file per job
```

Scratch is not backed up, and PACE clears old files from it. The datasets can be
downloaded again. A result that matters belongs in `docs/RESULTS.md`.

## Cards

All on partition `ice-gpu`, from `sinfo` on 2026-12-18. `scripts/pace.sh cards`
prints what is free.

| Name | Card | Memory |
|---|---|---|
| `l40s` | L40S | 48 GB |
| `h100` | H100 | 80 GB |
| `h200` | H200 | 141 GB |
| `a100` | A100 | 40 or 80 GB |
| `v100` | V100 | 16 GB |
