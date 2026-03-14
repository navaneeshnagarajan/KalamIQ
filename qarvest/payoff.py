"""
qarvest/payoff.py — Multi-Leg Strategy Payoff Diagrams

Computes payoff profiles for F&O strategies and generates
interactive Plotly charts. All money in INR.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go


def compute_payoff(
    legs: list[dict],
    spot_range: tuple[float, float] | None = None,
    lot_size: int = 75,
    num_points: int = 500,
) -> pd.DataFrame:
    """Compute combined payoff for a multi-leg option strategy.

    Args:
        legs: List of leg dicts, each containing:
            - strike (float): Strike price
            - type (str): 'CE' or 'PE'
            - action (str): 'BUY' or 'SELL'
            - premium (float): Option premium per unit
            - lots (int, optional): Number of lots (default 1)
        spot_range: Tuple (min, max) for spot price range.
            If None, auto-calculated from strikes.
        lot_size: Number of units per lot (e.g. 75 for NIFTY).
        num_points: Number of points in the payoff curve.

    Returns:
        DataFrame with columns: spot, payoff, per_lot_payoff.
        Also attaches metadata as DataFrame attrs: breakeven_points,
        max_profit, max_loss.
    """
    if not legs:
        return pd.DataFrame(columns=["spot", "payoff", "per_lot_payoff"])

    strikes = [leg["strike"] for leg in legs]
    min_strike = min(strikes)
    max_strike = max(strikes)
    strike_spread = max_strike - min_strike if max_strike != min_strike else max_strike * 0.1

    if spot_range is None:
        margin = max(strike_spread * 2, min_strike * 0.05)
        spot_range = (min_strike - margin, max_strike + margin)

    spots = np.linspace(spot_range[0], spot_range[1], num_points)
    total_payoff = np.zeros(num_points)

    for leg in legs:
        strike = float(leg["strike"])
        premium = float(leg["premium"])
        leg_lots = int(leg.get("lots", 1))
        qty = leg_lots * lot_size
        option_type = leg["type"].upper().strip()
        action = leg["action"].upper().strip()

        # Intrinsic value at expiry
        if option_type in ("CE", "C", "CALL"):
            intrinsic = np.maximum(spots - strike, 0)
        elif option_type in ("PE", "P", "PUT"):
            intrinsic = np.maximum(strike - spots, 0)
        else:
            raise ValueError(f"Invalid option type: {option_type}. Use 'CE' or 'PE'.")

        if action in ("BUY", "B", "LONG"):
            leg_payoff = (intrinsic - premium) * qty
        elif action in ("SELL", "S", "SHORT", "WRITE"):
            leg_payoff = (premium - intrinsic) * qty
        else:
            raise ValueError(f"Invalid action: {action}. Use 'BUY' or 'SELL'.")

        total_payoff += leg_payoff

    # Find breakeven points (where payoff crosses zero)
    breakevens = []
    for i in range(len(total_payoff) - 1):
        if total_payoff[i] * total_payoff[i + 1] < 0:
            # Linear interpolation
            x0, x1 = spots[i], spots[i + 1]
            y0, y1 = total_payoff[i], total_payoff[i + 1]
            be = x0 - y0 * (x1 - x0) / (y1 - y0)
            breakevens.append(round(be, 2))

    df = pd.DataFrame({
        "spot": np.round(spots, 2),
        "payoff": np.round(total_payoff, 2),
        "per_lot_payoff": np.round(total_payoff / max(sum(leg.get("lots", 1) for leg in legs), 1), 2),
    })

    # Store metadata
    df.attrs["breakeven_points"] = breakevens
    df.attrs["max_profit"] = round(float(total_payoff.max()), 2)
    df.attrs["max_loss"] = round(float(total_payoff.min()), 2)

    # Check if profit/loss is unbounded at edges
    if total_payoff[0] == total_payoff.max() or total_payoff[-1] == total_payoff.max():
        df.attrs["max_profit_note"] = "Potentially unlimited (extends beyond range)"
    if total_payoff[0] == total_payoff.min() or total_payoff[-1] == total_payoff.min():
        df.attrs["max_loss_note"] = "Potentially unlimited (extends beyond range)"

    return df


def plot_payoff(
    legs: list[dict],
    lot_size: int = 75,
    underlying_price: float | None = None,
    title: str = "Strategy Payoff",
    spot_range: tuple[float, float] | None = None,
    save_html: str | None = None,
) -> go.Figure:
    """Plot interactive payoff diagram for a multi-leg strategy.

    Args:
        legs: List of leg dicts (see compute_payoff).
        lot_size: Units per lot.
        underlying_price: Current spot price (shown as vertical line).
        title: Chart title.
        spot_range: Optional (min, max) for spot axis.
        save_html: If provided, save as HTML file.

    Returns:
        Plotly Figure object.
    """
    df = compute_payoff(legs, spot_range=spot_range, lot_size=lot_size)

    if df.empty:
        fig = go.Figure()
        fig.update_layout(title=f"{title} — No legs provided")
        return fig

    breakevens = df.attrs.get("breakeven_points", [])
    max_profit = df.attrs.get("max_profit", 0)
    max_loss = df.attrs.get("max_loss", 0)

    # Color: green above zero, red below
    colors = ["#26a69a" if p >= 0 else "#ef5350" for p in df["payoff"]]

    fig = go.Figure()

    # Profit region (green fill)
    profit_mask = df["payoff"] >= 0
    loss_mask = df["payoff"] < 0

    fig.add_trace(go.Scatter(
        x=df["spot"],
        y=df["payoff"],
        mode="lines",
        name="Payoff",
        line=dict(color="#2196F3", width=2.5),
        fill="tozeroy",
        fillcolor="rgba(38, 166, 154, 0.15)",
        hovertemplate="Spot: %{x:.0f}<br>P&L: %{y:,.0f}<extra></extra>",
    ))

    # Zero line
    fig.add_hline(y=0, line=dict(color="white", width=1, dash="dash"))

    # Breakeven markers
    for be in breakevens:
        fig.add_vline(
            x=be,
            line=dict(color="#FFC107", width=1, dash="dot"),
            annotation_text=f"BE: {be:.0f}",
            annotation_position="top",
        )

    # Current price marker
    if underlying_price is not None:
        fig.add_vline(
            x=underlying_price,
            line=dict(color="#FF9800", width=2),
            annotation_text=f"Spot: {underlying_price:.0f}",
            annotation_position="bottom",
        )

    # Leg annotations
    leg_desc = []
    for leg in legs:
        lots = leg.get("lots", 1)
        desc = (
            f"{leg['action'].upper()} {lots}L "
            f"{leg['strike']:.0f} {leg['type'].upper()} "
            f"@ {leg['premium']:.1f}"
        )
        leg_desc.append(desc)

    subtitle = " | ".join(leg_desc)
    info_text = f"Max Profit: {max_profit:,.0f} | Max Loss: {max_loss:,.0f}"
    if breakevens:
        info_text += f" | Breakevens: {', '.join(f'{b:.0f}' for b in breakevens)}"

    fig.update_layout(
        title=dict(
            text=f"{title}<br><sub>{subtitle}</sub><br><sub>{info_text}</sub>",
        ),
        xaxis_title="Spot Price at Expiry",
        yaxis_title=f"Profit / Loss (INR, lot size={lot_size})",
        template="plotly_dark",
        hovermode="x unified",
        showlegend=False,
    )

    if save_html:
        fig.write_html(save_html)

    return fig


def straddle_payoff(
    atm_strike: float,
    ce_premium: float,
    pe_premium: float,
    lot_size: int = 75,
    action: str = "SELL",
    lots: int = 1,
    underlying_price: float | None = None,
    save_html: str | None = None,
) -> go.Figure:
    """Convenience function for straddle payoff.

    Args:
        atm_strike: ATM strike price.
        ce_premium: Call premium.
        pe_premium: Put premium.
        lot_size: Units per lot.
        action: 'BUY' or 'SELL' (applied to both legs).
        lots: Number of lots per leg.
        underlying_price: Current spot price.
        save_html: If provided, save as HTML.

    Returns:
        Plotly Figure.
    """
    legs = [
        {"strike": atm_strike, "type": "CE", "action": action, "premium": ce_premium, "lots": lots},
        {"strike": atm_strike, "type": "PE", "action": action, "premium": pe_premium, "lots": lots},
    ]
    side = "Short" if action.upper() == "SELL" else "Long"
    title = f"{side} Straddle @ {atm_strike:.0f}"
    return plot_payoff(legs, lot_size, underlying_price, title, save_html=save_html)


def iron_condor_payoff(
    lower_pe_strike: float,
    upper_pe_strike: float,
    lower_ce_strike: float,
    upper_ce_strike: float,
    lower_pe_premium: float,
    upper_pe_premium: float,
    lower_ce_premium: float,
    upper_ce_premium: float,
    lot_size: int = 75,
    lots: int = 1,
    underlying_price: float | None = None,
    save_html: str | None = None,
) -> go.Figure:
    """Convenience function for Iron Condor payoff.

    Iron Condor = Sell inner strikes + Buy outer strikes (protection).
    Convention: sell upper_pe (higher PE strike), buy lower_pe (lower PE strike),
                sell lower_ce (lower CE strike), buy upper_ce (higher CE strike).

    Args:
        lower_pe_strike: OTM PE buy strike (lower protection).
        upper_pe_strike: PE sell strike (inner).
        lower_ce_strike: CE sell strike (inner).
        upper_ce_strike: OTM CE buy strike (upper protection).
        lower_pe_premium: Premium for lower PE (buy).
        upper_pe_premium: Premium for upper PE (sell).
        lower_ce_premium: Premium for lower CE (sell).
        upper_ce_premium: Premium for upper CE (buy).
        lot_size: Units per lot.
        lots: Number of lots per leg.
        underlying_price: Current spot price.
        save_html: If provided, save as HTML.

    Returns:
        Plotly Figure.
    """
    legs = [
        {"strike": lower_pe_strike, "type": "PE", "action": "BUY", "premium": lower_pe_premium, "lots": lots},
        {"strike": upper_pe_strike, "type": "PE", "action": "SELL", "premium": upper_pe_premium, "lots": lots},
        {"strike": lower_ce_strike, "type": "CE", "action": "SELL", "premium": lower_ce_premium, "lots": lots},
        {"strike": upper_ce_strike, "type": "CE", "action": "BUY", "premium": upper_ce_premium, "lots": lots},
    ]
    title = (
        f"Iron Condor {lower_pe_strike:.0f}/{upper_pe_strike:.0f} PE "
        f"| {lower_ce_strike:.0f}/{upper_ce_strike:.0f} CE"
    )
    return plot_payoff(legs, lot_size, underlying_price, title, save_html=save_html)
