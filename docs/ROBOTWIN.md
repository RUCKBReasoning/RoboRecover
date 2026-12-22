# RoboTwin 2.0 evaluation

[Install RoboTwin](#install-robotwin) · [Run a policy](#run-a-policy) · [Read results](#read-results)

## Install RoboTwin

Use Linux with Python 3.10, SAPIEN 3.0.0b1 with CPU PhysX, MPLib 0.2.1 and a Vulkan-capable NVIDIA driver. Follow the [installation guide](https://robotwin-platform.github.io/doc/usage/robotwin-install.html) to download the assets and robot descriptions.

Use the RoboTwin revision in [dependencies.lock.json](../dependencies.lock.json). Set the [shared paths and install the overlay](../README.md#set-up-evaluation-adapters) with `COMPONENT=RoboTwin`. In the simulator terminal, run these commands before the [scene preview](../README.md#quick-start).

```bash
export ROBOTWIN_ROOT="$PROJECTS/RoboTwin"
export ROBOTWIN_SKIP_CUROBO_PLANNER=1
python -m pip install numpy pillow
python -m pip check
python -c "from importlib.metadata import version; print(version('sapien'), version('mplib'))"
```

Both modes can initialize scenes without online planning. For policies that issue end-effector commands, install [cuRobo](https://github.com/NVlabs/curobo/tree/d64c4b005459db10c5dd867d8b30a87d5bda9bdb) and enable planning before launching the evaluator.

## Run a policy

Set the [shared paths](../README.md#set-up-evaluation-adapters) in both terminals. Install the selected model in its own environment and apply its overlay once. Pi0.5 uses the existing RoboTwin overlay.

| Policy | Overlay | Installation | Weights |
| --- | --- | --- | --- |
| [X-VLA](#x-vla) | `X-VLA` | [Deployment guide](https://github.com/2toinf/X-VLA/tree/main/evaluation/robotwin-2.0) | [X-VLA-RoboTwin2](https://huggingface.co/2toINF/X-VLA-RoboTwin2) |
| [LingBot-VLA](#lingbot-vla) | `lingbot-vla` | [LingBot-VLA](https://github.com/Robbyant/lingbot-vla) | [RoboTwin policy](https://huggingface.co/robbyant/lingbot-vla-4b-posttrain-robotwin) and [Qwen2.5-VL](https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct) |
| [SmolVLA](#smolvla) | `lerobot` | [LeRobot](https://huggingface.co/docs/lerobot/smolvla) | Your RoboTwin checkpoint, processor and statistics |
| [Pi0.5](#pi05) | `RoboTwin` | [Bundled policy](https://github.com/RoboTwin-Platform/RoboTwin/tree/main/policy) | Your RoboTwin checkpoint and normalization assets |

In the **simulator terminal**, choose `replay` or `snapshot` on the first line and prepare all 200 scenarios.

```bash
export MODE=replay
export REPEAT=1
export RUN_ID="$MODE-r$REPEAT"
export ROBOTWIN_ROOT="$PROJECTS/RoboTwin"
export ROBOTWIN_SKIP_CUROBO_PLANNER=1
export ROBOTWIN_INPUT="$ROBORECOVER_RUNS/robotwin_test.txt"
python "$ROBORECOVER_ROOT/tools/prepare_data.py" --platform robotwin --split test \
  --data-root "$ROBORECOVER_DATA" --output "$ROBOTWIN_INPUT"
```

Start the model server first. Once it is ready, run the matching evaluator from the RoboTwin checkout. Replace example paths with local checkpoint paths.

## X-VLA

**Model server**

```bash
export XVLA_ROOT="$PROJECTS/X-VLA"
cd "$XVLA_ROOT"
python -m deploy --model_path 2toINF/X-VLA-RoboTwin2 \
  --host 127.0.0.1 --port 8010
```

**Evaluator** · X-VLA needs cuRobo after initialization. Install Requests and SciPy in the simulator environment.

```bash
export XVLA_ROOT="$PROJECTS/X-VLA"
cd "$ROBOTWIN_ROOT"
export ROBOTWIN_SKIP_CUROBO_PLANNER=0
python "$XVLA_ROOT/evaluation/robotwin-2.0/eval_ood_replay_xvla.py" \
  --sample-file-list "$ROBOTWIN_INPUT" \
  --xvla-host 127.0.0.1 --xvla-port 8010 \
  --eval-mode "$MODE" --repeat-idx "$REPEAT" \
  --max-infer-steps -1 --num-steps-wait-after-replay 0 --no-save-video \
  --output-dir "$ROBORECOVER_RUNS/robotwin/xvla" --run-name "$RUN_ID"
```

## LingBot-VLA

**Model server** · Use the RGB checkpoint. If its normalization file has moved, supply the matching file with `--norm_path`.

```bash
export LINGBOT_ROOT="$PROJECTS/lingbot-vla"
export LINGBOT_CKPT=/absolute/path/to/lingbot-vla-4b-posttrain-robotwin
export QWEN25_PATH=/absolute/path/to/Qwen2.5-VL-3B-Instruct
cd "$LINGBOT_ROOT"
python -m deploy.lingbot_vla_policy \
  --model_path "$LINGBOT_CKPT" --port 8020 \
  --use_length 25 --num_denoising_step 10
```

**Evaluator** · Install the WebSocket client dependencies in the simulator environment.

```bash
export LINGBOT_ROOT="$PROJECTS/lingbot-vla"
cd "$ROBOTWIN_ROOT"
python "$LINGBOT_ROOT/evaluation/robotwin-2.0/eval_ood_replay_lingbot.py" \
  --sample-file-list "$ROBOTWIN_INPUT" \
  --model-server-host 127.0.0.1 --model-server-port 8020 \
  --eval-mode "$MODE" --repeat-idx "$REPEAT" \
  --max-infer-steps -1 --num-steps-wait-after-replay 0 --no-save-video \
  --append-results-jsonl "$ROBORECOVER_RUNS/robotwin/lingbot/$RUN_ID/results.jsonl" \
  --output-dir "$ROBORECOVER_RUNS/robotwin/lingbot" --run-name "$RUN_ID"
```

## SmolVLA

**Model server** · Activate the LeRobot environment with the SmolVLA dependencies.

```bash
export LEROBOT_ROOT="$PROJECTS/lerobot"
export ROBOTWIN_ROOT="$PROJECTS/RoboTwin"
export SMOLVLA_CKPT=/absolute/path/to/robotwin_smolvla/pretrained_model
cd "$LEROBOT_ROOT"
python robotwin_ood_eval/smolvla_model_server.py \
  --model-path "$SMOLVLA_CKPT" --host 127.0.0.1 --port 8030 \
  --device cuda --action-chunk-size 50 --inference-mode chunk
```

**Evaluator**

```bash
export LEROBOT_ROOT="$PROJECTS/lerobot"
cd "$ROBOTWIN_ROOT"
python "$LEROBOT_ROOT/robotwin_ood_eval/eval_ood_replay_smolvla.py" \
  --sample-file-list "$ROBOTWIN_INPUT" \
  --model-server-host 127.0.0.1 --model-server-port 8030 \
  --eval-mode "$MODE" --repeat-idx "$REPEAT" \
  --max-infer-steps -1 --num-steps-wait-after-replay 0 --no-save-video \
  --append-results-jsonl "$ROBORECOVER_RUNS/robotwin/smolvla/$RUN_ID/results.jsonl" \
  --output-dir "$ROBORECOVER_RUNS/robotwin/smolvla" --run-name "$RUN_ID"
```

## Pi0.5

Place the checkpoint under `$ROBOTWIN_ROOT/policy/pi05/checkpoints/<config>/<model>/<checkpoint-id>/`. Include `params/` and `assets/<robotwin-repo-id>/`. In both terminals, set the three variables to match your checkpoint.

```bash
export PI05_CONFIG=pi05_base_finetune_on_robotwin_clean_randomized_joint_training
export PI05_MODEL=pi05_robotwin2
export PI05_CHECKPOINT=final
```

**Model server** · Prepare the bundled OpenPI environment with `uv sync` in `policy/pi05` before the first run.

```bash
export ROBOTWIN_ROOT="$PROJECTS/RoboTwin"
cd "$ROBOTWIN_ROOT"
policy/pi05/.venv/bin/python script/pi05_model_server_v3.py \
  --host 127.0.0.1 --port 8040 \
  --train-config-name "$PI05_CONFIG" --model-name "$PI05_MODEL" \
  --checkpoint-id "$PI05_CHECKPOINT" --pi0-step 32
```

**Evaluator**

```bash
cd "$ROBOTWIN_ROOT"
python script/eval_ood_replay_then_infer.py \
  --sample-file-list "$ROBOTWIN_INPUT" \
  --model-server-host 127.0.0.1 --model-server-port 8040 \
  --train-config-name "$PI05_CONFIG" --model-name "$PI05_MODEL" \
  --checkpoint-id "$PI05_CHECKPOINT" --pi0-step 32 \
  --eval-mode "$MODE" --repeat-idx "$REPEAT" \
  --max-infer-steps -1 --num-steps-wait-after-replay 0 --no-save-video \
  --output-dir "$ROBORECOVER_RUNS/robotwin/pi05" --run-name "$RUN_ID"
```

## Read results

Open `results.jsonl` and `summary.json` under `$ROBORECOVER_RUNS/robotwin/<policy>/$RUN_ID/`. For another pass, increase `REPEAT` and regenerate `RUN_ID` to keep the trial records separate.

The examples use the task's default action budget (`--max-infer-steps -1`). Follow the [evaluation protocol](../metadata/PROTOCOL.md) to score the run.
