"""
Analytics services package (Phase 5).

Exports the primary service functions for use by routers and other services.
"""

from api.services.analytics.greeks import compute_greeks, compute_iv, portfolio_greeks
from api.services.analytics.iv_surface import iv_smile_data, iv_surface_data
from api.services.analytics.payoff import compute_payoff
from api.services.analytics.portfolio import risk_summary, var_estimate
from api.services.analytics.screener import screener_snapshot

__all__ = [
    "compute_greeks",
    "compute_iv",
    "portfolio_greeks",
    "iv_smile_data",
    "iv_surface_data",
    "compute_payoff",
    "risk_summary",
    "var_estimate",
    "screener_snapshot",
]
