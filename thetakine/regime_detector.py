"""
thetakine.regime_detector — Market Regime Classification.

Classifies the current market into one of four regimes:
  TRENDING_UP, TRENDING_DOWN, RANGEBOUND, VOLATILE

Uses VIX, ADX, and PCR as inputs. Can fetch live data from OpenAlgo
or accept pre-computed values for backtesting.

This is NOT a strategy — it's a classifier used by strategies to decide
which approach to deploy (sell premium, buy directional, hedge, etc.).
"""

import logging
from enum import Enum

import numpy as np
import pandas as pd
from openalgo import api as OpenAlgoAPI

logger = logging.getLogger("thetakine.regime_detector")


class Regime(Enum):
    """Market regime classifications."""
    TRENDING_UP = "TRENDING_UP"
    TRENDING_DOWN = "TRENDING_DOWN"
    RANGEBOUND = "RANGEBOUND"
    VOLATILE = "VOLATILE"


# ── ADX Calculator ───────────────────────────────────────────────────────

def compute_adx(df: pd.DataFrame, period: int = 14) -> float:
    """Compute the Average Directional Index from OHLCV data.

    Parameters
    ----------
    df : pd.DataFrame
        Must contain columns: high, low, close. Should have at least
        ``2 * period + 1`` rows for a meaningful result.
    period : int
        Lookback period for ADX calculation (default 14).

    Returns
    -------
    float
        Current ADX value (0–100 scale). Returns 0.0 if insufficient data.
    """
    if len(df) < period * 2 + 1:
        logger.warning("Insufficient data for ADX: need %d rows, got %d", period * 2 + 1, len(df))
        return 0.0

    high = df["high"].values.astype(float)
    low = df["low"].values.astype(float)
    close = df["close"].values.astype(float)

    n = len(high)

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

    # Wilder's smoothing (exponential moving average)
    def wilder_smooth(arr: np.ndarray, p: int) -> np.ndarray:
        result = np.zeros(len(arr))
        result[p] = np.sum(arr[1:p + 1])
        for i in range(p + 1, len(arr)):
            result[i] = result[i - 1] - (result[i - 1] / p) + arr[i]
        return result

    atr = wilder_smooth(tr, period)
    smooth_plus_dm = wilder_smooth(plus_dm, period)
    smooth_minus_dm = wilder_smooth(minus_dm, period)

    # +DI and -DI
    plus_di = np.zeros(n)
    minus_di = np.zeros(n)
    for i in range(period, n):
        if atr[i] > 0:
            plus_di[i] = 100 * smooth_plus_dm[i] / atr[i]
            minus_di[i] = 100 * smooth_minus_dm[i] / atr[i]

    # DX
    dx = np.zeros(n)
    for i in range(period, n):
        di_sum = plus_di[i] + minus_di[i]
        if di_sum > 0:
            dx[i] = 100 * abs(plus_di[i] - minus_di[i]) / di_sum

    # ADX: Wilder's smoothed DX
    adx = np.zeros(n)
    start = 2 * period
    if start < n:
        adx[start] = np.mean(dx[period:start + 1])
        for i in range(start + 1, n):
            adx[i] = (adx[i - 1] * (period - 1) + dx[i]) / period

    return float(adx[-1])


# ── Regime Detector ──────────────────────────────────────────────────────

