# Strilox — Manual Scalping Terminal

**Strike + Lock** | React 19 + Vite + TradingView Lightweight Charts v5
**Port:** 3000 (dev), reverse-proxied in production
**Status:** Architecture spec complete, not yet built

Strilox is the manual trading module of KalamIQ. It provides a keyboard-first,
low-latency scalping interface for Indian F&O options, routing all orders through
the OpenAlgo v2 REST API.

---

## Design Philosophy

1. **Speed over features** — sub-200ms from keypress to order placement
2. **Keyboard-first** — every trading action has a keybind, mouse is optional
3. **Three-chart focus** — CE (left), Spot (center), PE (right) synchronized
4. **No direct broker calls** — everything through OpenAlgo API (`placesmartorder`)
5. **Read-only on startup** — no orders placed until user explicitly enables trading

---

## Tech Stack

| Layer | Technology | Version | Why |
|-------|-----------|---------|-----|
| Framework | React 19 | ^19.0 | Concurrent rendering, Suspense for data |
| Build | Vite | ^6.x | Sub-second HMR, optimized chunking |
| Language | TypeScript | ^5.7 | Type safety for order/position types |
| Charts | TradingView Lightweight Charts | ^5.1 | Lightweight, WebGL, time-scale sync API |
| Indicators | PineTS | ^1.x | Pine Script indicator transpilation to JS |
| State | Zustand | ^5.x | Minimal boilerplate, selector-based re-renders |
| Styling | Tailwind CSS | ^4.x | Utility-first, dark mode native |
| HTTP | ky | ^1.x | Tiny fetch wrapper with retry/timeout |
| WebSocket | Native WebSocket | — | OpenAlgo WS proxy (modes: LTP/Quote/Depth) |
| Testing | Vitest + React Testing Library | — | Fast unit/integration tests |

---

## Architecture

```
strilox/
├── public/
│   └── favicon.svg
├── src/
│   ├── main.tsx                    # App entry, provider wrappers
│   ├── App.tsx                     # Layout shell (3-panel + sidebar)
│   ├── config.ts                   # API base URL, WS URL, defaults
│   │
│   ├── charts/                     # TradingView chart layer
│   │   ├── ChartPanel.tsx          # Single chart instance (CE, Spot, or PE)
│   │   ├── ChartGrid.tsx           # 3-chart CE|Spot|PE responsive layout
│   │   ├── ChartSync.ts            # Time-scale sync + crosshair propagation
│   │   ├── indicators/             # PineTS indicator overlays
│   │   │   ├── vwap.ts
│   │   │   ├── supertrend.ts
│   │   │   ├── ema.ts
│   │   │   └── bollingerBands.ts
│   │   └── drawings/               # User-drawn levels, ORB range markers
│   │       └── horizontalLine.ts
│   │
│   ├── scalper/                    # Order execution layer
│   │   ├── OrderPanel.tsx          # Buy/Sell CE/PE buttons, qty selector
│   │   ├── QuickActions.tsx        # Partial exits (25/50/75/100%), SL/target
│   │   ├── KeyboardTrader.tsx      # Keyboard shortcut handler (global listener)
│   │   ├── PositionStrip.tsx       # Compact position bar (P&L, avg, qty)
│   │   └── OrderConfirmDialog.tsx  # Optional confirmation modal
│   │
│   ├── optionchain/                # Live option chain
│   │   ├── OptionChain.tsx         # Full chain table with Greeks
│   │   ├── StraddleView.tsx        # CE+PE premium straddle display
│   │   ├── StrikeSelector.tsx      # ATM detection, quick strike jump
│   │   └── OIHighlighter.tsx       # Max OI / OI change highlighting
│   │
│   ├── positions/                  # Position management
│   │   ├── PositionTable.tsx       # Open positions with live MTM
│   │   ├── OrderBook.tsx           # Today's orders (pending/executed/rejected)
│   │   ├── TradeBook.tsx           # Executed trades
│   │   └── FundsBar.tsx            # Available margin / used margin
│   │
│   ├── hooks/                      # Custom React hooks
│   │   ├── useOpenAlgoREST.ts      # REST API wrapper (placesmartorder, etc.)
│   │   ├── useOpenAlgoWS.ts        # WebSocket subscription manager
│   │   ├── useChartSync.ts         # Cross-chart time/crosshair sync
│   │   ├── useKeyboardShortcuts.ts # Global keyboard binding registry
│   │   ├── useOptionChain.ts       # Option chain polling + Greeks
│   │   └── usePositions.ts         # Position/order book polling
│   │
│   ├── store/                      # Zustand state management
│   │   ├── tradingStore.ts         # Active symbol, strike, expiry, qty, mode
│   │   ├── positionStore.ts        # Positions, orders, MTM P&L
│   │   ├── chartStore.ts           # Chart settings, indicator toggles
│   │   └── settingsStore.ts        # User prefs (theme, keybinds, confirmations)
│   │
│   ├── types/                      # TypeScript type definitions
│   │   ├── openalgo.ts             # API request/response types
│   │   ├── market.ts               # OHLCV, Quote, Depth, OptionChain
│   │   ├── order.ts                # Order, Position, Trade types
│   │   └── chart.ts                # Chart config, indicator params
│   │
│   └── utils/                      # Pure utility functions
│       ├── symbols.ts              # NSE symbol formatting (NIFTY28MAR26XXXXXCE)
│       ├── greeks.ts               # Client-side Greek approximations (display only)
│       ├── formatting.ts           # INR formatting, qty rounding, lot size
│       └── sound.ts               # Audio alerts (order fill, SL hit)
│
├── index.html
├── vite.config.ts
├── tailwind.config.ts
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── package.json
├── .env.example                    # VITE_OPENALGO_URL, VITE_OPENALGO_API_KEY
└── README.md                       # This file
```

