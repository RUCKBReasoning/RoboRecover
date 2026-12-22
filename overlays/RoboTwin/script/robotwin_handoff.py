"""RoboTwin handoff shared by the scenario loader and installed policy adapters."""
import csv
import hashlib
import json
import os
from pathlib import Path

import numpy as np


def _archive(path, scenario, root):
    path = Path(path).resolve()
    if root is None:
        root = Path(os.environ.get("ROBORECOVER_ROOT") or path.parents[3])
    with (root / "splits/robotwin_test.csv").open() as stream:
        for index, row in enumerate(csv.DictReader(stream)):
            if row["sample_id"] == path.stem:
                break
        else:
            raise ValueError(f"Unknown RoboRecover scenario: {path.name}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
        raise ValueError("Replay input does not match the test split")
    archive = root / "snapshots/robotwin" / f"rt{index:03d}.npz"
    hashes = json.loads((root / "metadata/snapshot-sha256.json").read_text())
    for file in (archive, archive.with_suffix(".json")):
        if (
            hashlib.sha256(file.read_bytes()).hexdigest()
            != hashes[file.relative_to(root).as_posix()]
        ):
            raise ValueError(f"Corrupt handoff file: {file.name}")
    meta = json.loads(archive.with_suffix(".json").read_text())
    if (
        meta["id"] != path.stem
        or meta["done"]
        or meta["steps"] != len(scenario["actions"])
        or meta["expected"] != meta["steps"]
    ):
        raise ValueError("Mismatched or incomplete handoff")
    return archive


def _arm_plan(data, side, steps):
    offsets = data[side + "_offsets"]
    position = data[side + "_position"]
    velocity = data[side + "_velocity"]
    if (
        offsets.shape != (steps + 1,)
        or offsets[0] != 0
        or np.any(np.diff(offsets) <= 0)
        or position.shape != (offsets[-1], 6)
        or velocity.shape != position.shape
        or not np.isfinite(position).all()
        or not np.isfinite(velocity).all()
    ):
        raise ValueError(f"Invalid {side} joint trajectory")
    return [
        dict(status="Success", position=position[a:b], velocity=velocity[a:b])
        for a, b in zip(offsets[:-1], offsets[1:])
    ]


def replay_steps(env, path, scenario, root=None):
    """Yield completed prefix steps without re-planning or changing policy control."""
    actions = scenario["actions"]
    kind = scenario.get("action_type", "qpos")
    if kind == "ee":
        with np.load(_archive(path, scenario, root), allow_pickle=False) as data:
            left, right = (
                _arm_plan(data, side, len(actions)) for side in ("left", "right")
            )
    elif kind != "qpos":
        raise ValueError(f"Unsupported action type: {kind}")
    for i, action in enumerate(actions):
        command = np.asarray(action, dtype=np.float64)
        if kind == "ee":
            env.take_action(command, action_type=kind, joint_plan=(left[i], right[i]))
        else:
            env.take_action(command, action_type=kind)
        yield i + 1


def robotwin_state(env):
    bodies = list(env.scene.physx_system.rigid_dynamic_components)
    articulations = env.scene.get_all_articulations()
    return dict(
        poses=np.asarray([np.r_[c.entity.pose.p, c.entity.pose.q] for c in bodies]),
        vel=np.asarray(
            [np.r_[c.get_linear_velocity(), c.get_angular_velocity()] for c in bodies]
        ),
        qpos=np.concatenate([a.get_qpos() for a in articulations]),
        qvel=np.concatenate([a.get_qvel() for a in articulations]),
        roots=np.asarray(
            [np.r_[a.get_root_pose().p, a.get_root_pose().q] for a in articulations]
        ),
    )


def _unpack(env, s):
    from importlib.metadata import version

    if version("sapien") != "3.0.0b1":
        raise ValueError("Use sapien==3.0.0b1")
    system = env.scene.physx_system
    joints = [
        j for a in env.scene.get_all_articulations() for j in a.get_active_joints()
    ]
    if len(system.pack()) != s["packed"].size or len(joints) != len(s["drives"]):
        raise ValueError("Scene layout differs")
    system.unpack(s["packed"].tobytes())
    for j, (pos, vel) in zip(joints, s["drives"]):
        j.set_drive_target(pos)
        j.set_drive_velocity_target(vel)
    env.robot.left_gripper_val, env.robot.right_gripper_val = s["grip"]
    env.take_action_cnt = int(s["steps"])
    return env.get_obs()


def restore_snapshot(env, path, scenario, root=None):
    archive = _archive(path, scenario, root)
    with np.load(archive, allow_pickle=False) as s:
        meta = json.loads(archive.with_suffix(".json").read_text())
        names = [c.entity.name for c in env.scene.physx_system.rigid_dynamic_components]
        if (
            meta["objects"] != names
            or meta["task"] != scenario["task_name"]
            or meta["seed"] != scenario["seed"]
        ):
            raise ValueError("Entity order or task mismatch")
        for key, x in robotwin_state(env).items():
            if x.shape != s["start_" + key].shape or not np.allclose(
                x, s["start_" + key], atol=1e-5, rtol=0
            ):
                raise ValueError("Initial state mismatch for " + key)
        if scenario["task_name"] == "put_object_cabinet" and not hasattr(
            env, "arm_tag"
        ):
            # The public patch sets the task arm on the first success check.
            env.check_success()
        obs = _unpack(env, s)
        for key, x in robotwin_state(env).items():
            if not np.allclose(x, s[key], atol=1e-5, rtol=0):
                raise ValueError("Snapshot state mismatch for " + key)
        env.take_action_cnt = 0
        return obs
