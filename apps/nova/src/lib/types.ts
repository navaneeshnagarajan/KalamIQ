// ============================================================
// KalamIQ Nova — Shared TypeScript Types
// Used across frontend components, API client, stores, and hooks
// ============================================================

// --------------- Auth ---------------

export interface User {
  id: number;
  email: string;
  createdAt?: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
}

// --------------- Market Data ---------------

export interface Quote {
  symbol: string;
  ltp: number;
  open: number;
  high: number;
  low: number;
  close: number;
  change: number;
  changePercent: number;
  volume: number;
  oi: number;
  timestamp: string;
}

export interface Tick {
  symbol: string;
  ltp: number;
  change: number;
  changePercent: number;
  timestamp: string;
}

export interface OHLCV {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

// --------------- Trading ---------------

export type OrderSide = "BUY" | "SELL";
export type OrderType = "MARKET" | "LIMIT" | "SL" | "SL-M";
export type OrderStatus =
  | "PENDING"
  | "OPEN"
  | "COMPLETE"
  | "CANCELLED"
  | "REJECTED";

export interface Order {
  orderId: string;
  symbol: string;
  exchange: string;
  side: OrderSide;
  quantity: number;
  price: number;
  triggerPrice?: number;
  orderType: OrderType;
  productType: string;
  status: OrderStatus;
  filledQuantity?: number;
  avgPrice?: number;
  timestamp: string;
  remarks?: string;
}

export interface Position {
  symbol: string;
  exchange: string;
  productType: string;
  side: OrderSide;
  quantity: number;
  avgPrice: number;
  ltp: number;
  pnl: number;
  pnlPercent: number;
  dayPnl?: number;
  realizedPnl?: number;
  unrealizedPnl?: number;
}

export interface Fund {
  availableMargin: number;
  usedMargin: number;
  totalMargin: number;
  realizedPnl: number;
  unrealizedPnl: number;
}

// --------------- Greeks ---------------

export interface Greeks {
  delta: number;
  gamma: number;
  theta: number;
  vega: number;
  rho?: number;
  iv: number;
  theoreticalPrice?: number;
}

export interface OptionChainRow {
  strikePrice: number;
  expiry: string;
  ce: {
    ltp: number;
    oi: number;
    oiChange: number;
    volume: number;
    iv: number;
    greeks: Greeks;
  };
  pe: {
    ltp: number;
    oi: number;
    oiChange: number;
    volume: number;
    iv: number;
    greeks: Greeks;
  };
}

export interface OptionChain {
  underlying: string;
  underlyingLtp: number;
  expiry: string;
  atmStrike: number;
  rows: OptionChainRow[];
  timestamp: string;
}

// --------------- Strategies ---------------

export type StrategyStatus = "idle" | "running" | "armed" | "paused" | "error";
export type TradingMode = "full_auto" | "semi_auto" | "manual";

export interface Strategy {
  id: string;
  name: string;
  displayName: string;
  status: StrategyStatus;
  mode: TradingMode;
  pnl: number;
  trades: number;
  maxLoss?: number;
  maxProfit?: number;
  startedAt?: string;
  stoppedAt?: string;
  lastSignal?: string;
  config?: Record<string, unknown>;
}

export interface StrategySignal {
  id: string;
  strategyId: string;
  action: "ENTRY" | "EXIT" | "ADJUST" | "HOLD";
  symbol: string;
  side: OrderSide;
  quantity: number;
  confidence: number;
  reasoning: string;
  timestamp: string;
  approved?: boolean | null;
}

// --------------- Chat / AI ---------------

export type MessageRole = "user" | "assistant" | "system";

export interface ToolCall {
  id: string;
  name: string;
  args: Record<string, unknown>;
  result?: unknown;
  /** Name of the React component to render inline */
  component?: string;
  /** Props to pass to the inline component */
  props?: Record<string, unknown>;
  status?: "pending" | "running" | "complete" | "error";
}

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  toolCalls?: ToolCall[];
  metadata?: {
    model: string;
    provider?: "claude" | "lmstudio" | "openclaw";
    confidence?: number;
    reasoning?: string;
    tokensUsed?: number;
    latencyMs?: number;
  };
  timestamp: string;
  isStreaming?: boolean;
}

export interface ChatSession {
  id: string;
  title?: string;
  messages: ChatMessage[];
  createdAt: string;
  updatedAt: string;
}

// --------------- Backtest ---------------

export interface BacktestRequest {
  strategyId: string;
  symbol: string;
  fromDate: string;
  toDate: string;
  config?: Record<string, unknown>;
}

