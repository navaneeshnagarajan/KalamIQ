"""
Strategy services package.

Contains async strategy implementations migrated from thetakine/:
- base.py — AsyncBaseStrategy abstract class
- straddle.py — ATM short straddle with rolling adjustments
- strangle.py — OI-based strangle with premium doubling adjustments
- orb_scalp.py — Opening range breakout scalper
- regime.py — VIX/ADX/PCR regime detector
- manager.py — Strategy lifecycle manager
"""

from api.services.strategies.base import AsyncBaseStrategy, is_trading_day
from api.services.strategies.manager import (
    StrategyManager,
    get_strategy_manager,
    init_strategy_manager,
    shutdown_strategy_manager,
)
from api.services.strategies.orb_scalp import ORBScalpStrategy
from api.services.strategies.regime import RegimeDetector, classify_regime
from api.services.strategies.straddle import StraddleStrategy
from api.services.strategies.strangle import StrangleStrategy

__all__ = [
    "AsyncBaseStrategy",
    "is_trading_day",
    "StrategyManager",
    "get_strategy_manager",
    "init_strategy_manager",
    "shutdown_strategy_manager",
    "RegimeDetector",
    "classify_regime",
    "StraddleStrategy",
    "StrangleStrategy",
    "ORBScalpStrategy",
]