---

## Data Flow

```
                    ┌──────────────────────────┐
                    │   OpenAlgo (Ubuntu:5000)  │
                    │   REST API + WebSocket    │
                    └─────┬──────────┬─────────┘
                          │ REST     │ WS
                    ┌─────▼──────────▼─────────┐
                    │     Strilox (Mac/Win)     │
                    │     http://localhost:3000  │
                    └─────┬──────────┬─────────┘
                          │          │
              ┌───────────▼──┐  ┌───▼────────────┐
              │  REST Hooks  │  │   WS Hooks     │
              │  useOpenAlgo │  │  useOpenAlgoWS  │
              │  REST.ts     │  │  .ts            │
              └──────┬───────┘  └───┬────────────┘
                     │              │
              ┌──────▼──────────────▼──────┐
              │     Zustand Stores         │
              │  tradingStore, position-   │
              │  Store, chartStore         │
              └──────┬──────────────┬──────┘
                     │              │
           ┌─────────▼───┐   ┌─────▼──────────┐
           │  Chart Grid │   │  Scalper Panel  │
           │  CE|Spot|PE │   │  Orders/Pos/OC  │
           └─────────────┘   └────────────────┘
```

### REST API Usage

All REST calls go through `useOpenAlgoREST.ts`. Every request body includes `{"apikey": "..."}`.

| Action | Endpoint | When |
|--------|----------|------|
| Place order | `POST /placesmartorder` | User presses Buy/Sell or keybind |
| Modify order | `POST /modifyorder` | SL/target adjustment |
| Cancel order | `POST /cancelorder` | Cancel single pending |
| Cancel all | `POST /cancelallorder` | F7 or panic button |
| Close position | `POST /closeposition` | Exit specific position |
| Positions | `POST /positionbook` | Poll every 2s while market open |
| Orders | `POST /orderbook` | Poll every 5s |
| Trades | `POST /tradebook` | Poll every 10s |
| Funds | `POST /funds` | Poll every 30s |
| Market quote | `POST /quotes` | On symbol change |
| Market depth | `POST /depth` | On demand (L2 view) |
| History | `POST /history` | Chart OHLCV data |
| Option chain | `POST /optionchain` | Poll every 3s when OC panel open |
| Option symbol | `POST /optionsymbol` | Strike/expiry selection |

### WebSocket Usage

OpenAlgo provides a broker-agnostic WebSocket proxy with three modes:

| Mode | Data | Use in Strilox |
|------|------|---------------|
| 1 (LTP) | Last price only | Positions MTM update |
| 2 (Quote) | OHLCV + volume | Chart real-time bars |
| 3 (Depth) | Full order book | L2 depth panel (on demand) |

Subscribe to up to 3000 symbols. Strilox typically needs ~5-10:
- 1 Spot symbol (NIFTY / BANKNIFTY index)
- 1-2 CE strikes (ATM, ATM+1)
- 1-2 PE strikes (ATM, ATM-1)
- Open position symbols (dynamic)

