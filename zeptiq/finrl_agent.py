"""
Zeptiq FinRL Agent — Reinforcement Learning for Options Position Management
===========================================================================
Uses Stable-Baselines3 PPO to learn optimal position adjustments
based on real-time Greeks, P&L, IV, DTE, and VIX.

Dependencies:
    pip install stable-baselines3 gymnasium numpy pandas
"""

import os
import logging
from typing import Optional, Dict, Any, Tuple

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Action constants
# ---------------------------------------------------------------------------
ACTION_HOLD = 0
ACTION_ADD = 1
ACTION_REDUCE = 2
ACTION_ROLL = 3
ACTION_HEDGE_DELTA = 4
ACTION_CLOSE = 5

ACTION_NAMES = {
    ACTION_HOLD: "HOLD",
    ACTION_ADD: "ADD_POSITION",
    ACTION_REDUCE: "REDUCE_POSITION",
    ACTION_ROLL: "ROLL",
    ACTION_HEDGE_DELTA: "HEDGE_DELTA",
    ACTION_CLOSE: "CLOSE_ALL",
}

NUM_ACTIONS = len(ACTION_NAMES)


# ---------------------------------------------------------------------------
# Gymnasium environment
# ---------------------------------------------------------------------------
class OptionsPositionEnv:
    """
    Custom Gymnasium-compatible environment for options position management.

    State (8 dimensions):
        0  delta        – net portfolio delta
        1  gamma        – net portfolio gamma
        2  vega         – net portfolio vega
        3  theta        – net portfolio theta
        4  unrealised_pnl – current unrealised P&L (₹)
        5  dte          – days to expiry (nearest leg)
        6  iv           – implied volatility of ATM option
        7  vix          – India VIX level

    Action (discrete, 6 choices):
        0: HOLD
        1: ADD_POSITION
        2: REDUCE_POSITION
        3: ROLL
        4: HEDGE_DELTA
        5: CLOSE_ALL
    """

    metadata = {"render_modes": []}

    def __init__(self, data: Optional[np.ndarray] = None, max_steps: int = 375):
        """
        Args:
            data: Optional preloaded state trajectory of shape (T, 8).
                  If None, random data is generated (useful for smoke tests).
            max_steps: Maximum episode length (default 375 ≈ 1 trading day
                       at 1-minute granularity).
        """
        try:
            import gymnasium as gym
        except ImportError:
            import gym  # type: ignore[no-redef]

        self.observation_space = gym.spaces.Box(
            low=-np.inf, high=np.inf, shape=(8,), dtype=np.float32
        )
        self.action_space = gym.spaces.Discrete(NUM_ACTIONS)

        self.max_steps = max_steps
        self._data = data
        self._step = 0
        self._state = np.zeros(8, dtype=np.float32)
        self._done = False

    # ------------------------------------------------------------------
    def reset(
        self,
        seed: Optional[int] = None,
        options: Optional[dict] = None,
    ) -> Tuple[np.ndarray, dict]:
        """Reset environment to initial state."""
        if seed is not None:
            np.random.seed(seed)

        self._step = 0
        self._done = False

        if self._data is not None:
            self._state = self._data[0].astype(np.float32)
        else:
            # Random initial state for training / smoke tests
            self._state = np.array(
                [
                    np.random.uniform(-1.0, 1.0),   # delta
                    np.random.uniform(0.0, 0.1),     # gamma
                    np.random.uniform(-0.5, 0.5),    # vega
                    np.random.uniform(-500, 0),       # theta (always negative for sellers)
                    0.0,                              # unrealised P&L starts at 0
                    np.random.uniform(0, 30),         # DTE
                    np.random.uniform(10, 40),        # IV
                    np.random.uniform(10, 30),        # VIX
                ],
                dtype=np.float32,
            )
        return self._state.copy(), {}

    # ------------------------------------------------------------------
    def step(self, action: int) -> Tuple[np.ndarray, float, bool, bool, dict]:
        """
        Execute one time step.

        Returns (observation, reward, terminated, truncated, info).
        """
        assert self.action_space.contains(action), f"Invalid action {action}"

        prev_pnl = self._state[4]

        # Advance state
        self._step += 1
        if self._data is not None and self._step < len(self._data):
            self._state = self._data[self._step].astype(np.float32)
        else:
            self._state = self._simulate_next(action)

        # Apply action effects
        self._apply_action(action)

        # Calculate reward
        reward = self._compute_reward(prev_pnl, action)

        # Check termination
        terminated = False
        truncated = self._step >= self.max_steps

        # Auto-terminate if drawdown too large
        if self._state[4] < -5000:
            terminated = True
            reward -= 10.0  # large penalty

        self._done = terminated or truncated

        info = {
            "step": self._step,
            "action_name": ACTION_NAMES[action],
            "pnl": float(self._state[4]),
        }

        return self._state.copy(), reward, terminated, truncated, info

    # ------------------------------------------------------------------
    def _simulate_next(self, action: int) -> np.ndarray:
        """Generate a synthetic next state (for training without real data)."""
        noise = np.random.normal(0, 0.02, size=8).astype(np.float32)
        state = self._state.copy() + noise

        # DTE always decreases
        state[5] = max(0, self._state[5] - (1.0 / 375.0))

        # theta decays P&L
        state[4] = self._state[4] + self._state[3] / 375.0

        return state

    # ------------------------------------------------------------------
    def _apply_action(self, action: int):
        """Modify state based on action taken."""
        if action == ACTION_HOLD:
            # Maintain current position; no state modifications needed
            logger.debug("Action: HOLD - no changes applied to state")
        elif action == ACTION_ADD:
            self._state[0] *= 1.2   # increase delta exposure
            self._state[2] *= 1.2   # increase vega
        elif action == ACTION_REDUCE:
            self._state[0] *= 0.5
            self._state[2] *= 0.5
        elif action == ACTION_ROLL:
            self._state[5] += 7.0   # extend DTE by a week
            self._state[4] -= 50.0  # pay some roll cost
        elif action == ACTION_HEDGE_DELTA:
            self._state[0] *= 0.1   # flatten delta
        elif action == ACTION_CLOSE:
            self._state[0] = 0.0
            self._state[2] = 0.0
            self._state[3] = 0.0

    # ------------------------------------------------------------------
    def _compute_reward(self, prev_pnl: float, action: int) -> float:
        """
        Risk-adjusted reward:
            + P&L improvement
            - penalty for large delta exposure
            - small penalty for excessive trading (action != HOLD)
        """
        pnl_change = self._state[4] - prev_pnl

        # Sharpe-like: reward positive P&L, penalise volatility
        reward = pnl_change / 100.0

        # Penalise large unhedged delta
        abs_delta = abs(self._state[0])
        if abs_delta > 0.5:
            reward -= 0.1 * abs_delta

        # Small transaction cost for non-HOLD actions
        if action != ACTION_HOLD:
            reward -= 0.05

        return float(reward)


