# AlgoMirror

Multi-account order mirroring service for KalamIQ. Receives trade signals from ThetaKine strategies or Strilox and mirrors them across multiple broker accounts via OpenAlgo REST API.

## Quick Start

```bash
# Install dependencies
pip install flask requests

# Run on default port 8000
python -m algomirror

# Or with custom port
ALGOMIRROR_PORT=8080 python -m algomirror
```

## Configuration

Accounts are stored in `algomirror/accounts.json`. You can manage them via the API or edit the file directly.

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ALGOMIRROR_PORT` | `8000` | Server port |
| `ALGOMIRROR_CONFIG` | `algomirror/accounts.json` | Path to accounts config |
| `ALGOMIRROR_ORDER_DELAY` | `0.1` | Seconds between orders (rate limit) |
| `ALGOMIRROR_MAX_WORKERS` | `4` | Parallel order threads |
| `ALGOMIRROR_RETRY_COUNT` | `1` | Retries per account on failure |
| `ALGOMIRROR_API_TIMEOUT` | `10` | HTTP timeout for OpenAlgo calls |

## API Endpoints

### POST /mirror/order

Mirror a trade signal to all enabled accounts.

```json
{
  "symbol": "NIFTY28MAR26C25000",
  "action": "BUY",
  "exchange": "NFO",
  "product": "MIS",
  "quantity": 75,
  "strategy": "ThetaKine_Straddle_v1",
  "source_host": "http://10.10.10.1:5000"
}
```

Each account's multiplier scales the quantity. If `quantity=75` and an account has `multiplier=2`, it sends `quantity=150`.

### POST /mirror/closeall

Close all positions across all enabled accounts.

### GET /mirror/status

Health check and account summary.

### GET /mirror/positions

Aggregated positions from all enabled accounts.

### POST /mirror/accounts

Manage accounts dynamically.

**Add:**
```json
{
  "operation": "add",
  "name": "Dhan Primary",
  "openalgo_host": "http://10.10.10.1:5000",
  "openalgo_api_key": "your-api-key",
  "multiplier": 1.0,
  "enabled": true
}
```

**Update:**
```json
{
  "operation": "update",
  "id": "abc12345",
  "multiplier": 2.0,
  "enabled": false
}
```

**Remove:**
```json
{
  "operation": "remove",
  "id": "abc12345"
}
```

**Reload from disk:**
```json
{
  "operation": "reload"
}
```

## Self-Mirror Guard

If a signal includes `source_host`, any account whose `openalgo_host` matches will be skipped. This prevents an order from being mirrored back to the account that originated it.