---

## Keyboard Shortcuts

All shortcuts are configurable via `settingsStore.ts`. Defaults:

| Key | Action | Safety |
|-----|--------|--------|
| `Shift + Up` | Buy CE (current strike, default qty) | Requires trading enabled |
| `Shift + Down` | Sell CE (current strike, default qty) | Requires trading enabled |
| `Ctrl + Shift + Up` | Buy PE (current strike, default qty) | Requires trading enabled |
| `Ctrl + Shift + Down` | Sell PE (current strike, default qty) | Requires trading enabled |
| `F6` | Close all positions (square off) | Confirmation dialog |
| `F7` | Cancel all pending orders | Confirmation dialog |
| `1` | Set qty to 1 lot | — |
| `2` | Set qty to 2 lots | — |
| `3` | Set qty to 3 lots | — |
| `Q` | Quick exit 25% of selected position | — |
| `H` | Quick exit 50% | — |
| `T` | Quick exit 75% | — |
| `A` | Quick exit 100% | — |
| `Tab` | Cycle focus: CE chart → Spot chart → PE chart | — |
| `Esc` | Cancel current action / close dialog | — |
| `O` | Toggle option chain panel | — |
| `P` | Toggle positions panel | — |
| `Space` | Toggle trading enabled/disabled | Visual indicator changes |

---

## Screen Layout

```
┌─────────────────────────────────────────────────────────────┐
│  [NIFTY ▼] [28MAR26 ▼] [23650 ▲▼]  Qty:[1] [2] [3] [__]  │
│  Trading: [OFF]   MTM: ₹+1,250   Margin: ₹4,12,500        │
├──────────────────┬──────────────────┬───────────────────────┤
│                  │                  │                       │
│   CE Chart       │   Spot Chart     │   PE Chart            │
│   23650CE        │   NIFTY Index    │   23650PE             │
│   ₹185.50 +2.3%  │   23,642 -0.1%  │   ₹172.30 -1.8%      │
│                  │                  │                       │
│   [VWAP] [EMA]   │   [VWAP] [ST]    │   [VWAP] [EMA]       │
│                  │                  │                       │
├──────────────────┴──────────────────┴───────────────────────┤
│  [BUY CE] [SELL CE]          [BUY PE] [SELL PE]             │
│  [25%] [50%] [75%] [EXIT ALL]  SL: [___] Target: [___]     │
├─────────────────────────────────────────────────────────────┤
│  Positions  │ Orders  │ Trades  │ Option Chain              │
│  NIFTY CE 23650  +75  ₹185.50  MTM: +₹1,250  [X]          │
│  NIFTY PE 23650  -75  ₹172.30  MTM: -₹380    [X]          │
└─────────────────────────────────────────────────────────────┘
```

### Responsive Behavior

| Viewport | Layout |
|----------|--------|
| >= 1440px | 3 charts side-by-side, bottom panels visible |
| 1024-1439px | 3 charts stacked 2+1, collapsible panels |
| < 1024px | Single chart with tab switcher, panels as drawers |

---

## Chart Synchronization

All three charts share a synchronized time axis and crosshair via `ChartSync.ts`:

1. **Time-scale sync** — scrolling or zooming any chart updates all three
2. **Crosshair sync** — hovering on one chart shows the crosshair position on others
3. **Implementation** — uses Lightweight Charts v5 `subscribeTimeScaleChange` and
   `subscribeCrosshairMove` APIs, throttled to 60fps via `requestAnimationFrame`

```typescript
// ChartSync.ts — simplified concept
export function syncCharts(charts: IChartApi[]) {
  const primary = charts[0]; // Spot chart is the leader
  primary.timeScale().subscribeVisibleLogicalRangeChange((range) => {
    charts.slice(1).forEach((chart) => {
      chart.timeScale().setVisibleLogicalRange(range);
    });
  });
}
```

---

## OpenAlgo Integration Patterns

### Order Placement (useOpenAlgoREST.ts)

