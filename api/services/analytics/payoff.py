"""
api/services/analytics/payoff.py — Multi-leg strategy payoff service (Phase 5).

Port of qarvest/payoff.py to Nova architecture.
- Pure computation (no broker calls, no I/O)
- Input/output via Pydantic models
- No Plotly — backend returns raw data, frontend renders
"""

from __future__ import annotations

import numpy as np

from api.models.analytics import PayoffRequest, PayoffResponse

_NUM_POINTS = 500


def _find_breakevens(spots: np.ndarray, payoffs: np.ndarray) -> list[float]:
    """Find breakeven points by linear interpolation where payoff crosses zero."""
    breakevens = []
    for i in range(len(payoffs) - 1):
        y0, y1 = payoffs[i], payoffs[i + 1]
        if y0 * y1 < 0:  # sign change → crossing
            x0, x1 = spots[i], spots[i + 1]
            be = x0 - y0 * (x1 - x0) / (y1 - y0)
            breakevens.append(round(float(be), 2))
        elif y0 == 0.0:
            breakevens.append(round(float(spots[i]), 2))
    return breakevens


def compute_payoff(req: PayoffRequest) -> PayoffResponse:
    """Compute combined payoff for a multi-leg option strategy.

    Returns PayoffResponse with spots, payoffs, breakeven points,
    max profit/loss, and optional notes for unbounded extremes.
    """
    if not req.legs:
        return PayoffResponse(
            spots=[],
            payoffs=[],
            breakeven_points=[],
            max_profit=0.0,
            max_loss=0.0,
        )

    lot_size = req.lot_size
    strikes = [leg.strike for leg in req.legs]
    min_strike = min(strikes)
    max_strike = max(strikes)
    spread = max_strike - min_strike if max_strike != min_strike else max_strike * 0.1

    if req.spot_range is not None:
        spot_min, spot_max = req.spot_range
    else:
        margin = max(spread * 2, min_strike * 0.05)
        spot_min = min_strike - margin
        spot_max = max_strike + margin

    spots = np.linspace(spot_min, spot_max, _NUM_POINTS)
    total_payoff = np.zeros(_NUM_POINTS)

    for leg in req.legs:
        strike = float(leg.strike)
        premium = float(leg.premium)
        qty = int(leg.lots) * lot_size
        option_type = leg.type.upper().strip()
        action = leg.action.upper().strip()

        if option_type in ("CE", "C", "CALL"):
            intrinsic = np.maximum(spots - strike, 0)
        elif option_type in ("PE", "P", "PUT"):
            intrinsic = np.maximum(strike - spots, 0)
        else:
            raise ValueError(f"Invalid option type: {option_type}")

        if action in ("BUY", "B", "LONG"):
            leg_payoff = (intrinsic - premium) * qty
        elif action in ("SELL", "S", "SHORT", "WRITE"):
            leg_payoff = (premium - intrinsic) * qty
        else:
            raise ValueError(f"Invalid action: {action}")

        total_payoff += leg_payoff

    breakevens = _find_breakevens(spots, total_payoff)
    max_profit = round(float(total_payoff.max()), 2)
    max_loss = round(float(total_payoff.min()), 2)

    max_profit_note = None
    max_loss_note = None

    # Detect unbounded profit/loss at the extremes of the range
    if total_payoff[-1] == total_payoff.max() or total_payoff[0] == total_payoff.max():
        max_profit_note = "Potentially unlimited (extends beyond range)"
    if total_payoff[-1] == total_payoff.min() or total_payoff[0] == total_payoff.min():
        max_loss_note = "Potentially unlimited (extends beyond range)"

    return PayoffResponse(
        spots=np.round(spots, 2).tolist(),
        payoffs=np.round(total_payoff, 2).tolist(),
        breakeven_points=breakevens,
        max_profit=max_profit,
        max_loss=max_loss,
        max_profit_note=max_profit_note,
        max_loss_note=max_loss_note,
    )
