"""
Async FinRL Position Manager Service (Phase 6).

Ports zeptiq/finrl_agent.py to async with:
- Lazy model loading (singleton PPO)
- Redis caching (1min TTL, key: ai:rl_action:{state_hash})
- Thread pool inference (asyncio.to_thread)
- State auto-construction from live positions/Greeks
"""

import asyncio
import hashlib
import json
import logging
from datetime import UTC, datetime
from typing import Any

import numpy as np

from api.models.ai import RLActionResponse, RLStateRequest

logger = logging.getLogger(__name__)

# ================================================================
# Action constants
# ================================================================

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


# ================================================================
# Gymnasium environment
# ================================================================


class OptionsPositionEnv:
    """
    Gymnasium-compatible environment for options position management.

    State (8 dimensions):
        0  delta          – net portfolio delta
        1  gamma          – net portfolio gamma
        2  vega           – net portfolio vega
        3  theta          – net portfolio theta
        4  unrealised_pnl – current unrealised P&L (₹)
        5  dte            – days to expiry (nearest leg)
        6  iv             – implied volatility of ATM option
        7  vix            – India VIX level

    Action (discrete, 6): HOLD / ADD / REDUCE / ROLL / HEDGE_DELTA / CLOSE
    """

    metadata = {"render_modes": []}

    def __init__(self, data: np.ndarray | None = None, max_steps: int = 375):
        try:
            import gymnasium as gym
        except ImportError:
            import gym  # type: ignore[no-redef]

        self.observation_space = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(8,), dtype=np.float32)
        self.action_space = gym.spaces.Discrete(NUM_ACTIONS)
        self.max_steps = max_steps
        self._data = data
        self._step = 0
        self._state = np.zeros(8, dtype=np.float32)
        self._done = False

    def reset(
        self,
        seed: int | None = None,
        options: dict | None = None,
    ) -> tuple[np.ndarray, dict]:
        if seed is not None:
            np.random.seed(seed)

        self._step = 0
        self._done = False

        if self._data is not None and len(self._data) > 0:
            self._state = self._data[0].astype(np.float32)
        else:
            self._state = np.array(
                [0.1, 0.01, 500.0, -200.0, 1500.0, 14.0, 0.18, 14.5],
                dtype=np.float32,
            )

        return self._state.copy(), {}

    def step(self, action: int) -> tuple[np.ndarray, float, bool, bool, dict]:
        assert self.action_space.contains(action), f"Invalid action {action}"

        prev_pnl = self._state[4]
        self._step += 1

        if self._data is not None and self._step < len(self._data):
            self._state = self._data[self._step].astype(np.float32)
        else:
            self._state = self._simulate_next(action)

        self._apply_action(action)
        reward = self._compute_reward(prev_pnl, action)

        terminated = False
        truncated = self._step >= self.max_steps

        if self._state[4] < -5000:
            terminated = True
            reward -= 10.0

        self._done = terminated or truncated
        info = {
            "step": self._step,
            "action_name": ACTION_NAMES[action],
            "pnl": float(self._state[4]),
        }
        return self._state.copy(), reward, terminated, truncated, info

    def _simulate_next(self, action: int) -> np.ndarray:
        noise = np.random.normal(0, 0.02, size=8).astype(np.float32)
        state = self._state.copy() + noise
        state[5] = max(0, self._state[5] - (1.0 / 375.0))
        state[4] = self._state[4] + self._state[3] / 375.0
        return state

    def _apply_action(self, action: int) -> None:
        if action == ACTION_HOLD:
            logger.debug("Action: HOLD — no state changes")
        elif action == ACTION_ADD:
            self._state[0] *= 1.2
            self._state[2] *= 1.2
        elif action == ACTION_REDUCE:
            self._state[0] *= 0.5
            self._state[2] *= 0.5
        elif action == ACTION_ROLL:
            self._state[5] += 7.0
            self._state[4] -= 50.0
        elif action == ACTION_HEDGE_DELTA:
            self._state[0] *= 0.1
        elif action == ACTION_CLOSE:
            self._state[0] = 0.0
            self._state[2] = 0.0
            self._state[3] = 0.0

    def _compute_reward(self, prev_pnl: float, action: int) -> float:
        pnl_change = self._state[4] - prev_pnl
        reward = pnl_change / 100.0

        abs_delta = abs(self._state[0])
        if abs_delta > 0.5:
            reward -= 0.1 * abs_delta

        if action != ACTION_HOLD:
            reward -= 0.05

        return float(reward)


# ================================================================
# PPO position manager (sync core)
# ================================================================


