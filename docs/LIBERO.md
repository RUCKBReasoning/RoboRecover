# LIBERO evaluation

[Install LIBERO](#install-libero) · [Run a policy](#run-a-policy) · [Read results](#read-results)

## Install LIBERO

Use Python 3.10 on Linux with an NVIDIA GPU and EGL support. Install [this LIBERO revision](https://github.com/Lifelong-Robot-Learning/LIBERO/tree/8f1084e3132a39270c3a13ebe37270a43ece2a01) following the [installation guide](https://github.com/Lifelong-Robot-Learning/LIBERO#installation). LIBERO itself needs no overlay.

```bash
python -m pip install 'mujoco==3.3.2' 'robosuite==1.4.1' numpy pillow
python -m pip check
export MUJOCO_GL=egl
python -c "from libero.libero import get_libero_path; print(get_libero_path('bddl_files'))"
```

Complete the first-run configuration. Check the configured asset, BDDL and initial-state paths. If you use a custom configuration directory, set `LIBERO_CONFIG_PATH` to that directory. Use the [preview command](../README.md#quick-start) to check rendering.

## Run a policy

Choose one row. Follow the linked model installation guide, download the weights and [install the listed overlay](../README.md#set-up-evaluation-adapters). Set the README environment variables in each terminal.

| Policy | Overlay | Installation | Weights |
| --- | --- | --- | --- |
| [Pi0 and Pi0.5](#pi0-and-pi05) | `openpi` | [OpenPI](https://github.com/Physical-Intelligence/openpi#installation) | [LIBERO checkpoints](https://github.com/Physical-Intelligence/openpi#pre-trained-models) |
| [Being-H0.5](#being-h05) | `Being-H` | [Being-H](https://github.com/BeingBeyond/Being-H/tree/594219eaa16097b86d460b3e1040cca0fc4e4b98) | [Being-H05-2B](https://huggingface.co/BeingBeyond/Being-H05-2B_libero) |
| [UniFOLM-VLA](#unifolm-vla) | `unifolm-vla` | [UniFOLM](https://github.com/unitreerobotics/unifolm-vla) | [Policy](https://huggingface.co/unitreerobotics/Unifolm-VLA-Libero) and [backbone](https://huggingface.co/unitreerobotics/Unifolm-VLM-Base) |
| [FastWAM](#fastwam) | `FastWAM` | [FastWAM](https://github.com/yuantianyuan01/FastWAM#environment-setup) | [Weights and statistics](https://huggingface.co/yuanty/fastwam) |
| [Cosmos-Policy](#cosmos-policy) | `cosmos-policy` | [Cosmos](https://github.com/NVlabs/cosmos-policy/blob/main/SETUP.md) | [Predict2-2B](https://huggingface.co/nvidia/Cosmos-Policy-LIBERO-Predict2-2B) |

In the evaluation terminal, prepare the 200 scenarios. Choose `replay` or `snapshot` on the first line. Replace the example checkpoint paths in your policy section.

```bash
export MODE=replay
export RUN_ID="$MODE-r1"
export MUJOCO_GL=egl
export LIBERO_INPUT="$ROBORECOVER_RUNS/libero_test.txt"
python "$ROBORECOVER_ROOT/tools/prepare_data.py" --platform libero --split test \
  --data-root "$ROBORECOVER_DATA" --output "$LIBERO_INPUT"
```

Pi0, Pi0.5 and Being-H use separate model and simulator terminals. For the other policies, install LIBERO in the model environment and check the simulator versions after installing model dependencies.

## Pi0 and Pi0.5

Start the Pi0.5 server in the OpenPI environment.

```bash
cd "$PROJECTS/openpi"
uv run scripts/serve_policy.py --port 8000 policy:checkpoint \
  --policy.config pi05_libero \
  --policy.dir gs://openpi-assets/checkpoints/pi05_libero/
```

Run the client in the LIBERO environment.

```bash
python -m pip install -e "$PROJECTS/openpi/packages/openpi-client"
cd "$PROJECTS/openpi"
python examples/libero/eval_filtered_repro.py \
  --filtered-root "$ROBORECOVER_DATA/libero/test" \
  --sample-file-list "$LIBERO_INPUT" --eval-mode "$MODE" \
  --host 127.0.0.1 --port 8000 --model-tag pi05 \
  --replan-steps 5 --num-steps-wait-after-replay 0 \
  --max-infer-steps -1 --no-save-video \
  --output-dir "$ROBORECOVER_RUNS/libero/pi05" --run-name "$RUN_ID"
```

For Pi0, use `pi0_libero` with the matching checkpoint on the server. Change the client tag and output folder to `pi0`.

## Being-H0.5

Start the server in the Being-H environment.

```bash
export BEINGH_CKPT=/absolute/path/to/Being-H05-2B_libero
export BEINGH_ROOT="$PROJECTS/Being-H"
cd "$BEINGH_ROOT"
python -m BeingH.inference.run_server_vla \
  --model-path "$BEINGH_CKPT" --port 18880 \
  --data-config-name libero_nonorm --dataset-name libero_posttrain \
  --embodiment-tag libero --seed 42 --prompt-template long \
  --max-view-num -1 --no-use-fixed-view --no-enable-rtc
```

Run the client in the LIBERO environment with the Being-H client dependencies installed.

```bash
export BEINGH_ROOT="$PROJECTS/Being-H"
cd "$BEINGH_ROOT"
export PYTHONPATH="$BEINGH_ROOT${PYTHONPATH:+:$PYTHONPATH}"
python -m BeingH.benchmark.libero.eval_filtered_repro_beingh \
  --filtered-root "$ROBORECOVER_DATA/libero/test" \
  --sample-file-list "$LIBERO_INPUT" --eval-mode "$MODE" \
  --host 127.0.0.1 --port 18880 \
  --action-type world_delta --data-config-name libero --exec-chunk-size 8 \
  --num-steps-wait-after-replay 0 --max-infer-steps -1 --no-save-video \
  --output-dir "$ROBORECOVER_RUNS/libero/beingh" --run-name "$RUN_ID"
```

## UniFOLM-VLA

Keep the policy configuration and normalization files with the checkpoint. Supply the VLM backbone separately.

```bash
export UNIFOLM_ROOT="$PROJECTS/unifolm-vla"
export UNIFOLM_CKPT=/absolute/path/to/Unifolm-VLA-Libero
export UNIFOLM_VLM=/absolute/path/to/Unifolm-VLM-Base
cd "$UNIFOLM_ROOT"
export PYTHONPATH="$UNIFOLM_ROOT${PYTHONPATH:+:$PYTHONPATH}"
python -m experiments.LIBERO.eval_filtered_repro_unifolm \
  --pretrained-path "$UNIFOLM_CKPT" --vlm-pretrained-path "$UNIFOLM_VLM" \
  --filtered-root "$ROBORECOVER_DATA/libero/test" \
  --sample-file-list "$LIBERO_INPUT" --eval-mode "$MODE" \
  --resize-size 224 224 --window-size 2 \
  --num-steps-wait-after-replay 0 --max-infer-steps -1 --no-save-video \
  --output-dir "$ROBORECOVER_RUNS/libero/unifolm" --run-name "$RUN_ID"
```

## FastWAM

Prepare the Wan and ActionDiT resources from the model guide. Use the statistics for the selected two-camera checkpoint.

```bash
export FASTWAM_ROOT="$PROJECTS/FastWAM"
export FASTWAM_CKPT=/absolute/path/to/libero_uncond_2cam224.pt
export FASTWAM_STATS=/absolute/path/to/libero_uncond_2cam224_dataset_stats.json
cd "$FASTWAM_ROOT"
export PYTHONPATH="$FASTWAM_ROOT${PYTHONPATH:+:$PYTHONPATH}"
python experiments/libero/eval_filtered_repro_fastwam.py \
  --task-choice libero_uncond_2cam224_1e-4 --ckpt "$FASTWAM_CKPT" \
  --sample-file-list "$LIBERO_INPUT" --gpu-id 0 \
  --eval-mode "$MODE" --num-steps-wait-after-replay 0 \
  --max-infer-steps -1 --no-save-video \
  --output-dir "$ROBORECOVER_RUNS/libero/fastwam" --run-name "$RUN_ID" \
  EVALUATION.dataset_stats_path="$FASTWAM_STATS"
```

## Cosmos-Policy

Follow the [LIBERO environment guide](https://github.com/NVlabs/cosmos-policy/blob/main/LIBERO.md). Mount both repositories and the checkpoint in the container. Set the paths and generate the input list **inside the container**. Run the evaluation with the Cosmos virtual environment.

```bash
export COSMOS_ROOT=/absolute/container/path/to/cosmos-policy
export COSMOS_CKPT=/absolute/container/path/to/checkpoint.pt
export COSMOS_STATS=/absolute/container/path/to/libero_dataset_statistics.json
export COSMOS_TEXT=/absolute/container/path/to/libero_t5_embeddings.pkl
cd "$COSMOS_ROOT"
.venv/bin/python -m cosmos_policy.experiments.robot.libero.run_libero_filtered_repro \
  --config cosmos_predict2_2b_480p_libero__inference_only \
  --ckpt_path "$COSMOS_CKPT" --config_file cosmos_policy/config/config.py \
  --dataset_stats_path "$COSMOS_STATS" --t5_text_embeddings_path "$COSMOS_TEXT" \
  --sample_file_list "$LIBERO_INPUT" --filtered_roots "$ROBORECOVER_DATA/libero/test" \
  --trials_per_sample 1 --num_workers 1 --worker_id 0 \
  --eval_mode "$MODE" --num_steps_wait_after_replay 0 \
  --manifest_max_infer_steps -1 --manifest_save_video False \
  --use_wrist_image True --use_proprio True \
  --normalize_proprio True --unnormalize_actions True \
  --chunk_size 16 --num_open_loop_steps 16 \
  --use_jpeg_compression True --flip_images True \
  --num_denoising_steps_action 5 --ar_future_prediction False --ar_value_prediction False \
  --local_log_dir "$ROBORECOVER_RUNS/libero/cosmos" --manifest_run_name "$RUN_ID"
```

## Read results

Open `results.jsonl` and `summary.json` under `$ROBORECOVER_RUNS/libero/<policy>/$RUN_ID/`. For another pass, use a new `RUN_ID` such as `replay-r2` so the evaluator does not skip completed scenarios.

The default policy budgets are 220 steps for Spatial, 280 for Object, 300 for Goal and 520 for LIBERO-10. Follow the [evaluation protocol](../metadata/PROTOCOL.md) to score the run.