export type BacktestStatus = "queued" | "running" | "complete" | "failed";

export interface BacktestResult {
  id: string;
  strategy_id: string;
  status: BacktestStatus;
  symbol: string;
  from_date?: string;
  to_date?: string;
  stats?: BacktestStats;
  equity_curve?: EquityCurvePoint[];
  trades?: BacktestTrade[];
  error?: string;
  started_at?: string;
  completed_at?: string;
}

// --------------- Analytics ---------------

export interface ScreenerSignal {
  symbol: string;
  signalType: "OI_SPURT" | "PCR_EXTREME" | "IV_RANK_HIGH" | "IV_RANK_LOW";
  value: number;
  changePercent?: number;
  strength: "weak" | "moderate" | "strong";
  timestamp: string;
}

export interface MarketRegime {
  regime: "trending_up" | "trending_down" | "rangebound" | "volatile";
  vix: number;
  adx: number;
  pcr: number;
  confidence: number;
  suggested_strategies: string[];
  timestamp: string;
}

export interface IVSurfacePoint {
  strike: number;
  expiry_date: string;
  ce_iv: number;
  pe_iv: number;
}

// --------------- Payoff Builder ---------------

export interface PayoffLeg {
  strike: number;
  type: "CE" | "PE";
  action: "BUY" | "SELL";
  premium: number;
  lots: number;
}

export interface PayoffRequest {
  legs: PayoffLeg[];
  lot_size: number;
  spot_range?: [number, number];
  underlying_price?: number;
}

export interface PayoffResponse {
  spots: number[];
  payoffs: number[];
  breakeven_points: number[];
  max_profit: number;
  max_loss: number;
  max_profit_note?: string;
  max_loss_note?: string;
}

// --------------- Screener ---------------

export interface OISpurtRow {
  strike: number;
  ce_oi: number;
  pe_oi: number;
  total_oi: number;
  oi_pct_of_max: number;
}

export interface OISpurtsResponse {
  rows: OISpurtRow[];
  underlying: string;
  expiry: string;
}

export interface PCRResponse {
  pcr: number;
  total_ce_oi: number;
  total_pe_oi: number;
}

export interface IVRankResponse {
  iv_rank: number;
  current_iv: number;
  historical_low: number;
  historical_high: number;
}

export interface MaxPainResponse {
  max_pain_strike: number;
  underlying: string;
  expiry: string;
}

export interface ScreenerSnapshotResponse {
  oi_spurts: OISpurtsResponse;
  pcr: PCRResponse;
  iv_rank: IVRankResponse;
  max_pain: MaxPainResponse;
  regime: MarketRegime | null;
  timestamp: string;
}

// --------------- IV Surface ---------------

export interface IVSmileResponse {
  underlying: string;
  expiry_date: string;
  dte: number;
  strikes: number[];
  ce_ivs: number[];
  pe_ivs: number[];
}

export interface IVSurfaceResponse {
  underlying: string;
  points: IVSurfacePoint[];
  strikes: number[];
  expiries: string[];
}

// --------------- Portfolio Greeks ---------------

export interface GreekValues {
  delta: number;
  gamma: number;
  theta: number;
  vega: number;
}

export interface PositionGreeks extends GreekValues {
  symbol: string;
  strike: number;
  option_type: string;
  quantity: number;
  iv: number;
  ltp: number;
}

export interface PortfolioGreeksResponse {
  total: GreekValues;
  positions: PositionGreeks[];
}

// --------------- Risk / VaR ---------------

export interface VaRResponse {
  confidence: number;
  daily_vol_assumed: number;
  z_score: number;
  spot_move_1sd: number;
  net_delta: number;
  net_gamma: number;
  var_1day_inr: number;
  var_5day_inr: number;
}

export interface ScenarioPoint {
  spot_move_pct: number;
  iv_change: number;
  new_spot: number;
  portfolio_value: number;
  pnl: number;
}

export interface ThetaDecayPoint {
  day: number;
  date: string;
  theta: number;
  cumulative_theta: number;
  portfolio_value: number;
}

export interface RiskSummaryResponse {
  spot: number;
  position_count: number;
  unrealised_pnl_inr: number;
  greeks: PortfolioGreeksResponse;
  var: VaRResponse;
  max_loss: number;
  theta_projection: ThetaDecayPoint[];
  scenarios: ScenarioPoint[];
  margin: number;
  timestamp: string;
}

// --------------- Backtest (extended) ---------------

