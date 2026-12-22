"""Load a RoboRecover test episode. Use the simulator-specific environment."""
from pathlib import Path
import csv
import hashlib
import json
import os
import sys

import numpy as np

from .snapshots import restore_libero
from overlays.RoboTwin.script.robotwin_handoff import (
    replay_steps,
    restore_snapshot,
    robotwin_state,
)

ROOT = Path(__file__).resolve().parents[1]


def record(platform, index, scenarios):
    with (ROOT / "splits" / f"{platform}_test.csv").open() as f:
        rows = list(csv.DictReader(f))
    if not 0 <= index < len(rows):
        raise IndexError(f"{platform} index must be between 0 and {len(rows)-1}")
    row = rows[index]
    raw = (Path(scenarios).resolve() / row["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Scenario checksum mismatch")
    data = json.loads(raw)
    if len(data["actions"]) != int(row["replay_prefix_steps"]):
        raise ValueError("Replay length mismatch")
    return row["sample_id"], data


def _snapshot(path):
    manifest = ROOT / "metadata" / "snapshot-sha256.json"
    digests = json.loads(manifest.read_text())
    for p in (path, path.with_suffix(".json")):
        if (
            hashlib.sha256(p.read_bytes()).hexdigest()
            != digests[str(p.relative_to(ROOT))]
        ):
            raise ValueError(f"Snapshot checksum mismatch: {p.name}")
    return path


def restore_libero_sample(env, scenario_path):
    """Restore a published sample in an adapter's initialized LIBERO environment."""
    path = Path(scenario_path)
    with (ROOT / "splits/libero_test.csv").open() as stream:
        for index, row in enumerate(csv.DictReader(stream)):
            if row["sample_id"] == path.stem:
                if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                    raise ValueError("LIBERO sample does not match the test split")
                archive = _snapshot(ROOT / "snapshots/libero" / f"lb{index:03d}.npz")
                return restore_libero(env, archive, path.stem)
    raise ValueError(f"Unknown LIBERO sample: {path.name}")


def _libero(index, sample_id, scenario, mode):
    from libero.libero import benchmark, get_libero_path
    from libero.libero.envs import OffScreenRenderEnv

    suite = benchmark.get_benchmark_dict()[scenario["task_suite_name"]]()
    task = suite.get_task(scenario["task_id"])
    state = suite.get_task_init_states(scenario["task_id"])[scenario["episode_idx"]]
    bddl = Path(get_libero_path("bddl_files")) / task.problem_folder / task.bddl_file
    env = OffScreenRenderEnv(
        bddl_file_name=str(bddl), camera_heights=256, camera_widths=256
    )
    try:
        env.seed(scenario["seed"])
        env.reset()
        env.set_init_state(state)
        if mode == "snapshot":
            obs = restore_libero(
                env,
                _snapshot(ROOT / "snapshots/libero" / f"lb{index:03d}.npz"),
                sample_id,
            )
        else:
            for action in scenario["actions"]:
                obs, _, done, _ = env.step(action)
                if done:
                    raise RuntimeError("Task ended during replay")
        return env, obs, task.language
    except Exception:
        env.close()
        raise


def _robotwin(path, scenario, mode):
    if "ROBOTWIN_ROOT" in os.environ:
        sys.path.insert(0, str(Path(os.environ["ROBOTWIN_ROOT"]).resolve() / "script"))
    from robotwin_trace_utils import (
        setup_robotwin_paths,
        build_task_args,
        class_decorator,
        initial_state_error,
    )

    setup_robotwin_paths()
    args = build_task_args(scenario["task_name"], scenario["task_config"])
    env = class_decorator(scenario["task_name"])
    try:
        env.setup_demo(
            now_ep_num=scenario["episode_idx"],
            seed=scenario["seed"],
            is_test=True,
            **args,
        )
        env.set_instruction(instruction=scenario["instruction"])
        limit = env.step_lim
        error = initial_state_error(env.get_obs(), scenario["initial_state"])
        if error.exceeds_tolerance(
            joint_tol=0.05, endpose_pos_tol=0.02, endpose_rot_tol=0.15, gripper_tol=0.05
        ):
            raise ValueError(f"Initial state mismatch: {error}")
        if mode == "snapshot":
            obs = restore_snapshot(env, path, scenario, ROOT)
        else:
            env.step_lim = max(limit, len(scenario["actions"]))
            for _ in replay_steps(env, path, scenario, ROOT):
                if env.eval_success:
                    raise RuntimeError("Task ended during replay")
            if env.take_action_cnt != len(scenario["actions"]):
                raise RuntimeError("Incomplete replay")
            obs = env.get_obs()
        env.step_lim = limit
        env.take_action_cnt = 0
        return env, obs, scenario["instruction"]
    except Exception:
        env.close_env()
        raise


def load(
    platform: str,
    index: int,
    scenarios: Path = ROOT / "scenarios",
    mode: str = "replay",
):
    """Return env, observation and instruction for a zero-based test CSV index."""
    if platform not in ("libero", "robotwin") or mode not in ("replay", "snapshot"):
        raise ValueError("Invalid platform or initialization mode")
    sample_id, scenario = record(platform, index, scenarios)
    if platform == "libero":
        return _libero(index, sample_id, scenario, mode)
    path = Path(scenarios).resolve() / "robotwin/test" / f"{sample_id}.json"
    return _robotwin(path, scenario, mode)