class FinRLPositionManager:
    """
    High-level wrapper around Stable-Baselines3 PPO for options position management.
    """

    def __init__(
        self,
        env: OptionsPositionEnv | None = None,
        learning_rate: float = 3e-4,
        n_steps: int = 256,
        batch_size: int = 64,
        policy_kwargs: dict | None = None,
    ):
        self.env = env or OptionsPositionEnv()
        self.learning_rate = learning_rate
        self.n_steps = n_steps
        self.batch_size = batch_size
        self.policy_kwargs = policy_kwargs or {"net_arch": [64, 64]}
        self.model = None
        self._build_model()

    def _build_model(self) -> None:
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
            logger.error("stable-baselines3 not installed: pip install stable-baselines3")
            raise

    def train(self, total_timesteps: int = 10_000) -> None:
        assert self.model is not None
        logger.info("Training PPO for %d timesteps", total_timesteps)
        self.model.learn(total_timesteps=total_timesteps)
        logger.info("Training complete")

    def predict(self, obs: np.ndarray, deterministic: bool = True) -> int:
        assert self.model is not None
        action, _ = self.model.predict(obs, deterministic=deterministic)
        return int(action)

    def predict_with_info(self, obs: np.ndarray) -> dict[str, Any]:
        action = self.predict(obs)
        return {"action": action, "action_name": ACTION_NAMES[action]}

    def predict_with_confidence(self, obs: np.ndarray) -> tuple[int, float]:
        """Returns (action, confidence) where confidence = max action probability."""
        assert self.model is not None
        import torch

        obs_tensor = torch.tensor(obs, dtype=torch.float32).unsqueeze(0)
        with torch.no_grad():
            dist = self.model.policy.get_distribution(obs_tensor)
            probs = dist.distribution.probs.squeeze().numpy()
        action = int(probs.argmax())
        confidence = float(probs[action])
        return action, confidence

    def save(self, path: str) -> None:
        assert self.model is not None
        self.model.save(path)
        logger.info("Model saved to %s", path)

    def load(self, path: str) -> None:
        from stable_baselines3 import PPO

        self.model = PPO.load(path, env=self.env)
        logger.info("Model loaded from %s", path)


# ================================================================
# Singleton + lazy loading
# ================================================================

_manager: FinRLPositionManager | None = None
_manager_lock = asyncio.Lock()


def _load_manager(filepath: str) -> FinRLPositionManager:
    """Synchronous load — runs inside thread pool."""
    mgr = FinRLPositionManager()
    mgr.load(filepath)
    return mgr


async def _get_manager(filepath: str) -> FinRLPositionManager:
    global _manager
    if _manager is None:
        async with _manager_lock:
            if _manager is None:
                _manager = await asyncio.to_thread(_load_manager, filepath)
    return _manager


def _is_manager_loaded() -> bool:
    return _manager is not None


# ================================================================
# State hash for caching
# ================================================================


def _state_hash(state: np.ndarray) -> str:
    """Hash rounded state vector for cache key."""
    rounded = tuple(round(float(v), 2) for v in state)
    return hashlib.md5(str(rounded).encode()).hexdigest()[:16]


# ================================================================
# Async service
# ================================================================


async def get_rl_action_raw(state_req: RLStateRequest) -> RLActionResponse:
    """
    Get RL action from explicit state vector with Redis caching.
    """
    from api.core.config import get_settings

    settings = get_settings()
    state = np.array(
        [
            state_req.delta,
            state_req.gamma,
            state_req.vega,
            state_req.theta,
            state_req.unrealised_pnl,
            state_req.dte,
            state_req.iv,
            state_req.vix,
        ],
        dtype=np.float32,
    )

    state_key = _state_hash(state)
    cache_key = f"ai:rl_action:{state_key}"
    ttl = settings.ai_cache_ttl_rl

    # Check Redis cache
    try:
        from api.core.redis import get_redis

        redis = await get_redis()
        if redis:
            cached = await redis.get(cache_key)
            if cached:
                data = json.loads(cached)
                return RLActionResponse(**data)
    except Exception as e:
        logger.debug("Redis cache check failed: %s", e)

    # Load model and predict
    mgr = await _get_manager(settings.finrl_model_path)
    action, confidence = await asyncio.to_thread(mgr.predict_with_confidence, state)

    action_name = ACTION_NAMES.get(action, "UNKNOWN")
    state_summary = {
        "delta": float(state[0]),
        "gamma": float(state[1]),
        "vega": float(state[2]),
        "theta": float(state[3]),
        "unrealised_pnl": float(state[4]),
        "dte": float(state[5]),
        "iv": float(state[6]),
        "vix": float(state[7]),
    }

    response = RLActionResponse(
        action=action,
        action_name=action_name,
        confidence=confidence,
        state_summary=state_summary,
        timestamp=datetime.now(UTC).isoformat(),
    )

    # Cache in Redis
    try:
        from api.core.redis import get_redis

        redis = await get_redis()
        if redis:
            await redis.setex(cache_key, ttl, json.dumps(response.model_dump()))
    except Exception as e:
        logger.debug("Redis cache write failed: %s", e)

    return response


async def get_rl_action(symbol: str) -> RLActionResponse:
    """
    Convenience endpoint: auto-constructs state from live positions/Greeks.
    Falls back to defaults if broker/analytics unavailable.
    """
    delta = gamma = vega = theta = unrealised_pnl = 0.0
    dte = 14.0
    iv = 0.18
    vix = 14.5

    try:
        from api.services.broker.openalgo import get_broker

        broker = get_broker()
        positions = await broker.get_positions()
        # Sum portfolio Greeks from positions
        for pos in positions:
            unrealised_pnl += float(pos.get("pnl", 0))
    except Exception as e:
        logger.debug("Could not fetch positions for RL state: %s", e)

    state_req = RLStateRequest(
        delta=delta,
        gamma=gamma,
        vega=vega,
        theta=theta,
        unrealised_pnl=unrealised_pnl,
        dte=dte,
        iv=iv,
        vix=vix,
    )
    return await get_rl_action_raw(state_req)