```typescript
interface SmartOrderRequest {
  apikey: string;
  strategy: "Strilox";
  symbol: string;          // "NIFTY28MAR26XXXXXCE"
  action: "BUY" | "SELL";
  exchange: "NFO";
  pricetype: "MARKET" | "LIMIT";
  product: "MIS" | "NRML";
  quantity: string;         // Must be string per OpenAlgo API
  position_size: string;    // "0" for new, current qty for smart sizing
  price?: string;
  trigger_price?: string;
}

async function placeSmartOrder(order: SmartOrderRequest): Promise<OrderResponse> {
  return ky.post(`${OPENALGO_URL}/api/v1/placesmartorder`, { json: order }).json();
}
```

### WebSocket Subscription (useOpenAlgoWS.ts)

```typescript
// Connect to OpenAlgo WebSocket proxy
const ws = new WebSocket(`ws://${OPENALGO_HOST}/ws`);

// Subscribe in Quote mode (mode 2) for chart data
ws.send(JSON.stringify({
  action: "subscribe",
  symbols: ["NSE:NIFTY 50", "NFO:NIFTY28MAR2623650CE", "NFO:NIFTY28MAR2623650PE"],
  mode: 2  // Quote: OHLCV + volume
}));

// Handle incoming ticks
ws.onmessage = (event) => {
  const tick = JSON.parse(event.data);
  // Update chart series, position MTM, etc.
};
```

---

## Safety Mechanisms

1. **Trading toggle** — orders are blocked unless explicitly enabled (Space key)
2. **Confirmation dialogs** — F6 (close all) and F7 (cancel all) require confirmation
3. **Qty limits** — configurable max lots per order (default: 10 lots)
4. **Daily loss limit** — configurable threshold, auto-disables trading when hit
5. **Market hours check** — order placement blocked outside 9:15-15:30 IST
6. **Strategy tag** — all orders tagged `"strategy": "Strilox"` for audit trail
7. **No direct broker calls** — all orders through OpenAlgo `placesmartorder`
8. **Read-only default** — app starts with trading disabled

---

## Environment Variables

```env
# .env.example
VITE_OPENALGO_URL=http://10.10.10.1:5000    # Ubuntu server via VPN
VITE_OPENALGO_API_KEY=                        # From OpenAlgo Settings
VITE_DEFAULT_EXCHANGE=NFO
VITE_DEFAULT_UNDERLYING=NIFTY
VITE_DEFAULT_QTY=75                           # 1 lot NIFTY
VITE_MAX_QTY=750                              # 10 lots max
VITE_DAILY_LOSS_LIMIT=5000                    # INR, auto-disable trading
```

---

## Development

```bash
# Setup
cd strilox
npm install

# Dev server (connects to OpenAlgo via VPN)
npm run dev          # http://localhost:3000

# Build for production
npm run build        # Output: dist/

# Tests
npm run test         # Vitest
npm run test:ui      # Vitest UI

# Lint
npm run lint         # ESLint + TypeScript checking
```

---

## Implementation Order

When building Strilox, follow this sequence:

1. **Scaffold** — Vite + React 19 + TypeScript + Tailwind, dark theme
2. **Config + types** — API URL, types for OpenAlgo requests/responses
3. **useOpenAlgoREST hook** — connect to OpenAlgo, verify API key
4. **Single chart** — one TradingView Lightweight Chart with historical data
5. **Three-chart grid** — CE|Spot|PE layout with ChartSync
6. **WebSocket hook** — real-time tick updates on charts
7. **Order panel** — Buy/Sell buttons, `placesmartorder` integration
8. **Keyboard shortcuts** — global listener, trading keybinds
9. **Position strip** — live MTM from `positionbook` polling
10. **Option chain panel** — full OC with Greeks, strike selector
11. **Quick actions** — partial exits, SL/target presets
12. **Safety layer** — trading toggle, confirmations, loss limits
13. **Indicators** — VWAP, EMA, Supertrend via PineTS
14. **Sound alerts** — order fill, SL hit audio notifications
15. **Settings** — keybind customization, theme, preferences

---

## References

- [OpenAlgo API Docs](https://docs.openalgo.in)
- [TradingView Lightweight Charts v5](https://tradingview.github.io/lightweight-charts/)
- [PineTS](https://github.com/aspect-build/pinets)
- [OpenAlgo WebSocket Proxy](https://docs.openalgo.in/websocket)
- [OpenAlgo Python Strategies](https://docs.openalgo.in/strategies)
- KalamIQ Master Blueprint: `docs/Kalamiq_Master_Blueprint.md` Section 6
