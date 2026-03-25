"""
Market Regime Detector (async).

Migrated from thetakine/regime_detector.py to Nova async architecture.

Classifies the current market into one of four regimes:
  TRENDING_UP, TRENDING_DOWN, RANGEBOUND, VOLATILE

Uses VIX, ADX, and PCR as inputs. Fetches live data from OpenAlgo (async).
Strategies consult this before entry decisions.
"""

import logging

import numpy as np

from api.models.strategy import RegimeResponse, RegimeType
from api.services.broker.openalgo import OpenAlgoBroker

logger = logging.getLogger("kalamiq.strategies.regime")


# ── ADX Calculator ───────────────────────────────────────────────────


def compute_adx(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> float:
    """Compute the Average Directional Index from OHLCV arrays.

    Returns ADX value (0-100 scale). Returns 0.0 if insufficient data.
    """
    n = len(highs)
    if n < period * 2 + 1:
        return 0.0

    high = np.array(highs, dtype=float)
    low = np.array(lows, dtype=float)
    close = np.array(closes, dtype=float)

    # True Range
    tr = np.zeros(n)
    tr[0] = high[0] - low[0]
    for i in range(1, n):
        tr[i] = max(
            high[i] - low[i],
            abs(high[i] - close[i - 1]),
            abs(low[i] - close[i - 1]),
        )

    # Directional Movement
    plus_dm = np.zeros(n)
    minus_dm = np.zeros(n)
    for i in range(1, n):
        up_move = high[i] - high[i - 1]
        down_move = low[i - 1] - low[i]
        if up_move > down_move and up_move > 0:
            plus_dm[i] = up_move
        if down_move > up_move and down_move > 0:
            minus_dm[i] = down_move

    def wilder_smooth(arr: np.ndarray, p: int) -> np.ndarray:
        result = np.zeros(len(arr))
        result[p] = np.sum(arr[1 : p + 1])
        for i in range(p + 1, len(arr)):
            result[i] = result[i - 1] - (result[i - 1] / p) + arr[i]
        return result

    atr = wilder_smooth(tr, period)
    smooth_plus_dm = wilder_smooth(plus_dm, period)
    smooth_minus_dm = wilder_smooth(minus_dm, period)

    plus_di = np.zeros(n)
    minus_di = np.zeros(n)
    for i in range(period, n):
        if atr[i] > 0:
            plus_di[i] = 100 * smooth_plus_dm[i] / atr[i]
            minus_di[i] = 100 * smooth_minus_dm[i] / atr[i]

    dx = np.zeros(n)
    for i in range(period, n):
        di_sum = plus_di[i] + minus_di[i]
        if di_sum > 0:
            dx[i] = 100 * abs(plus_di[i] - minus_di[i]) / di_sum

    adx = np.zeros(n)
    start = 2 * period
    if start < n:
        adx[start] = np.mean(dx[period : start + 1])
        for i in range(start + 1, n):
            adx[i] = (adx[i - 1] * (period - 1) + dx[i]) / period

    return float(adx[-1])


# ── Classification Logic ─────────────────────────────────────────────


def classify_regime(vix: float, adx: float, pcr: float) -> RegimeType:
    """Classify market regime from VIX, ADX, PCR values.

    Decision tree:
        VIX > 20 AND ADX > 25 -> VOLATILE
        VIX < 15 AND ADX < 20 -> RANGEBOUND
        ADX > 25 AND PCR > 1.2 -> TRENDING_UP
        ADX > 25 AND PCR < 0.7 -> TRENDING_DOWN
        default -> RANGEBOUND
    """
    if vix > 20 and adx > 25:
        return RegimeType.VOLATILE
    if vix < 15 and adx < 20:
        return RegimeType.RANGEBOUND
    if adx > 25 and pcr > 1.2:
        return RegimeType.TRENDING_UP
    if adx > 25 and pcr < 0.7:
        return RegimeType.TRENDING_DOWN
    return RegimeType.RANGEBOUND


# Strategy suggestions per regime
REGIME_SUGGESTIONS: dict[RegimeType, list[str]] = {
    RegimeType.RANGEBOUND: ["straddle", "strangle"],
    RegimeType.VOLATILE: [],  # Stay flat or use hedged strategies
    RegimeType.TRENDING_UP: ["orb_scalp"],
    RegimeType.TRENDING_DOWN: ["orb_scalp"],
}


# ── Async Regime Detector ────────────────────────────────────────────


class RegimeDetector:
    """Async market regime detector using OpenAlgoBroker."""

    def __init__(self, broker: OpenAlgoBroker, symbol: str = "NIFTY"):
        self.broker = broker
        self.symbol = symbol

    async def _fetch_vix(self) -> float:
        """Fetch India VIX."""
        try:
            resp = await self.broker.get_quotes("INDIA VIX", "NSE_INDEX")
            vix = float(resp.get("ltp", 0))
            logger.info("VIX = %.2f", vix)
            return vix
        except Exception as e:
            logger.warning("Failed to fetch VIX: %s -- defaulting to 15.0", e)
            return 15.0

    async def _fetch_pcr(self) -> float:
        """Compute PCR from positions/OI data. Defaults to 1.0 on failure."""
        # PCR calculation requires option chain data which the broker
        # doesn't directly expose as a simple endpoint. Default for now.
        logger.info("PCR defaulting to 1.0 (option chain OI endpoint pending)")
        return 1.0

    async def detect(self, adx_period: int = 14) -> RegimeResponse:
        """Detect current market regime.

        Fetches VIX live, defaults ADX and PCR until full data pipeline available.
        """
        from datetime import datetime

        from api.services.strategies.base import IST

        vix = await self._fetch_vix()
        pcr = await self._fetch_pcr()

        # ADX requires OHLCV history -- default until data pipeline in Phase 5
        adx = 15.0
        try:
            resp = await self.broker.get_history(
                self.symbol,
                "NSE",
                "1d",
                "",
                "",
            )
            data = resp.get("data", [])
            if isinstance(data, list) and len(data) >= adx_period * 2 + 1:
                highs = [float(bar.get("high", 0)) for bar in data]
                lows = [float(bar.get("low", 0)) for bar in data]
                closes = [float(bar.get("close", 0)) for bar in data]
                adx = compute_adx(highs, lows, closes, adx_period)
        except Exception as e:
            logger.warning("Failed to compute ADX: %s -- defaulting to 15.0", e)

        regime = classify_regime(vix, adx, pcr)
        confidence = 0.7 if adx > 0 else 0.3

        logger.info(
            "Regime: %s (VIX=%.2f, ADX=%.2f, PCR=%.3f, confidence=%.1f%%)",
            regime.value,
            vix,
            adx,
            pcr,
            confidence * 100,
        )

        return RegimeResponse(
            regime=regime,
            vix=vix,
            adx=adx,
            pcr=pcr,
            confidence=confidence,
            suggested_strategies=REGIME_SUGGESTIONS.get(regime, []),
            timestamp=datetime.now(IST).isoformat(),
        )
