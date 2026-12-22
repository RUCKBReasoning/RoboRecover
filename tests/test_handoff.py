"""Compare a fresh snapshot restore with replay in each simulator."""
import unittest

import numpy as np

from roborecover import load
from roborecover.loader import robotwin_state


def handoff_state(platform, index, mode):
    env, _, instruction = load(platform, index, mode=mode)
    try:
        if platform == "libero":
            return instruction, {"simulation": env.get_sim_state().copy()}
        return instruction, robotwin_state(env)
    finally:
        if platform == "libero":
            env.close()
        else:
            env.close_env()


class HandoffTest(unittest.TestCase):
    def compare_modes(self, platform, index):
        instruction, expected = handoff_state(platform, index, "replay")
        restored, actual = handoff_state(platform, index, "snapshot")
        self.assertEqual(restored, instruction)
        self.assertEqual(expected.keys(), actual.keys())
        for field in expected:
            with self.subTest(field=field):
                np.testing.assert_allclose(
                    actual[field], expected[field], atol=1e-5, rtol=0
                )

    def test_libero(self):
        self.compare_modes("libero", 75)

    def test_robotwin_joint_actions(self):
        self.compare_modes("robotwin", 0)

    def test_robotwin_recorded_plan(self):
        self.compare_modes("robotwin", 152)
