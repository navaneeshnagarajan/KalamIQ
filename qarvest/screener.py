"""
qarvest/screener.py — Options Screener

Screens for trading opportunities using OpenAlgo option chain data
and jugaad-data for historical/institutional data.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from openalgo import api as OpenAlgoAPI
from qarvest.greeks import compute_iv

IST = ZoneInfo("Asia/Kolkata")


def _get_chain(underlying: str, host: str, apikey: str, strike_count: int = 20) -> tuple:
    """Fetch option chain and spot price. Returns (chain_list, spot, expiry_api)."""
    client = OpenAlgoAPI(host_url=host, api_key=apikey)

    spot_resp = client.quotes(symbol=underlying, exchange="NSE_INDEX")
    spot = float(spot_resp.get("ltp", spot_resp.get("data", {}).get("ltp", 0)))

    # Use nearest expiry — OpenAlgo returns nearest when no expiry specified
    # We pass a reasonable near-term expiry; the API handles it
    now = datetime.now(IST)
    # Find next Thursday (NSE weekly expiry)
    days_ahead = (3 - now.weekday()) % 7  # Thursday = 3
    if days_ahead == 0 and now.hour >= 16:
        days_ahead = 7
    next_expiry = now + timedelta(days=days_ahead)
    expiry_api = next_expiry.strftime("%d%b%y").upper()

    response = client.optionchain(
        underlying=underlying,
        exchange="NSE_INDEX",
        expiry_date=expiry_api,
        strike_count=strike_count,
    )

    chain = response.get("data", response.get("chain", []))
    return chain, spot, expiry_api


def oi_spurts(
    underlying: str,
    host: str,
    apikey: str,
    threshold_pct: float = 10.0,
    strike_count: int = 20,
) -> pd.DataFrame:
    """Find strikes with significant OI (above threshold percentage of max OI).

    Since live OI change data requires intraday snapshots, this identifies
    strikes with high absolute OI concentration as potential activity zones.

    Args:
        underlying: Symbol (e.g. 'NIFTY').
        host: OpenAlgo host URL.
        apikey: OpenAlgo API key.
        threshold_pct: Minimum OI as percentage of max OI to include.
        strike_count: Number of strikes on each side of ATM.

    Returns:
        DataFrame with columns: strike, ce_oi, pe_oi, total_oi, oi_pct_of_max.
    """
    chain, spot, expiry = _get_chain(underlying, host, apikey, strike_count)

    if not chain:
        return pd.DataFrame(columns=["strike", "ce_oi", "pe_oi", "total_oi", "oi_pct_of_max"])

    rows = []
    for row in chain:
        strike = float(row.get("strike", row.get("strikePrice", 0)))
        ce = row.get("ce", row.get("CE", {}))
        pe = row.get("pe", row.get("PE", {}))

        ce_oi = int(ce.get("oi", 0)) if ce else 0
        pe_oi = int(pe.get("oi", 0)) if pe else 0

        rows.append({
            "strike": strike,
            "ce_oi": ce_oi,
            "pe_oi": pe_oi,
            "total_oi": ce_oi + pe_oi,
        })

    df = pd.DataFrame(rows)
    if df.empty or df["total_oi"].max() == 0:
        df["oi_pct_of_max"] = 0.0
        return df

    max_oi = df["total_oi"].max()
    df["oi_pct_of_max"] = round(df["total_oi"] / max_oi * 100, 2)

    # Filter by threshold
    df = df[df["oi_pct_of_max"] >= threshold_pct].sort_values(
        "total_oi", ascending=False
    ).reset_index(drop=True)

    return df


def pcr(
    underlying: str,
    host: str,
    apikey: str,
    strike_count: int = 20,
) -> float:
    """Calculate Put-Call Ratio from OI.

    Args:
        underlying: Symbol (e.g. 'NIFTY').
        host: OpenAlgo host URL.
        apikey: OpenAlgo API key.
        strike_count: Number of strikes on each side of ATM.

    Returns:
        PCR value (put OI / call OI). Returns 0.0 if no data.
    """
    chain, spot, expiry = _get_chain(underlying, host, apikey, strike_count)

    if not chain:
        return 0.0

    total_ce_oi = 0
    total_pe_oi = 0

    for row in chain:
        ce = row.get("ce", row.get("CE", {}))
        pe = row.get("pe", row.get("PE", {}))
        total_ce_oi += int(ce.get("oi", 0)) if ce else 0
        total_pe_oi += int(pe.get("oi", 0)) if pe else 0

    if total_ce_oi == 0:
        return 0.0

    return round(total_pe_oi / total_ce_oi, 4)


def iv_rank(
    underlying: str,
    host: str,
    apikey: str,
    lookback_days: int = 252,
) -> float:
    """Calculate IV Rank (percentile of current IV vs historical range).

    Uses historical close-to-close volatility from OpenAlgo history API
    as a proxy, then compares ATM IV against the historical vol distribution.

    Args:
        underlying: Symbol (e.g. 'NIFTY').
        host: OpenAlgo host URL.
        apikey: OpenAlgo API key.
        lookback_days: Number of trading days for historical range.

    Returns:
        IV Rank as float 0-100. Returns 0.0 if insufficient data.
    """
    client = OpenAlgoAPI(host_url=host, api_key=apikey)

    # Fetch historical data for realized volatility
    end_date = datetime.now(IST).strftime("%Y-%m-%d")
    start_dt = datetime.now(IST) - timedelta(days=int(lookback_days * 1.5))
    start_date = start_dt.strftime("%Y-%m-%d")

    hist_resp = client.history(
        symbol=underlying,
        exchange="NSE_INDEX",
        interval="1d",
        start_date=start_date,
        end_date=end_date,
    )

    hist_data = hist_resp.get("data", [])
    if len(hist_data) < 30:
        return 0.0

    # Compute rolling 20-day realized volatility
    closes = np.array([float(d.get("close", d.get("Close", 0))) for d in hist_data])
    closes = closes[closes > 0]

    if len(closes) < 30:
        return 0.0

    log_returns = np.diff(np.log(closes))
    window = 20
    if len(log_returns) < window:
        return 0.0

    # Rolling realized vol (annualised)
    rv_series = []
    for i in range(window, len(log_returns) + 1):
        rv = np.std(log_returns[i - window:i]) * np.sqrt(252)
        rv_series.append(rv)

    if not rv_series:
        return 0.0

    rv_array = np.array(rv_series)
    current_rv = rv_array[-1]

    # Now get current ATM IV from option chain
    chain, spot, expiry = _get_chain(underlying, host, apikey, strike_count=5)

    current_iv = current_rv  # fallback to realized vol
    if chain and spot > 0:
        # Find ATM strike
        strikes = [float(r.get("strike", r.get("strikePrice", 0))) for r in chain]
        if strikes:
            atm_strike = min(strikes, key=lambda s: abs(s - spot))
            atm_row = next(
                (r for r in chain
                 if float(r.get("strike", r.get("strikePrice", 0))) == atm_strike),
                None,
            )
            if atm_row:
                ce = atm_row.get("ce", atm_row.get("CE", {}))
                if ce:
                    ce_ltp = float(ce.get("ltp", 0))
                    if ce_ltp > 0:
                        iv_val = compute_iv(spot, atm_strike, expiry, "CE", ce_ltp)
                        if iv_val > 0:
                            current_iv = iv_val

    # Calculate percentile rank
    rank = float(np.sum(rv_array < current_iv) / len(rv_array) * 100)
    return round(rank, 2)


def max_pain(
    underlying: str,
    host: str,
    apikey: str,
    strike_count: int = 20,
) -> float:
    """Calculate max pain strike — where option buyers lose the most.

    At max pain strike, the total value of all outstanding options
    is minimised (total intrinsic value that must be paid out is lowest).

    Args:
        underlying: Symbol (e.g. 'NIFTY').
        host: OpenAlgo host URL.
        apikey: OpenAlgo API key.
        strike_count: Number of strikes on each side of ATM.

    Returns:
        Max pain strike price. Returns 0.0 if no data.
    """
    chain, spot, expiry = _get_chain(underlying, host, apikey, strike_count)

    if not chain:
        return 0.0

    strikes_data = []
    for row in chain:
        strike = float(row.get("strike", row.get("strikePrice", 0)))
        ce = row.get("ce", row.get("CE", {}))
        pe = row.get("pe", row.get("PE", {}))

        ce_oi = int(ce.get("oi", 0)) if ce else 0
        pe_oi = int(pe.get("oi", 0)) if pe else 0

        strikes_data.append({"strike": strike, "ce_oi": ce_oi, "pe_oi": pe_oi})

    if not strikes_data:
        return 0.0

    all_strikes = [d["strike"] for d in strikes_data]

    # For each potential settlement price, calculate total payout to buyers
    min_pain_value = float("inf")
    max_pain_strike = 0.0

    for settlement in all_strikes:
        total_pain = 0.0
        for d in strikes_data:
            # Call buyers profit when settlement > strike
            ce_intrinsic = max(settlement - d["strike"], 0) * d["ce_oi"]
            # Put buyers profit when settlement < strike
            pe_intrinsic = max(d["strike"] - settlement, 0) * d["pe_oi"]
            total_pain += ce_intrinsic + pe_intrinsic

        if total_pain < min_pain_value:
            min_pain_value = total_pain
            max_pain_strike = settlement

    return max_pain_strike


def fii_dii_data(date_str: str | None = None) -> dict:
    """Fetch FII/DII buy/sell data from NSE via jugaad-data.

    Args:
        date_str: Date as 'YYYY-MM-DD'. Defaults to today or last trading day.

    Returns:
        Dict with keys: date, fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net.
        All values in crores (INR). Returns empty dict on failure.
    """
    try:
        from jugaad_data.nse import NSELive
    except ImportError:
        return {"error": "jugaad-data not installed. Run: pip install jugaad-data"}

    if date_str is None:
        date_str = datetime.now(IST).strftime("%Y-%m-%d")

    try:
        nse = NSELive()
        # jugaad-data provides FII/DII data through market status or direct APIs
        # Try to get the data; the exact API may vary by jugaad-data version
        try:
            data = nse.fii_dii()
        except AttributeError:
            # Fallback: use the raw equity market data
            return {
                "date": date_str,
                "error": "FII/DII endpoint not available in this jugaad-data version.",
                "note": "Upgrade jugaad-data or check NSE website manually.",
            }

        if not data:
            return {"date": date_str, "error": "No FII/DII data available"}

        # Parse the response (format depends on jugaad-data version)
        result = {"date": date_str}

        for entry in data:
            category = entry.get("category", "").upper()
            if "FII" in category or "FPI" in category:
                result["fii_buy"] = float(entry.get("buyValue", 0))
                result["fii_sell"] = float(entry.get("sellValue", 0))
                result["fii_net"] = float(entry.get("netValue", 0))
            elif "DII" in category:
                result["dii_buy"] = float(entry.get("buyValue", 0))
                result["dii_sell"] = float(entry.get("sellValue", 0))
                result["dii_net"] = float(entry.get("netValue", 0))

        return result

    except Exception as e:
        return {"date": date_str, "error": str(e)}