export interface BacktestStats {
  total_pnl: number;
  win_rate: number;
  sharpe_ratio: number;
  max_drawdown: number;
  total_trades: number;
  profit_factor: number;
  avg_trade_return: number;
  annualized_return: number;
  max_consecutive_wins: number;
  max_consecutive_losses: number;
  avg_holding_period_minutes: number;
}

export interface BacktestTrade {
  entry_time: string;
  exit_time: string;
  symbol: string;
  side: OrderSide;
  quantity: number;
  entry_price: number;
  exit_price: number;
  pnl: number;
  pnl_pct: number;
}

export interface EquityCurvePoint {
  date: string;
  equity: number;
}

export interface BacktestListItem {
  id: string;
  strategy_id: string;
  status: BacktestStatus;
  symbol: string;
  from_date: string;
  to_date: string;
  total_pnl?: number;
  started_at: string;
  completed_at?: string;
}

// --------------- API Responses ---------------

export interface ApiError {
  detail: string;
  status?: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
  hasMore: boolean;
}

// --------------- AI/ML (Phase 6) ---------------

export interface FeatureImportance {
  name: string;
  importance: number;
  value: number;
}

export interface SignalResponse {
  symbol: string;
  direction: "BULLISH" | "BEARISH" | "NEUTRAL";
  probability: number;
  confidence: "HIGH" | "MEDIUM" | "LOW";
  top_features: FeatureImportance[];
  timestamp: string;
  cached: boolean;
}

export interface ForecastResponse {
  symbol: string;
  timeframe: string;
  horizon: number;
  backend_used: string;
  mean: number[];
  low: number[];
  high: number[];
  current_price: number;
  timestamp: string;
  cached: boolean;
}

export interface RLActionResponse {
  action: number;
  action_name: string;
  confidence: number;
  state_summary: Record<string, number>;
  timestamp: string;
}

export interface RAGSource {
  text: string;
  metadata: Record<string, string>;
  score: number;
}

export interface RAGQueryResponse {
  answer: string;
  sources: RAGSource[];
  query_time_ms: number;
}

export type PredictedLevelLabel = "support" | "resistance" | "target";
export type PredictedLevelSource = "lgbm" | "chronos" | "ensemble";

export interface PredictedLevel {
  price: number;
  label: PredictedLevelLabel;
  confidence: number;
  source: PredictedLevelSource;
}

export interface AIOverlayResponse {
  signal?: SignalResponse;
  forecast?: ForecastResponse;
  predicted_levels: PredictedLevel[];
  timestamp: string;
}

export interface AIStatusResponse {
  lgbm_loaded: boolean;
  chronos_loaded: boolean;
  finrl_loaded: boolean;
  rag_initialized: boolean;
  models_dir_exists: boolean;
}

// --------------- Settings (Phase 7) ---------------

export interface RiskParams {
  max_daily_loss_inr: number;
  max_positions: number;
  max_lots_per_order: number;
  kill_switch_loss_inr: number;
  kill_switch_enabled: boolean;
}

export interface LLMConfig {
  default_provider: string;
  claude_model: string;
  lmstudio_endpoint: string;
  lmstudio_model: string;
  openclaw_endpoint: string;
  openai_model: string;
  gemini_model: string;
  grok_model: string;
  ollama_endpoint: string;
  ollama_model: string;
  auto_router_enabled: boolean;
}

export interface NotificationConfig {
  telegram_enabled: boolean;
  browser_push_enabled: boolean;
  sound_enabled: boolean;
  trade_alerts: boolean;
  strategy_alerts: boolean;
  kill_switch_alerts: boolean;
}

export interface UIPreferences {
  animation_intensity: "full" | "reduced" | "none";
  performance_mode: boolean;
  layout_preset: string;
  chart_theme: string;
}

export interface ApiKeyConfig {
  openalgo_host: string;
  openalgo_api_key: string;
  dhan_access_token: string;
  telegram_bot_token: string;
  telegram_chat_id: string;
  anthropic_api_key: string;
  openai_api_key: string;
  gemini_api_key: string;
  grok_api_key: string;
  mcp_api_key: string;
}

export interface SettingsResponse {
  risk: RiskParams;
  llm: LLMConfig;
  notifications: NotificationConfig;
  ui: UIPreferences;
  api_keys_configured: Record<string, boolean>;
  setup_completed?: boolean;
}

export interface ConnectionTestResult {
  ok: boolean;
  latency_ms: number;
  error?: string;
}

export interface ImportStatus {
  dhan_last_sync: string | null;
  jugaad_last_sync: string | null;
  dhan_rows: number;
  jugaad_rows: number;
  active_jobs: string[];
}

// --------------- Optimization (Phase 8A) ---------------

