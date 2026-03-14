"""
Tests for zeptiq/finrl_agent.py
Tests the Gymnasium environment logic and PPO wrapper initialisation.
"""

import unittest
import numpy as np
from unittest.mock import patch, MagicMock

from zeptiq.finrl_agent import (
    OptionsPositionEnv,
    ACTION_HOLD,
    ACTION_ADD,
    ACTION_REDUCE,
    ACTION_ROLL,
    ACTION_HEDGE_DELTA,
    ACTION_CLOSE,
    NUM_ACTIONS,
    ACTION_NAMES,
)


class TestOptionsPositionEnv(unittest.TestCase):
    """Unit tests for the OptionsPositionEnv gymnasium environment."""

    def setUp(self):
        self.env = OptionsPositionEnv(max_steps=50)

    def test_reset_returns_valid_state(self):
        obs, info = self.env.reset(seed=42)
        self.assertEqual(obs.shape, (8,))
        self.assertIsInstance(info, dict)

    def test_action_space_size(self):
        self.assertEqual(self.env.action_space.n, NUM_ACTIONS)

    def test_observation_space_shape(self):
        self.assertEqual(self.env.observation_space.shape, (8,))

    def test_step_returns_correct_tuple(self):
        self.env.reset(seed=42)
        obs, reward, terminated, truncated, info = self.env.step(ACTION_HOLD)
        self.assertEqual(obs.shape, (8,))
        self.assertIsInstance(reward, float)
        self.assertIsInstance(terminated, bool)
        self.assertIsInstance(truncated, bool)
        self.assertIn("action_name", info)

    def test_all_actions_valid(self):
        """Ensure every action in the action space can be executed."""
        self.env.reset(seed=42)
        for action in range(NUM_ACTIONS):
            obs, reward, term, trunc, info = self.env.step(action)
            self.assertEqual(info["action_name"], ACTION_NAMES[action])

    def test_episode_truncates_at_max_steps(self):
        self.env.reset(seed=42)
        truncated = False
        for _ in range(60):  # more than max_steps=50
            _, _, terminated, truncated, _ = self.env.step(ACTION_HOLD)
            if terminated or truncated:
                break
        self.assertTrue(truncated or terminated)

    def test_close_action_zeroes_greeks(self):
        self.env.reset(seed=42)
        self.env.step(ACTION_CLOSE)
        self.assertAlmostEqual(self.env._state[0], 0.0)  # delta
        self.assertAlmostEqual(self.env._state[2], 0.0)  # vega

    def test_roll_action_extends_dte(self):
        self.env.reset(seed=42)
        initial_dte = self.env._state[5]
        self.env.step(ACTION_ROLL)
        # After roll, DTE should increase by ~7 (minus noise)
        self.assertGreater(self.env._state[5], initial_dte)

    def test_hedge_delta_reduces_delta(self):
        self.env.reset(seed=42)
        # Force a large delta
        self.env._state[0] = 1.0
        self.env.step(ACTION_HEDGE_DELTA)
        self.assertLess(abs(self.env._state[0]), 0.5)

    def test_data_driven_env(self):
        """Test the environment with pre-loaded data."""
        data = np.random.randn(100, 8).astype(np.float32)
        env = OptionsPositionEnv(data=data, max_steps=100)
        obs, _ = env.reset()
        np.testing.assert_array_equal(obs, data[0])


class TestFinRLPositionManagerImport(unittest.TestCase):
    """Test that FinRLPositionManager can be imported (SB3 may not be installed)."""

    def test_import(self):
        try:
            from zeptiq.finrl_agent import FinRLPositionManager
            self.assertTrue(True)
        except ImportError:
            self.skipTest("stable-baselines3 not installed")


if __name__ == "__main__":
    unittest.main()
