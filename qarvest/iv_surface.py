"""
qarvest/iv_surface.py — 3D Implied Volatility Surface

Fetches option chains from OpenAlgo, computes IV for each strike,
and builds interactive 3D surfaces and 2D IV smile charts via Plotly.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from openalgo import api as OpenAlgoAPI
from qarvest.greeks import compute_iv

IST = ZoneInfo("Asia/Kolkata")


def _days_to_expiry(expiry_date: str) -> int:
    """Calculate calendar days from today IST to expiry date."""
    now = datetime.now(IST).date()
    for fmt in ("%Y-%m-%d", "%d%b%y"):
        try:
            exp = datetime.strptime(expiry_date, fmt).date()
            return max((exp - now).days, 0)
        except ValueError:
            continue
    raise ValueError(f"Cannot parse expiry_date '{expiry_date}'.")


def _expiry_to_api_format(expiry_date: str) -> str:
    """Convert 'YYYY-MM-DD' to 'DDMMMYY' (OpenAlgo format) or pass through."""
    try:
        dt = datetime.strptime(expiry_date, "%Y-%m-%d")
        return dt.strftime("%d%b%y").upper()
    except ValueError:
        return expiry_date.upper()


def _fetch_chain_iv(
    underlying: str,
    expiry_date: str,
    host: str,
    apikey: str,
    risk_free_rate: float = 0.065,
    strike_count: int = 20,
) -> pd.DataFrame:
    """Fetch option chain and compute IV for each strike.

    Returns DataFrame with columns: strike, ce_iv, pe_iv, ce_ltp, pe_ltp.
    """
    client = OpenAlgoAPI(host_url=host, api_key=apikey)
    expiry_api = _expiry_to_api_format(expiry_date)

    response = client.optionchain(
        underlying=underlying,
        exchange="NSE_INDEX",
        expiry_date=expiry_api,
        strike_count=strike_count,
    )

    chain = response.get("data", response.get("chain", []))
    if not chain:
        return pd.DataFrame(columns=["strike", "ce_iv", "pe_iv", "ce_ltp", "pe_ltp"])

    # Get spot price from quotes
    spot_resp = client.quotes(symbol=underlying, exchange="NSE_INDEX")
    spot = float(spot_resp.get("ltp", spot_resp.get("data", {}).get("ltp", 0)))

    rows = []
    for row in chain:
        strike = float(row.get("strike", row.get("strikePrice", 0)))
        ce = row.get("ce", row.get("CE", {}))
        pe = row.get("pe", row.get("PE", {}))

        ce_ltp = float(ce.get("ltp", 0)) if ce else 0
        pe_ltp = float(pe.get("ltp", 0)) if pe else 0

        ce_iv = 0.0
        pe_iv = 0.0

        if ce_ltp > 0 and spot > 0:
            ce_iv = compute_iv(spot, strike, expiry_date, "CE", ce_ltp, risk_free_rate)

        if pe_ltp > 0 and spot > 0:
            pe_iv = compute_iv(spot, strike, expiry_date, "PE", pe_ltp, risk_free_rate)

        rows.append({
            "strike": strike,
            "ce_iv": ce_iv,
            "pe_iv": pe_iv,
            "ce_ltp": ce_ltp,
            "pe_ltp": pe_ltp,
        })

    return pd.DataFrame(rows)


def iv_smile(
    underlying: str,
    expiry_date: str,
    host: str,
    apikey: str,
    risk_free_rate: float = 0.065,
    strike_count: int = 20,
) -> go.Figure:
    """Plot 2D IV smile (IV vs strike) for a single expiry.

    Args:
        underlying: Symbol name (e.g. 'NIFTY').
        expiry_date: Expiry as 'YYYY-MM-DD' or 'DDMMMYY'.
        host: OpenAlgo host URL.
        apikey: OpenAlgo API key.
        risk_free_rate: Annualised risk-free rate.
        strike_count: Number of strikes on each side of ATM.

    Returns:
        Plotly Figure object.
    """
    df = _fetch_chain_iv(underlying, expiry_date, host, apikey, risk_free_rate, strike_count)

    if df.empty:
        fig = go.Figure()
        fig.update_layout(title=f"{underlying} IV Smile — No data available")
        return fig

    # Filter out zero IVs for cleaner plot
    ce_mask = df["ce_iv"] > 0
    pe_mask = df["pe_iv"] > 0

    fig = go.Figure()

    if ce_mask.any():
        fig.add_trace(go.Scatter(
            x=df.loc[ce_mask, "strike"],
            y=df.loc[ce_mask, "ce_iv"] * 100,
            mode="lines+markers",
            name="Call IV",
            line=dict(color="#26a69a", width=2),
            marker=dict(size=5),
        ))

    if pe_mask.any():
        fig.add_trace(go.Scatter(
            x=df.loc[pe_mask, "strike"],
            y=df.loc[pe_mask, "pe_iv"] * 100,
            mode="lines+markers",
            name="Put IV",
            line=dict(color="#ef5350", width=2),
            marker=dict(size=5),
        ))

    dte = _days_to_expiry(expiry_date)
    fig.update_layout(
        title=f"{underlying} IV Smile — {expiry_date} ({dte} DTE)",
        xaxis_title="Strike Price",
        yaxis_title="Implied Volatility (%)",
        template="plotly_dark",
        hovermode="x unified",
    )

    return fig


def plot_iv_surface(
    underlying: str,
    expiry_dates: list[str],
    host: str,
    apikey: str,
    risk_free_rate: float = 0.065,
    strike_count: int = 20,
    save_html: str | None = None,
) -> go.Figure:
    """Plot 3D IV surface: X=strike, Y=days_to_expiry, Z=IV.

    Uses call IVs. Falls back to put IVs where call IV is unavailable.

    Args:
        underlying: Symbol name (e.g. 'NIFTY').
        expiry_dates: List of expiry dates (nearest first).
        host: OpenAlgo host URL.
        apikey: OpenAlgo API key.
        risk_free_rate: Annualised risk-free rate.
        strike_count: Number of strikes on each side of ATM.
        save_html: If provided, save figure as HTML to this path.

    Returns:
        Plotly Figure object.
    """
    all_data = []

    for expiry in expiry_dates:
        df = _fetch_chain_iv(underlying, expiry, host, apikey, risk_free_rate, strike_count)
        if df.empty:
            continue

        dte = _days_to_expiry(expiry)
        # Use call IV, fill with put IV where call IV is zero
        df["iv"] = df["ce_iv"].where(df["ce_iv"] > 0, df["pe_iv"])
        df["dte"] = dte
        all_data.append(df[["strike", "dte", "iv"]])

    if not all_data:
        fig = go.Figure()
        fig.update_layout(title=f"{underlying} IV Surface — No data available")
        return fig

    combined = pd.concat(all_data, ignore_index=True)
    combined = combined[combined["iv"] > 0]

    if combined.empty:
        fig = go.Figure()
        fig.update_layout(title=f"{underlying} IV Surface — No valid IV data")
        return fig

    # Pivot for surface plot
    strikes = sorted(combined["strike"].unique())
    dtes = sorted(combined["dte"].unique())

    z_matrix = []
    for dte in dtes:
        row = []
        dte_data = combined[combined["dte"] == dte]
        for s in strikes:
            match = dte_data[dte_data["strike"] == s]
            if not match.empty:
                row.append(float(match["iv"].iloc[0]) * 100)
            else:
                row.append(np.nan)
        z_matrix.append(row)

    z_array = np.array(z_matrix, dtype=float)

    fig = go.Figure(data=[go.Surface(
        x=strikes,
        y=dtes,
        z=z_array,
        colorscale="Viridis",
        colorbar=dict(title="IV (%)"),
    )])

    fig.update_layout(
        title=f"{underlying} Implied Volatility Surface",
        scene=dict(
            xaxis_title="Strike Price",
            yaxis_title="Days to Expiry",
            zaxis_title="Implied Volatility (%)",
        ),
        template="plotly_dark",
    )

    if save_html:
        fig.write_html(save_html)

    return fig
