# RoboRecover

RoboRecover tests whether a robot policy can finish a task after an execution error. The policy receives the original instruction and a fresh observation of the scene.

| Test set | Scenarios | Index range | Evaluation guide |
| --- | ---: | --- | --- |
| [LIBERO](splits/libero_test.csv) | 200 | 0–199 | [Setup and policy commands](docs/LIBERO.md) |
| [RoboTwin 2.0](splits/robotwin_test.csv) | 200 | 0–199 | [Setup and policy commands](docs/ROBOTWIN.md) |

The [scenario index](index.csv) pairs each JSON action sequence with its NPZ snapshot. Simulator assets and policy weights are downloaded separately.

## Quick start

```bash
git clone https://github.com/RUCKBReasoning/RoboRecover.git
cd RoboRecover
python tools/verify_dataset.py
```

This checks all 400 scenarios without a simulator. To preview one scene, complete the setup for your simulator and run the matching command from the repository root. Each preview prints the instruction and saves the first camera view without running a policy.

**[LIBERO setup](docs/LIBERO.md#install-libero)**

```bash
python start_scene.py --platform libero --index 75 --mode replay --output libero.png
```

**[RoboTwin setup](docs/ROBOTWIN.md#install-robotwin)**

```bash
python start_scene.py --platform robotwin --index 152 --mode snapshot --output robotwin.png
```

## Initialization modes

Use `--mode` with either preview command.

- `replay` (default) executes the recorded actions from the initial scene.
- `snapshot` loads the saved robot and object poses, velocities and controller state directly.

Use the same mode throughout a run. Contact dynamics can differ after the policy starts.

## Evaluate a policy

1. Follow the [LIBERO](docs/LIBERO.md#run-a-policy) or [RoboTwin](docs/ROBOTWIN.md#run-a-policy) guide to choose a policy and prepare the input list.
2. Run the evaluator with one initialization mode and a fresh output directory.
3. Use the [evaluation protocol](metadata/PROTOCOL.md) to score the trial records.

### Use your own policy

Call `load` in the simulator environment. Use the returned observation for the first prediction. Calling `reset()` would discard the recovery state.

```python
from roborecover import load

env, observation, instruction = load("libero", 75, mode="replay")
try:
    print(instruction)
    # Start your policy loop here with observation and instruction.
finally:
    env.close()
```

For RoboTwin, use `load("robotwin", 152, mode="snapshot")` and `env.close_env()`. Resolve file paths before loading because RoboTwin changes the working directory.

### Set up evaluation adapters

Use Linux with an NVIDIA GPU. In each terminal, start in the RoboRecover directory and set the paths below. Set `PROJECTS` to the directory containing your simulator and model checkouts.

```bash
export ROBORECOVER_ROOT="$PWD"
export PROJECTS=/absolute/path/to/projects
export PYTHONPATH="$ROBORECOVER_ROOT${PYTHONPATH:+:$PYTHONPATH}"
export ROBORECOVER_DATA="$ROBORECOVER_ROOT/scenarios"
export ROBORECOVER_RUNS="$ROBORECOVER_ROOT/runs"
```

An overlay adds evaluation files to an upstream checkout. Use a clean checkout at the revision in [dependencies.lock.json](dependencies.lock.json). Set `COMPONENT` to the name in your platform guide. The example uses `openpi`.

```bash
COMPONENT=openpi
python "$ROBORECOVER_ROOT/tools/install_overlay.py" --component "$COMPONENT" --checkout "$PROJECTS/$COMPONENT"
```

Review the file list, then apply the overlay once for that component. The installer backs up replaced files in `.roborecover-backup`.

```bash
python "$ROBORECOVER_ROOT/tools/install_overlay.py" --component "$COMPONENT" --checkout "$PROJECTS/$COMPONENT" --apply
```

## License

See [Apache 2.0](LICENSE) for repository-authored code and [NOTICE](NOTICE.md) for dataset and third-party terms.