export type OptimizeStatus =
  | "pending"
  | "running"
  | "converged"
  | "stopped"
  | "failed";
export type MutationMode = "random" | "grid" | "llm";

export interface OptimizeRunRequest {
  program_text: string;
  strategy_id: string;
  symbol: string;
  from_date: string;
  to_date: string;
  mutation_mode: MutationMode;
  max_iterations: number;
  concurrency: number;
  config_overrides?: Record<string, unknown>;
}

export interface OptimizeRun {
  id: string;
  status: OptimizeStatus;
  strategy_id: string;
  symbol: string;
  from_date: string;
  to_date: string;
  program_text: string;
  mutation_mode: MutationMode;
  max_iterations: number;
  total_experiments: number;
  best_score: number | null;
  best_config: Record<string, unknown> | null;
  baseline_config: Record<string, unknown>;
  started_at: string | null;
  completed_at: string | null;
  error: string | null;
}

export interface OptimizeExperiment {
  id: string;
  run_id: string;
  iteration: number;
  config: Record<string, unknown>;
  status: string;
  score: number | null;
  stats: BacktestStats | null;
  mutation_source: string | null;
  mutation_reasoning: string | null;
  parent_experiment_id: string | null;
  backtest_job_id: string | null;
  created_at: string;
}

export interface OptimizeListResponse {
  runs: OptimizeRun[];
}

export interface OptimizeExperimentsResponse {
  experiments: OptimizeExperiment[];
  total: number;
}

// --------------- Simulation (Phase 8B) ---------------

export type SimulationStatus =
  | "pending"
  | "running"
  | "completed"
  | "stopped"
  | "failed";
export type AgentPersona = "FII" | "DII" | "RETAIL" | "ALGO" | "MARKET_MAKER";
export type AgentActionType = "BUY" | "SELL" | "HOLD" | "CLOSE";

export interface SimulationConfig {
  agent_count: number;
  ticks_per_run: number;
  tick_interval_ms: number;
  llm_provider: string;
  report_provider: string;
  agent_distribution: Record<string, number>;
  initial_price: number | null;
  volatility_multiplier: number;
}

export interface SimulationRunRequest {
  symbol: string;
  market_date: string;
  config?: Partial<SimulationConfig>;
  scenario_text?: string;
}

export interface AgentState {
  id: string;
  persona: AgentPersona;
  name: string;
  position_side: string;
  position_size: number;
  pnl: number;
  confidence: number;
  accuracy_score: number;
  last_action: string;
  last_reasoning: string;
}

export interface ConsensusPrediction {
  direction: string;
  confidence: number;
  price_target: number;
  price_target_low: number;
  price_target_high: number;
  bull_pct: number;
  bear_pct: number;
  neutral_pct: number;
  strongest_bull_argument: string;
  strongest_bear_argument: string;
  minority_report: string | null;
}

export interface AgentTradeRecord {
  agent_id: string;
  agent_name: string;
  persona: AgentPersona;
  tick: number;
  action: AgentActionType;
  quantity: number;
  price: number;
  reasoning: string;
  confidence: number;
}

export interface SimulationRun {
  id: string;
  status: SimulationStatus;
  symbol: string;
  market_date: string;
  agent_count: number;
  scenario_text: string;
  total_ticks: number;
  consensus: ConsensusPrediction | null;
  started_at: string | null;
  completed_at: string | null;
  error: string | null;
}

export interface SimulationListResponse {
  runs: SimulationRun[];
}

export interface SimulationAgentsResponse {
  agents: AgentState[];
}

export interface SimulationPredictionsResponse {
  consensus: ConsensusPrediction;
  price_path: Array<{
    tick: number;
    price: number;
    bull_pct: number;
    bear_pct: number;
  }>;
  agent_trades: AgentTradeRecord[];
}

export interface SimulationReportResponse {
  report_markdown: string;
  consensus: ConsensusPrediction;
  generated_by: string;
}

// --------------- Simulation Bridge (Phase 8C) ---------------

export interface SimulationSignal {
  symbol: string;
  direction: string;
  confidence: number;
  entry_bias: string;
  price_target: number;
  price_target_low: number;
  price_target_high: number;
  reasoning: string;
  simulation_run_id: string;
  timestamp: string;
}

export interface MonteCarloPath {
  percentile: number;
  prices: number[];
}

export interface MonteCarloFan {
  symbol: string;
  current_price: number;
  steps: number;
  paths: MonteCarloPath[];
  timestamp: string;
}

export interface SimulationBridgeResponse {
  signal: SimulationSignal | null;
  monte_carlo: MonteCarloFan | null;
  has_simulation: boolean;
}