class RegimeDetector:
    """Classifies market regime based on VIX, ADX, and PCR.

    Decision tree:
        VIX > 20 AND ADX > 25      → VOLATILE   (trending + volatile, use hedged strategies)
        VIX < 15 AND ADX < 20      → RANGEBOUND  (sell premium: straddle/strangle)
        ADX > 25 AND PCR > 1.2     → TRENDING_UP  (bullish, buy calls or bull spreads)
        ADX > 25 AND PCR < 0.7     → TRENDING_DOWN (bearish, buy puts or bear spreads)
        default                    → RANGEBOUND

    Parameters
    ----------
    openalgo_host : str
        OpenAlgo API host URL.
    openalgo_api_key : str
        OpenAlgo API key.
    symbol : str
        Underlying symbol (default "NIFTY").
    """

    def __init__(
        self,
        openalgo_host: str = "http://10.10.10.1:5000",
        openalgo_api_key: str = "",
        symbol: str = "NIFTY",
    ):
        self.host = openalgo_host
        self.api_key = openalgo_api_key
        self.symbol = symbol
        self._client: OpenAlgoAPI | None = None

    @property
    def client(self) -> OpenAlgoAPI:
        if self._client is None:
            if not self.api_key:
                raise RuntimeError("openalgo_api_key is required for live detection")
            self._client = OpenAlgoAPI(
                api_key=self.api_key,
                host=self.host,
            )
        return self._client

    # ── Live data fetchers ───────────────────────────────────────────────

    def _fetch_vix(self) -> float:
        """Fetch India VIX from OpenAlgo quotes."""
        try:
            resp = self.client.quotes(symbol="INDIA VIX", exchange="NSE_INDEX")
            vix = float(resp.get("ltp", 0))
            logger.info("VIX = %.2f", vix)
            return vix
        except Exception as e:
            logger.warning("Failed to fetch VIX: %s — defaulting to 15.0", e)
            return 15.0

    def _fetch_pcr(self) -> float:
        """Fetch PCR from OpenAlgo option chain (sum PE OI / sum CE OI)."""
        try:
            resp = self.client.optionchain(
                underlying=self.symbol,
                exchange="NSE_INDEX",
                strike_count=20,
            )
            if resp.get("status") != "success":
                logger.warning("Option chain API failed — defaulting PCR to 1.0")
                return 1.0

            chain = resp.get("chain", [])
            total_ce_oi = 0
            total_pe_oi = 0

            for row in chain:
                ce_data = row.get("ce")
                pe_data = row.get("pe")
                if ce_data:
                    total_ce_oi += ce_data.get("oi", 0) or 0
                if pe_data:
                    total_pe_oi += pe_data.get("oi", 0) or 0

            if total_ce_oi == 0:
                logger.warning("CE OI is zero — defaulting PCR to 1.0")
                return 1.0

            pcr = total_pe_oi / total_ce_oi
            logger.info("PCR = %.3f (PE OI=%d, CE OI=%d)", pcr, total_pe_oi, total_ce_oi)
            return pcr

        except Exception as e:
            logger.warning("Failed to fetch PCR: %s — defaulting to 1.0", e)
            return 1.0

    # ── Classification logic ─────────────────────────────────────────────

    @staticmethod
    def classify(vix: float, adx: float, pcr: float) -> Regime:
        """Classify market regime from VIX, ADX, PCR values.

        Parameters
        ----------
        vix : float
            India VIX level.
        adx : float
            Average Directional Index (0–100).
        pcr : float
            Put-Call Ratio (PE OI / CE OI).

        Returns
        -------
        Regime
        """
        # Rule 1: High VIX + strong trend = VOLATILE
        if vix > 20 and adx > 25:
            return Regime.VOLATILE

        # Rule 2: Low VIX + weak trend = RANGEBOUND (premium selling territory)
        if vix < 15 and adx < 20:
            return Regime.RANGEBOUND

        # Rule 3: Strong trend + high PCR = bullish (puts being bought for hedging)
        if adx > 25 and pcr > 1.2:
            return Regime.TRENDING_UP

        # Rule 4: Strong trend + low PCR = bearish (calls being sold/puts not bought)
        if adx > 25 and pcr < 0.7:
            return Regime.TRENDING_DOWN

        # Default: rangebound
        return Regime.RANGEBOUND

    # ── Public interface ─────────────────────────────────────────────────

    def detect(self, spot_ohlcv_df: pd.DataFrame | None = None, adx_period: int = 14) -> Regime:
        """Detect current market regime using live data.

        Parameters
        ----------
        spot_ohlcv_df : pd.DataFrame, optional
            Recent OHLCV data for ADX computation. Must contain high, low, close.
            If None, ADX defaults to 15 (assumes rangebound).
        adx_period : int
            ADX lookback period (default 14).

        Returns
        -------
        Regime
        """
        vix = self._fetch_vix()
        pcr = self._fetch_pcr()

        if spot_ohlcv_df is not None and len(spot_ohlcv_df) >= adx_period * 2 + 1:
            adx = compute_adx(spot_ohlcv_df, period=adx_period)
        else:
            logger.info("No OHLCV data for ADX — defaulting to 15.0")
            adx = 15.0

        regime = self.classify(vix, adx, pcr)
        logger.info("Regime: %s (VIX=%.2f, ADX=%.2f, PCR=%.3f)", regime.value, vix, adx, pcr)
        return regime

    def detect_from_data(self, spot_df: pd.DataFrame, vix: float, pcr: float, adx_period: int = 14) -> Regime:
        """Detect regime from pre-computed data (for backtesting).

        Parameters
        ----------
        spot_df : pd.DataFrame
            OHLCV data for ADX computation. Must contain high, low, close.
        vix : float
            VIX value for the period.
        pcr : float
            PCR value for the period.
        adx_period : int
            ADX lookback period (default 14).

        Returns
        -------
        Regime
        """
        if len(spot_df) >= adx_period * 2 + 1:
            adx = compute_adx(spot_df, period=adx_period)
        else:
            adx = 15.0

        regime = self.classify(vix, adx, pcr)
        logger.info("Regime (backtest): %s (VIX=%.2f, ADX=%.2f, PCR=%.3f)", regime.value, vix, adx, pcr)
        return regime


# ── CLI entry point ──────────────────────────────────────────────────────

def main():
    """Run regime detector from CLI — prints current market regime."""
    import argparse
    import os

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s — %(message)s",
    )

    parser = argparse.ArgumentParser(description="ThetaKine Market Regime Detector")
    parser.add_argument("--host", default="http://10.10.10.1:5000", help="OpenAlgo host")
    parser.add_argument("--apikey", default=os.environ.get("OPENALGO_API_KEY", ""), help="OpenAlgo API key")
    parser.add_argument("--symbol", default="NIFTY")
    parser.add_argument("--ohlcv", help="Path to spot OHLCV CSV/Parquet for ADX calculation")
    parser.add_argument("--adx-period", type=int, default=14)
    args = parser.parse_args()

    detector = RegimeDetector(
        openalgo_host=args.host,
        openalgo_api_key=args.apikey,
        symbol=args.symbol,
    )

    ohlcv_df = None
    if args.ohlcv:
        if args.ohlcv.endswith(".parquet"):
            ohlcv_df = pd.read_parquet(args.ohlcv)
        else:
            ohlcv_df = pd.read_csv(args.ohlcv)

    regime = detector.detect(spot_ohlcv_df=ohlcv_df, adx_period=args.adx_period)
    print(f"Current regime: {regime.value}")

    # Print strategy suggestions
    suggestions = {
        Regime.RANGEBOUND: "Sell premium — ATM straddle/strangle (StraddleV1, StrangleOI)",
        Regime.VOLATILE: "Use hedged strategies — iron condor, butterfly, or stay flat",
        Regime.TRENDING_UP: "Buy calls or bull call spreads — directional long",
        Regime.TRENDING_DOWN: "Buy puts or bear put spreads — directional short",
    }
    print(f"Suggested approach: {suggestions[regime]}")


if __name__ == "__main__":
    main()
