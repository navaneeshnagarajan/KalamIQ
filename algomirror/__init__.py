"""
AlgoMirror — Multi-account order mirroring service for KalamIQ.

Receives trade signals from ThetaKine strategies or Strilox and mirrors
them across multiple broker accounts via OpenAlgo REST API instances.
Each account can have its own lot multiplier.

Runs as a Flask service on port 8000 (configurable via ALGOMIRROR_PORT).
"""

__version__ = "0.1.0"
