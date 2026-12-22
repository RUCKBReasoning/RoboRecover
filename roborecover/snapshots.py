"""LIBERO snapshot loading. Use only with the matching simulator build and scene."""
from pathlib import Path
import json
import numpy as np


def _check(path, sample_id):
    path = Path(path)
    meta = json.loads(path.with_suffix(".json").read_text())
    if meta["id"] != sample_id or meta["done"] or meta["expected"] != meta["steps"]:
        raise ValueError("Mismatched or incomplete scene")
    return np.load(path, allow_pickle=False)


def restore_libero(env, path, sample_id):
    """Call on a fresh environment after reset and setting the matching episode init."""
    import mujoco, robosuite

    if (mujoco.__version__, robosuite.__version__) != ("3.3.2", "1.4.1"):
        raise ValueError("Use mujoco==3.3.2 and robosuite==1.4.1")
    with _check(path, sample_id) as s:
        if env.get_sim_state().shape != s["snap"].shape:
            raise ValueError("Scene layout differs")
        obs = env.set_init_state(s["snap"])
        robot = env.robots[0]
        robot.gripper.current_action = s["grip"]
        robot.controller.goal_ori = s["ori"]
        robot.controller.goal_pos = s["pos"]
        robot.controller.new_update = True
        env.sim.data.ctrl[:] = s["ctrl"]
        env.sim.data.qacc_warmstart[:] = s["warm"]
        env.env.timestep = int(s["t"])
        env.env.cur_time = env.env.timestep * env.env.control_timestep
        return obs