# ---------------------------------------------------------------------------
# PPO wrapper
# ---------------------------------------------------------------------------
class FinRLPositionManager:
    """
    High-level wrapper around Stable-Baselines3 PPO targeting
    the OptionsPositionEnv.

    Usage:
        mgr = FinRLPositionManager()
        mgr.train(total_timesteps=10_000)
        action = mgr.predict(state_vector)
        mgr.save("models/finrl_ppo")
        mgr.load("models/finrl_ppo")
    """

    def __init__(
        self,
        env: Optional[OptionsPositionEnv] = None,
        learning_rate: float = 3e-4,
        n_steps: int = 256,
        batch_size: int = 64,
        policy_kwargs: Optional[dict] = None,
    ):
        self.env = env or OptionsPositionEnv()
        self.learning_rate = learning_rate
        self.n_steps = n_steps
        self.batch_size = batch_size
        self.policy_kwargs = policy_kwargs or {
            "net_arch": [64, 64],
        }
        self.model = None
        self._build_model()

    def _build_model(self):
        """Initialise the SB3 PPO model."""
        try:
            from stable_baselines3 import PPO

            self.model = PPO(
                "MlpPolicy",
                self.env,
                learning_rate=self.learning_rate,
                n_steps=self.n_steps,
                batch_size=self.batch_size,
                policy_kwargs=self.policy_kwargs,
                verbose=0,
            )
            logger.info("PPO model initialised")
        except ImportError:
            logger.error(
                "stable-baselines3 not installed. "
                "Install via: pip install stable-baselines3"
            )
            raise

    def train(self, total_timesteps: int = 10_000) -> None:
        """Train the PPO agent."""
        assert self.model is not None, "Model not initialised"
        logger.info("Training PPO for %d timesteps …", total_timesteps)
        self.model.learn(total_timesteps=total_timesteps)
        logger.info("Training complete")

    def predict(self, obs: np.ndarray, deterministic: bool = True) -> int:
        """
        Given a state vector, return the recommended action index.

        Args:
            obs: np.ndarray of shape (8,).
            deterministic: If True, use greedy policy.

        Returns:
            Action index (0–5).
        """
        assert self.model is not None, "Model not initialised"
        action, _states = self.model.predict(obs, deterministic=deterministic)
        return int(action)

    def predict_with_info(
        self, obs: np.ndarray
    ) -> Dict[str, Any]:
        """Predict and return both action index and human-readable name."""
        action = self.predict(obs)
        return {
            "action": action,
            "action_name": ACTION_NAMES[action],
        }

    def save(self, path: str) -> None:
        """Save model weights to disk."""
        assert self.model is not None
        self.model.save(path)
        logger.info("Model saved to %s", path)

    def load(self, path: str) -> None:
        """Load model weights from disk."""
        from stable_baselines3 import PPO

        self.model = PPO.load(path, env=self.env)
        logger.info("Model loaded from %s", path)
